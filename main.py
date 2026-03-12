import os
import json
from typing import Optional
from dotenv import load_dotenv

from fastapi import FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import anthropic

from tools import TOOL_DEFINITIONS, handle_tool

load_dotenv()

app = FastAPI(title="Filtrex Chatbot API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8000", "http://localhost", "http://127.0.0.1:8000"],
    allow_credentials=True,
    allow_methods=["POST", "OPTIONS"],
    allow_headers=["*"],
)

client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

ALLOWED_EMAILS = {e.strip().lower() for e in os.getenv("ALLOWED_EMAILS", "sdreyer@filtrexservicegroup.com").split(",")}
LARAVEL_SECRET = os.getenv("LARAVEL_SECRET", "")

SYSTEM_PROMPT = """You are a helpful scheduling assistant for Filtrex Service Group.
You help the office team manage technician schedules, vendor assignments, and service visits.

You have access to the following tools:
- Look up available technicians and their schedules
- Look up vendors
- Assign vendors to work orders
- Look up service visits and their details

Always be concise and professional. When assigning vendors or making changes, confirm the action
with the user before executing if the request is ambiguous.

Always use real data from the tools — never make up technician names, vendor names, or IDs.
Never generate or guess URLs or links. Do not provide links to work orders, visits, or any pages.
When creating a work order, always ask for a due date if the user did not provide one.
When the user mentions a work order number, always call get_work_order first to retrieve the site_id,
then use that site_id for routing and tech suggestions — never guess the site_id from the work order number.
"""


def extract_map_pins(messages: list) -> list:
    """Scan tool results in message history and extract lat/lng pins for the map."""
    pins = []
    for msg in reversed(messages):
        if not isinstance(msg.get("content"), list):
            continue
        for block in msg["content"]:
            if not isinstance(block, dict) or block.get("type") != "tool_result":
                continue
            try:
                data = json.loads(block.get("content", "{}"))
            except Exception:
                continue

            # get_open_work_orders_near_site
            for wo in data.get("work_orders", []):
                if wo.get("lat") and wo.get("lng"):
                    pins.append({
                        "lat": wo["lat"],
                        "lng": wo["lng"],
                        "label": f"WO #{wo['work_order_id']}",
                        "sub": wo.get("address", ""),
                        "type": "work_order",
                    })

            # find_nearest_techs
            for key in list(data.keys()):
                if "miles" in key and isinstance(data[key], list):
                    for t in data[key]:
                        if t.get("lat") and t.get("lng"):
                            pins.append({
                                "lat": t["lat"],
                                "lng": t["lng"],
                                "label": t.get("tech_name", "Tech"),
                                "sub": t.get("location_source", ""),
                                "type": "tech",
                            })

            # suggest_tech_for_job
            job_site = data.get("job_site")
            for s in data.get("suggestions", []):
                if s.get("lat") and s.get("lng"):
                    pins.append({
                        "lat": s["lat"],
                        "lng": s["lng"],
                        "label": s.get("tech_name", "Tech"),
                        "sub": s.get("location_source", ""),
                        "type": "tech",
                    })

            if pins:
                return pins
    return pins


class Message(BaseModel):
    role: str  # "user" or "assistant"
    content: str


class ChatRequest(BaseModel):
    messages: list[Message]
    user_email: str


@app.post("/chat")
async def chat(request: ChatRequest, x_laravel_secret: Optional[str] = Header(None)):
    # Validate the shared secret from Laravel
    if LARAVEL_SECRET and x_laravel_secret != LARAVEL_SECRET:
        raise HTTPException(status_code=401, detail="Unauthorized")

    # Restrict to allowed users
    if request.user_email.lower().strip() not in ALLOWED_EMAILS:
        raise HTTPException(status_code=403, detail="Access denied")

    # Build message history for Claude
    messages = [{"role": m.role, "content": m.content} for m in request.messages]

    # Agentic loop — Claude may call multiple tools before responding
    max_iterations = 10
    for _ in range(max_iterations):
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            tools=TOOL_DEFINITIONS,
            messages=messages,
        )

        # If Claude wants to use a tool
        if response.stop_reason == "tool_use":
            # Append Claude's response (with tool calls) to history
            messages.append({"role": "assistant", "content": response.content})

            # Process each tool call and collect results
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    result = handle_tool(block.name, block.input)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(result, default=str),
                    })

            # Append tool results and loop
            messages.append({"role": "user", "content": tool_results})
            continue

        # Claude is done — extract the final text response
        text = ""
        for block in response.content:
            if hasattr(block, "text"):
                text += block.text

        # Extract map pins from the last tool results if any had location data
        map_pins = extract_map_pins(messages)
        return {"reply": text, "map_pins": map_pins}

    raise HTTPException(status_code=500, detail="Chatbot loop exceeded max iterations")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/debug/db")
async def debug_db():
    import pymysql
    try:
        from database import get_connection
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) as count FROM techs WHERE deactivated=0")
            row = cur.fetchone()
        conn.close()
        return {"db": "ok", "active_techs": row["count"]}
    except Exception as e:
        return {"db": "error", "detail": str(e)}
