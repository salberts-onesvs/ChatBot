# Filtrex Scheduling Chatbot

A FastAPI-powered AI scheduling assistant using Claude (Anthropic) as its brain. Built for field service companies to help office staff manage technician schedules, work orders, and dispatch decisions through natural language.

---

## Highlights

- **Natural language dispatch** — Ask "Who's closest to Tulsa Friday?" and get a ranked list of techs with drive distances, no forms to fill out
- **Route insertion cost** — When suggesting a tech for a new job, the bot calculates how many extra miles the stop adds to each tech's existing route that day, not just straight-line distance
- **Coverage planning** — "Mike called out tomorrow" triggers a tool that finds his jobs, identifies nearby techs who can absorb them, and ranks by added mileage
- **Weekly overview** — Instantly surfaces all pending unassigned work orders across the week so nothing falls through the cracks
- **Map pins in the reply** — Responses that include work orders or techs return lat/lng data so the frontend can render a live map inside the chat bubble
- **Work order creation** — Create work orders by describing what's needed in plain English; the bot asks for any missing details (due date, urgency) before committing
- **Fully agentic** — Claude chains multiple tool calls automatically. "Best tech for WO 15209 on Friday" fetches the work order, gets site coordinates, queries nearby techs, and calculates insertion costs — all before replying
- **Access control** — Allowlisted emails + shared secret header mean only authorized users can reach the API

---

## What It Does

The chatbot exposes a single `/chat` endpoint that your frontend posts to. It maintains a conversation with Claude, which autonomously calls database tools to answer questions like:

- "Who's available to take a job in Tulsa on Friday?"
- "Find me the closest techs to work order 15209"
- "What unassigned work orders do we have this week?"
- "Create a work order for site 482, urgent, due Monday"
- "If Mike calls out tomorrow, who can cover his jobs?"

Claude uses an **agentic loop** — it calls tools, gets results, and may call more tools before giving a final answer. The frontend receives the text reply plus optional map pins (lat/lng) for any work orders or techs returned.

---

## Stack

| Component | Tech |
|---|---|
| API framework | FastAPI + Uvicorn |
| AI model | Claude claude-sonnet-4-6 (Anthropic) |
| Database | MySQL via PyMySQL |
| Frontend integration | Laravel Blade widget → fetch POST to port 8001 |

---

## Files

```
main.py          — FastAPI app, /chat endpoint, agentic loop, map pin extraction
tools.py         — All tool definitions + handler functions Claude can call
database.py      — MySQL connection helper (reads from .env)
requirements.txt — Python dependencies
env.example      — Template for your .env file
```

---

## Setup

### 1. Requirements

- Python 3.10+
- A MySQL database (the same one your Laravel app uses)
- An Anthropic API key → https://console.anthropic.com

### 2. Create a virtual environment

```bash
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configure environment

```bash
cp env.example .env
```

Edit `.env`:

```
ANTHROPIC_API_KEY=sk-ant-...       # Your Anthropic API key
DB_HOST=localhost
DB_PORT=3306
DB_DATABASE=your_database_name
DB_USERNAME=your_db_user
DB_PASSWORD=your_db_password
ALLOWED_EMAILS=user@yourcompany.com,user2@yourcompany.com
LARAVEL_SECRET=any_random_secret_string
```

- `ALLOWED_EMAILS` — comma-separated list of emails allowed to use the chatbot
- `LARAVEL_SECRET` — shared secret your Laravel app sends in the `X-Laravel-Secret` header; prevents anyone from hitting the API directly

### 4. Run the server

```bash
uvicorn main:app --host 0.0.0.0 --port 8001
```

Or in the background:

```bash
nohup uvicorn main:app --host 0.0.0.0 --port 8001 > uvicorn.log 2>&1 &
```

### 5. Verify it's running

```
GET http://localhost:8001/health     → {"status": "ok"}
GET http://localhost:8001/debug/db   → {"db": "ok", "active_techs": N}
```

---

## API

### POST `/chat`

**Headers:**
```
Content-Type: application/json
X-Laravel-Secret: your_secret_here
```

**Body:**
```json
{
  "user_email": "dispatcher@yourcompany.com",
  "messages": [
    { "role": "user", "content": "Who's free in Dallas tomorrow?" }
  ]
}
```

**Response:**
```json
{
  "reply": "Here are the available techs near Dallas...",
  "map_pins": [
    { "lat": 32.77, "lng": -96.79, "label": "WO #1234", "sub": "123 Main St", "type": "work_order" },
    { "lat": 32.80, "lng": -96.82, "label": "J. Smith", "sub": "last known location", "type": "tech" }
  ]
}
```

`map_pins` is an empty array `[]` when no location data is available. Use it to render a Google Map with markers if desired.

---

## Available Tools

Claude selects these automatically based on the conversation:

| Tool | Description |
|---|---|
| `get_techs` | List active technicians |
| `get_tech_schedule` | Get a tech's schedule for a date range |
| `get_tech_schedule_summary` | Summary of how many jobs a tech has per day |
| `get_tech_workload` | Daily job count with overload flag |
| `find_nearest_techs` | Techs sorted by distance from a site |
| `suggest_tech_for_job` | Best tech to add a job to using route insertion cost |
| `find_replacement_techs` | Who can cover a tech's jobs if they call out |
| `get_vendors` | List active vendors/contractors |
| `assign_vendor_to_work_order` | Assign a vendor to a work order |
| `get_visits` | List service visits by date range |
| `get_open_work_orders_near_site` | Unassigned work orders within X miles of a site |
| `get_weekly_overview` | Pending unassigned work orders for a date range |
| `get_work_order` | Look up a work order by ID (returns site coords) |
| `create_work_order` | Create a new work order |

---

## Database Schema (required tables)

The tools assume a schema similar to a typical field service management app:

- `techs` — technicians (`id`, `tech_name`, `deactivated`, `company_id`)
- `schedules` — daily schedule entries (`tech_id`, `location_id`, `schedule_type`, `schedule_date`, `schedule_order`, `checkin_time`, `start_lat`, `start_lng`)
- `filtrex_one_work_orders` — work orders (`id`, `status`, `due_date`, `site_id`, `customer_id`, `urgency`, ...)
- `sites` — job sites (`id`, `address`, `city`, `state`, `latitude`, `longitude`)
- `customers` — customers (`id`, `name`, `phone`, `email`)
- `venders` — vendors/contractors
- `timesheets` — tech clock-in/out with GPS (`tech_id`, `clock_out`, `clock_out_lat`, `clock_out_lng`)

Adapt `tools.py` queries if your table/column names differ.

---

## Frontend Integration (Laravel example)

From your Blade widget, post to the chatbot and render the reply:

```javascript
const res = await fetch('http://localhost:8001/chat', {
    method: 'POST',
    headers: {
        'Content-Type': 'application/json',
        'X-Laravel-Secret': '{{ config("chatbot.secret") }}'
    },
    body: JSON.stringify({ user_email: userEmail, messages: history })
});
const data = await res.json();
// data.reply — text to display
// data.map_pins — array of {lat, lng, label, sub, type} for Google Maps
```

---

## Adapting to Your Database

1. Open `tools.py`
2. Update the SQL queries in each tool function to match your table/column names
3. Update `SYSTEM_PROMPT` in `main.py` to describe your company and use case
4. Add or remove tools from `TOOL_DEFINITIONS` and `handle_tool()` as needed
