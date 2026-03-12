from database import query, execute, get_connection
from datetime import date, datetime
import math

def haversine_miles(lat1, lon1, lat2, lon2):
    """Calculate distance in miles between two lat/lng points."""
    R = 3958.8  # Earth radius in miles
    lat1, lon1, lat2, lon2 = map(math.radians, [float(lat1), float(lon1), float(lat2), float(lon2)])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
    return R * 2 * math.asin(math.sqrt(a))

# ---------------------------------------------------------------------------
# Tool definitions (passed to Claude)
# ---------------------------------------------------------------------------

TOOL_DEFINITIONS = [
    {
        "name": "get_techs",
        "description": "Get a list of active technicians. Returns tech id, name, phone, and current company.",
        "input_schema": {
            "type": "object",
            "properties": {
                "company_id": {
                    "type": "integer",
                    "description": "Filter by company id (optional)"
                }
            },
            "required": []
        }
    },
    {
        "name": "get_tech_schedule",
        "description": "Get the schedule for a specific technician on a given date or date range.",
        "input_schema": {
            "type": "object",
            "properties": {
                "tech_id": {"type": "integer", "description": "The tech's id"},
                "date_from": {"type": "string", "description": "Start date YYYY-MM-DD"},
                "date_to": {"type": "string", "description": "End date YYYY-MM-DD (optional, defaults to date_from)"}
            },
            "required": ["tech_id", "date_from"]
        }
    },
    {
        "name": "get_vendors",
        "description": "Get a list of active vendors/contractors.",
        "input_schema": {
            "type": "object",
            "properties": {
                "company_id": {
                    "type": "integer",
                    "description": "Filter by company id (optional)"
                }
            },
            "required": []
        }
    },
    {
        "name": "get_vendor_work_orders",
        "description": "Get vendor work orders, optionally filtered by status, vendor, or date.",
        "input_schema": {
            "type": "object",
            "properties": {
                "vendor_id": {"type": "integer", "description": "Filter by vendor id (optional)"},
                "status": {"type": "string", "description": "Filter by status (optional)"},
                "date_from": {"type": "string", "description": "Filter by schedule_date from YYYY-MM-DD (optional)"},
                "date_to": {"type": "string", "description": "Filter by schedule_date to YYYY-MM-DD (optional)"}
            },
            "required": []
        }
    },
    {
        "name": "assign_vendor_to_work_order",
        "description": "Assign a vendor (and optionally a contractor user) to a filtrex work order.",
        "input_schema": {
            "type": "object",
            "properties": {
                "work_order_id": {"type": "integer", "description": "The filtrex_one_work_orders id"},
                "vendor_id": {"type": "integer", "description": "The vender id to assign"},
                "contractor_id": {"type": "integer", "description": "The vender_user id to assign (optional)"},
                "schedule_date": {"type": "string", "description": "Schedule date YYYY-MM-DD (optional)"}
            },
            "required": ["work_order_id", "vendor_id"]
        }
    },
    {
        "name": "get_visits",
        "description": "Get service visits, optionally filtered by tech, date, or completion status.",
        "input_schema": {
            "type": "object",
            "properties": {
                "tech_id": {"type": "integer", "description": "Filter by tech id (optional)"},
                "date_from": {"type": "string", "description": "Filter by schedule date from YYYY-MM-DD (optional)"},
                "date_to": {"type": "string", "description": "Filter by schedule date to YYYY-MM-DD (optional)"},
                "completed": {"type": "boolean", "description": "Filter by completed status (optional)"}
            },
            "required": []
        }
    },
    {
        "name": "get_visit_detail",
        "description": "Get full detail for a specific visit including site, customer, and tech info.",
        "input_schema": {
            "type": "object",
            "properties": {
                "visit_id": {"type": "integer", "description": "The visit id"}
            },
            "required": ["visit_id"]
        }
    },
    {
        "name": "search_customers",
        "description": "Search for customers by name. Use this to find a customer_id before creating work orders.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Customer name or partial name to search for"}
            },
            "required": ["name"]
        }
    },
    {
        "name": "search_sites",
        "description": "Search for sites by customer or site number. Use this to find a site_id before creating work orders.",
        "input_schema": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "integer", "description": "Filter by customer id (optional)"},
                "site_number": {"type": "integer", "description": "Filter by exact site number (optional)"},
                "address": {"type": "string", "description": "Search by partial address (optional)"}
            },
            "required": []
        }
    },
    {
        "name": "get_work_order_forms",
        "description": "Get available work order form types (e.g. installation, maintenance, repair). Use this to find the correct form_id when creating a work order.",
        "input_schema": {
            "type": "object",
            "properties": {
                "company_id": {"type": "integer", "description": "Filter by company id (optional)"}
            },
            "required": []
        }
    },
    {
        "name": "create_work_order",
        "description": "Create a new vendor work order. Always confirm the details with the user before calling this.",
        "input_schema": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "integer", "description": "The customer id"},
                "site_id": {"type": "integer", "description": "The site id"},
                "form_id": {"type": "integer", "description": "The form/work type id"},
                "vendor_id": {"type": "integer", "description": "The vendor id to assign (optional)"},
                "due_date": {"type": "string", "description": "Due date YYYY-MM-DD (optional)"},
                "schedule_date": {"type": "string", "description": "Scheduled date YYYY-MM-DD (optional)"},
                "urgency": {"type": "string", "description": "Urgency level e.g. Urgent, High, Normal (optional)"},
                "company_id": {"type": "integer", "description": "The company id"}
            },
            "required": ["customer_id", "site_id", "form_id", "company_id"]
        }
    },
    {
        "name": "find_nearest_techs",
        "description": "Find active technicians within a given radius (default 100 miles) of a job site, ranked by distance. Uses last clock-out location, last job site check-in, or GPS as fallback. Also shows how many jobs they have scheduled in the next 3 weeks.",
        "input_schema": {
            "type": "object",
            "properties": {
                "site_id": {"type": "integer", "description": "The site id of the job location"},
                "max_miles": {"type": "number", "description": "Maximum radius in miles (default 100)"},
                "date_from": {"type": "string", "description": "Start of scheduling window YYYY-MM-DD (default today)"},
                "date_to": {"type": "string", "description": "End of scheduling window YYYY-MM-DD (default 21 days from today)"}
            },
            "required": ["site_id"]
        }
    },
    {
        "name": "get_tech_schedule_summary",
        "description": "Get a summary of a technician's schedule for a date range — how many jobs per day, available slots, and job locations.",
        "input_schema": {
            "type": "object",
            "properties": {
                "tech_id": {"type": "integer", "description": "The tech id"},
                "date_from": {"type": "string", "description": "Start date YYYY-MM-DD"},
                "date_to": {"type": "string", "description": "End date YYYY-MM-DD"}
            },
            "required": ["tech_id", "date_from", "date_to"]
        }
    },
    {
        "name": "get_open_work_orders_near_site",
        "description": "Find open (Pending/Awaiting Approval) work orders within a radius of a given site. Useful for building route-based schedules.",
        "input_schema": {
            "type": "object",
            "properties": {
                "site_id": {"type": "integer", "description": "The center site id"},
                "max_miles": {"type": "number", "description": "Radius in miles (default 100)"},
                "company_id": {"type": "integer", "description": "Filter by company id (optional)"}
            },
            "required": ["site_id"]
        }
    },
    {
        "name": "get_work_order",
        "description": "Look up a specific work order by ID. Returns site_id, customer, address, status, due date, and form type. Use this first when the user mentions a work order number so you can get the site_id for routing and tech suggestions.",
        "input_schema": {
            "type": "object",
            "properties": {
                "work_order_id": {"type": "integer", "description": "The work order ID"}
            },
            "required": ["work_order_id"]
        }
    },
    {
        "name": "suggest_tech_for_job",
        "description": "Suggest the best technician to assign to a job site on a given date, based on route fit and proximity. For techs already scheduled that day, calculates how many extra miles adding this stop would add to their route (insertion cost). Also includes techs with no jobs that day ranked by distance. Use this when Sandra wants to know who to send.",
        "input_schema": {
            "type": "object",
            "properties": {
                "site_id": {"type": "integer", "description": "The site id of the new job"},
                "date": {"type": "string", "description": "The date to schedule YYYY-MM-DD"},
                "max_miles": {"type": "number", "description": "Max distance from site to consider a tech (default 300)"},
                "company_id": {"type": "integer", "description": "Filter by company id (optional)"}
            },
            "required": ["site_id", "date"]
        }
    },
    {
        "name": "find_replacement_techs",
        "description": "When a tech can't make it, find the best replacement(s) for each of their jobs on a given date. Returns each job site with ranked replacement suggestions based on route fit and proximity.",
        "input_schema": {
            "type": "object",
            "properties": {
                "tech_id": {"type": "integer", "description": "The tech who can't make it"},
                "date": {"type": "string", "description": "The date YYYY-MM-DD"},
                "max_miles": {"type": "number", "description": "Max radius to search for replacements (default 300)"}
            },
            "required": ["tech_id", "date"]
        }
    },
    {
        "name": "get_weekly_overview",
        "description": "Get a weekly overview of unassigned work orders — Pending status with no tech scheduled. Useful for Sandra to see what still needs to be dispatched this week.",
        "input_schema": {
            "type": "object",
            "properties": {
                "date_from": {"type": "string", "description": "Start of week YYYY-MM-DD (default today)"},
                "date_to": {"type": "string", "description": "End of week YYYY-MM-DD (default 7 days from today)"},
                "company_id": {"type": "integer", "description": "Filter by company id (optional)"}
            },
            "required": []
        }
    },
    {
        "name": "get_tech_workload",
        "description": "Check how many jobs a technician has scheduled in a given week. Flags if they are overloaded (more than 3 jobs/day on average).",
        "input_schema": {
            "type": "object",
            "properties": {
                "tech_id": {"type": "integer", "description": "The tech id"},
                "date_from": {"type": "string", "description": "Start date YYYY-MM-DD (default today)"},
                "date_to": {"type": "string", "description": "End date YYYY-MM-DD (default 7 days from today)"}
            },
            "required": ["tech_id"]
        }
    },
    {
        "name": "schedule_tech",
        "description": "Add a schedule entry for a technician (assign them to a visit or work order on a date).",
        "input_schema": {
            "type": "object",
            "properties": {
                "tech_id": {"type": "integer", "description": "The tech id"},
                "schedule_date": {"type": "string", "description": "Date YYYY-MM-DD"},
                "schedule_title": {"type": "string", "description": "Title/description of the schedule entry"},
                "schedule_type": {"type": "string", "description": "Type: visit, workorder, maintenance, or provider"},
                "location_id": {"type": "integer", "description": "ID of the related visit/workorder (optional)"},
                "schedule_time": {"type": "string", "description": "Time string e.g. '9:00 AM' (optional)"},
                "company_id": {"type": "integer", "description": "The company id"}
            },
            "required": ["tech_id", "schedule_date", "schedule_title", "schedule_type", "company_id"]
        }
    },
]


# ---------------------------------------------------------------------------
# Tool handlers
# ---------------------------------------------------------------------------

def get_techs(company_id: int = None):
    sql = """
        SELECT t.id, t.tech_name, t.phone_number, t.company_id, c.name as company_name
        FROM techs t
        LEFT JOIN companies c ON c.id = t.company_id
        WHERE t.deactivated = 0
    """
    params = []
    if company_id:
        sql += " AND t.company_id = %s"
        params.append(company_id)
    sql += " ORDER BY t.tech_name"
    return query(sql, tuple(params))


def get_tech_schedule(tech_id: int, date_from: str, date_to: str = None):
    if not date_to:
        date_to = date_from
    sql = """
        SELECT s.id, s.schedule_date, s.schedule_time, s.schedule_type,
               s.schedule_title, s.check_in, s.check_out, s.pickup,
               t.tech_name
        FROM schedules s
        JOIN techs t ON t.id = s.tech_id
        WHERE s.tech_id = %s
          AND s.schedule_date BETWEEN %s AND %s
        ORDER BY s.schedule_date, s.schedule_order
    """
    return query(sql, (tech_id, date_from, date_to))


def get_vendors(company_id: int = None):
    sql = """
        SELECT v.id, v.name, v.email, v.phone, v.city, v.state, v.service_area
        FROM vender v
        WHERE v.deactivated = 0
    """
    params = []
    if company_id:
        sql += " AND v.company_id = %s"
        params.append(company_id)
    sql += " ORDER BY v.name"
    return query(sql, tuple(params))


def get_vendor_work_orders(vendor_id: int = None, status: str = None,
                           date_from: str = None, date_to: str = None):
    sql = """
        SELECT wo.id, wo.status, wo.schedule_date, wo.due_date,
               v.name as vendor_name,
               cu.name as customer_name,
               s.address as site_address, s.city as site_city, s.state as site_state,
               vu.id as contractor_id,
               u.name as contractor_name
        FROM filtrex_one_work_orders wo
        LEFT JOIN vender v ON v.id = wo.vender_id
        LEFT JOIN customers cu ON cu.id = wo.customer_id
        LEFT JOIN sites s ON s.id = wo.site_id
        LEFT JOIN vender_users vu ON vu.id = wo.contractor_id
        LEFT JOIN users u ON u.id = vu.user_id
        WHERE wo.deactivated = 0
    """
    params = []
    if vendor_id:
        sql += " AND wo.vender_id = %s"
        params.append(vendor_id)
    if status:
        sql += " AND wo.status = %s"
        params.append(status)
    if date_from:
        sql += " AND wo.schedule_date >= %s"
        params.append(date_from)
    if date_to:
        sql += " AND wo.schedule_date <= %s"
        params.append(date_to)
    sql += " ORDER BY wo.schedule_date DESC LIMIT 50"
    return query(sql, tuple(params))


def assign_vendor_to_work_order(work_order_id: int, vendor_id: int,
                                contractor_id: int = None, schedule_date: str = None):
    sql = "UPDATE filtrex_one_work_orders SET vender_id = %s"
    params = [vendor_id]
    if contractor_id is not None:
        sql += ", contractor_id = %s"
        params.append(contractor_id)
    if schedule_date:
        sql += ", schedule_date = %s"
        params.append(schedule_date)
    sql += " WHERE id = %s"
    params.append(work_order_id)
    rows = execute(sql, tuple(params))
    return {"updated": rows, "work_order_id": work_order_id}


def get_visits(tech_id: int = None, date_from: str = None, date_to: str = None,
               completed: bool = None):
    sql = """
        SELECT v.id, v.visit_number, v.service_type, v.completed, v.arrival_time,
               t.tech_name,
               cu.name as customer_name,
               s.address as site_address, s.city, s.state,
               sc.schedule_date
        FROM visits v
        LEFT JOIN techs t ON t.id = v.tech_id
        LEFT JOIN customers cu ON cu.id = v.customer_id
        LEFT JOIN sites s ON s.id = v.site_id
        LEFT JOIN schedules sc ON sc.location_id = v.id AND sc.schedule_type = 'visit'
        WHERE 1=1
    """
    params = []
    if tech_id:
        sql += " AND v.tech_id = %s"
        params.append(tech_id)
    if date_from:
        sql += " AND sc.schedule_date >= %s"
        params.append(date_from)
    if date_to:
        sql += " AND sc.schedule_date <= %s"
        params.append(date_to)
    if completed is not None:
        sql += " AND v.completed = %s"
        params.append(1 if completed else 0)
    sql += " ORDER BY sc.schedule_date DESC LIMIT 50"
    return query(sql, tuple(params))


def get_visit_detail(visit_id: int):
    sql = """
        SELECT v.*, t.tech_name, t.phone_number as tech_phone,
               cu.name as customer_name,
               s.address, s.city, s.state, s.zip, s.phone_number as site_phone,
               sc.schedule_date, sc.schedule_time, sc.check_in, sc.check_out
        FROM visits v
        LEFT JOIN techs t ON t.id = v.tech_id
        LEFT JOIN customers cu ON cu.id = v.customer_id
        LEFT JOIN sites s ON s.id = v.site_id
        LEFT JOIN schedules sc ON sc.location_id = v.id AND sc.schedule_type = 'visit'
        WHERE v.id = %s
        LIMIT 1
    """
    rows = query(sql, (visit_id,))
    return rows[0] if rows else None


def search_customers(name: str):
    sql = """
        SELECT id, name, city, state, company_id
        FROM customers
        WHERE deactivated = 0 AND name LIKE %s
        ORDER BY name
        LIMIT 20
    """
    return query(sql, (f"%{name}%",))


def search_sites(customer_id: int = None, site_number: int = None, address: str = None):
    sql = """
        SELECT s.id, s.site_number, s.address, s.city, s.state, s.zip,
               c.name as customer_name, s.customer_id, s.company_id
        FROM sites s
        JOIN customers c ON c.id = s.customer_id
        WHERE s.deactivated = 0
    """
    params = []
    if customer_id:
        sql += " AND s.customer_id = %s"
        params.append(customer_id)
    if site_number:
        sql += " AND s.site_number = %s"
        params.append(site_number)
    if address:
        sql += " AND s.address LIKE %s"
        params.append(f"%{address}%")
    sql += " ORDER BY s.site_number LIMIT 20"
    return query(sql, tuple(params))


def get_work_order_forms(company_id: int = None):
    sql = "SELECT id, name FROM filtrex_one_forms WHERE deactivated = 0"
    params = []
    if company_id:
        sql += " AND company_id = %s"
        params.append(company_id)
    sql += " ORDER BY name"
    return query(sql, tuple(params))


def create_work_order(customer_id: int, site_id: int, form_id: int, company_id: int,
                      vendor_id: int = None, due_date: str = None, schedule_date: str = None,
                      urgency: str = None):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    sql = """
        INSERT INTO filtrex_one_work_orders
            (company_id, customer_id, site_id, form_id, vender_id, due_date, schedule_date,
             urgency, status, deactivated, created_at, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'Pending', 0, %s, %s)
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, (company_id, customer_id, site_id, form_id,
                              vendor_id, due_date, schedule_date, urgency, now, now))
            conn.commit()
            new_id = cur.lastrowid
        return {"created": True, "work_order_id": new_id}
    finally:
        conn.close()


def find_nearest_techs(site_id: int, max_miles: float = 100,
                       date_from: str = None, date_to: str = None):
    from datetime import timedelta
    today = date.today()
    if not date_from:
        date_from = today.strftime("%Y-%m-%d")
    if not date_to:
        date_to = (today + timedelta(days=21)).strftime("%Y-%m-%d")

    # Get the job site coordinates
    site = query("SELECT id, site_number, address, city, state, latitude, longitude FROM sites WHERE id = %s", (site_id,))
    if not site or not site[0]['latitude']:
        return {"error": f"Site {site_id} not found or has no coordinates"}
    site = site[0]
    job_lat, job_lon = float(site['latitude']), float(site['longitude'])

    # Get all active techs
    techs = query("""
        SELECT t.id, t.tech_name, t.phone_number, t.latitude as gps_lat, t.longitude as gps_lon, t.last_gps
        FROM techs t
        WHERE t.deactivated = 0
    """)

    results = []
    for tech in techs:
        tech_lat, tech_lon, source = None, None, None

        # 1. Most recent timesheet ending location (clock-out)
        ts = query("""
            SELECT ending_latitude, ending_longitude, clock_out
            FROM timesheet
            WHERE user_id = (SELECT user_id FROM techs WHERE id = %s)
              AND ending_latitude IS NOT NULL
            ORDER BY clock_out DESC LIMIT 1
        """, (tech['id'],))
        if ts and ts[0]['ending_latitude']:
            tech_lat = float(ts[0]['ending_latitude'])
            tech_lon = float(ts[0]['ending_longitude'])
            source = f"Last clock-out {ts[0]['clock_out'].strftime('%m/%d') if ts[0]['clock_out'] else 'unknown'}"

        # 2. Most recent schedule check-in site
        if not tech_lat:
            ci = query("""
                SELECT si.latitude, si.longitude, s.check_in
                FROM schedules s
                JOIN visits v ON v.id = s.location_id AND s.schedule_type = 'visit'
                JOIN sites si ON si.id = v.site_id
                WHERE s.tech_id = %s AND s.check_in IS NOT NULL AND si.latitude IS NOT NULL
                ORDER BY s.check_in DESC LIMIT 1
            """, (tech['id'],))
            if ci and ci[0]['latitude']:
                tech_lat = float(ci[0]['latitude'])
                tech_lon = float(ci[0]['longitude'])
                source = f"Last job check-in {ci[0]['check_in'].strftime('%m/%d') if ci[0]['check_in'] else 'unknown'}"

        # 3. Fallback to GPS
        if not tech_lat and tech['gps_lat']:
            tech_lat = float(tech['gps_lat'])
            tech_lon = float(tech['gps_lon'])
            source = f"GPS {tech['last_gps'].strftime('%m/%d') if tech['last_gps'] else 'unknown'}"

        if not tech_lat:
            continue

        distance = haversine_miles(job_lat, job_lon, tech_lat, tech_lon)
        if distance > max_miles:
            continue

        # Count scheduled jobs in window
        job_count = query("""
            SELECT COUNT(*) as cnt FROM schedules
            WHERE tech_id = %s AND schedule_date BETWEEN %s AND %s
        """, (tech['id'], date_from, date_to))
        scheduled_jobs = job_count[0]['cnt'] if job_count else 0
        max_jobs = 21 * 3  # 3 jobs/day × 21 days
        available_slots = max(0, max_jobs - scheduled_jobs)

        results.append({
            "tech_id": tech['id'],
            "tech_name": tech['tech_name'],
            "phone": tech['phone_number'],
            "distance_miles": round(distance, 1),
            "location_source": source,
            "scheduled_jobs": scheduled_jobs,
            "available_slots": available_slots,
            "lat": round(tech_lat, 6),
            "lng": round(tech_lon, 6),
        })

    results.sort(key=lambda x: x['distance_miles'])
    return {
        "job_site": f"{site['address']}, {site['city']}, {site['state']}",
        "techs_within_{}_miles".format(int(max_miles)): results
    }


def get_tech_schedule_summary(tech_id: int, date_from: str, date_to: str):
    rows = query("""
        SELECT s.schedule_date, s.schedule_title, s.schedule_type,
               s.check_in, s.check_out,
               si.city, si.state, si.latitude, si.longitude
        FROM schedules s
        LEFT JOIN visits v ON v.id = s.location_id AND s.schedule_type = 'visit'
        LEFT JOIN sites si ON si.id = v.site_id
        WHERE s.tech_id = %s AND s.schedule_date BETWEEN %s AND %s
        ORDER BY s.schedule_date, s.schedule_order
    """, (tech_id, date_from, date_to))

    by_date = {}
    for r in rows:
        d = str(r['schedule_date'])
        if d not in by_date:
            by_date[d] = []
        by_date[d].append({
            "title": r['schedule_title'],
            "type": r['schedule_type'],
            "location": f"{r['city']}, {r['state']}" if r['city'] else None,
            "checked_in": r['check_in'] is not None,
        })

    total_days = (datetime.strptime(date_to, "%Y-%m-%d") - datetime.strptime(date_from, "%Y-%m-%d")).days + 1
    return {
        "tech_id": tech_id,
        "date_range": f"{date_from} to {date_to}",
        "total_days": total_days,
        "days_with_jobs": len(by_date),
        "total_jobs": sum(len(v) for v in by_date.values()),
        "available_days": total_days - len(by_date),
        "schedule": by_date
    }


def get_open_work_orders_near_site(site_id: int, max_miles: float = 100, company_id: int = None):
    # Get center site coordinates
    center = query("SELECT latitude, longitude, address, city, state FROM sites WHERE id = %s", (site_id,))
    if not center or not center[0]['latitude']:
        return {"error": "Site not found or has no coordinates"}
    center = center[0]
    clat, clon = float(center['latitude']), float(center['longitude'])

    # Get open work orders with site coords
    sql = """
        SELECT wo.id, wo.status, wo.due_date, wo.schedule_date,
               wo.form_id, f.name as form_name,
               s.id as site_id, s.site_number, s.address, s.city, s.state,
               s.latitude, s.longitude,
               c.name as customer_name
        FROM filtrex_one_work_orders wo
        JOIN sites s ON s.id = wo.site_id
        JOIN customers c ON c.id = wo.customer_id
        LEFT JOIN filtrex_one_forms f ON f.id = wo.form_id
        WHERE wo.deactivated = 0 AND wo.end_time IS NULL
          AND wo.project_id IS NULL
          AND wo.status IN ('Pending', 'Awaiting Approval')
          AND s.latitude IS NOT NULL
    """
    params = []
    if company_id:
        sql += " AND wo.company_id = %s"
        params.append(company_id)

    all_wos = query(sql, tuple(params))

    nearby = []
    for wo in all_wos:
        dist = haversine_miles(clat, clon, float(wo['latitude']), float(wo['longitude']))
        if dist <= max_miles:
            nearby.append({
                "work_order_id": wo['id'],
                "status": wo['status'],
                "customer": wo['customer_name'],
                "site_id": wo['site_id'],
                "site_number": wo['site_number'],
                "address": f"{wo['address']}, {wo['city']}, {wo['state']}",
                "form": wo['form_name'],
                "due_date": str(wo['due_date']) if wo['due_date'] else None,
                "distance_miles": round(dist, 1),
                "lat": float(wo['latitude']),
                "lng": float(wo['longitude']),
            })

    nearby.sort(key=lambda x: x['distance_miles'])
    return {
        "center": f"{center['address']}, {center['city']}, {center['state']}",
        "radius_miles": max_miles,
        "open_work_orders_nearby": len(nearby),
        "work_orders": nearby
    }


def get_work_order(work_order_id: int):
    rows = query("""
        SELECT wo.id, wo.status, wo.due_date, wo.schedule_date,
               wo.site_id, wo.customer_id, wo.form_id, wo.vender_id, wo.contractor_id,
               f.name as form_name,
               c.name as customer_name,
               s.site_number, s.address, s.city, s.state, s.zip,
               s.latitude, s.longitude
        FROM filtrex_one_work_orders wo
        LEFT JOIN filtrex_one_forms f ON f.id = wo.form_id
        LEFT JOIN customers c ON c.id = wo.customer_id
        LEFT JOIN sites s ON s.id = wo.site_id
        WHERE wo.id = %s
        LIMIT 1
    """, (work_order_id,))
    return rows[0] if rows else {"error": f"Work order {work_order_id} not found"}


def suggest_tech_for_job(site_id: int, date: str, max_miles: float = 300, company_id: int = None):
    from datetime import timedelta

    # Get target site coords
    site = query("SELECT id, site_number, address, city, state, latitude, longitude FROM sites WHERE id = %s", (site_id,))
    if not site or not site[0]['latitude']:
        return {"error": f"Site {site_id} not found or has no coordinates"}
    site = site[0]
    job_lat, job_lon = float(site['latitude']), float(site['longitude'])
    job_site_label = f"{site['address']}, {site['city']}, {site['state']}"

    # Get all active techs
    tech_filter = " AND t.company_id = %s" if company_id else ""
    tech_params = (company_id,) if company_id else ()
    techs = query(f"""
        SELECT t.id, t.tech_name, t.phone_number, t.latitude as gps_lat, t.longitude as gps_lon, t.last_gps
        FROM techs t WHERE t.deactivated = 0{tech_filter}
    """, tech_params)

    results = []

    for tech in techs:
        # Get this tech's ordered stops for the date (visit and workOrder types only, must have site coords)
        stops = query("""
            SELECT s.schedule_order, s.schedule_type, s.schedule_title,
                   COALESCE(sv.site_id, wo.site_id) as site_id,
                   si.latitude, si.longitude, si.address, si.city, si.state
            FROM schedules s
            LEFT JOIN visits sv ON sv.id = s.location_id AND s.schedule_type = 'visit'
            LEFT JOIN filtrex_one_work_orders wo ON wo.id = s.location_id AND s.schedule_type = 'workOrder'
            LEFT JOIN sites si ON si.id = COALESCE(sv.site_id, wo.site_id)
            WHERE s.tech_id = %s AND s.schedule_date = %s
              AND s.schedule_type IN ('visit', 'workOrder')
              AND si.latitude IS NOT NULL
            ORDER BY s.schedule_order
        """, (tech['id'], date))

        # Get tech's starting location (same 3-source logic as find_nearest_techs)
        tech_lat, tech_lon, loc_source = None, None, None

        ts = query("""
            SELECT ending_latitude, ending_longitude, clock_out FROM timesheet
            WHERE user_id = (SELECT user_id FROM techs WHERE id = %s)
              AND ending_latitude IS NOT NULL
            ORDER BY clock_out DESC LIMIT 1
        """, (tech['id'],))
        if ts and ts[0]['ending_latitude']:
            tech_lat = float(ts[0]['ending_latitude'])
            tech_lon = float(ts[0]['ending_longitude'])
            loc_source = f"Last clock-out {ts[0]['clock_out'].strftime('%m/%d') if ts[0]['clock_out'] else ''}"

        if not tech_lat:
            ci = query("""
                SELECT si.latitude, si.longitude, s.check_in
                FROM schedules s
                JOIN visits v ON v.id = s.location_id AND s.schedule_type = 'visit'
                JOIN sites si ON si.id = v.site_id
                WHERE s.tech_id = %s AND s.check_in IS NOT NULL AND si.latitude IS NOT NULL
                ORDER BY s.check_in DESC LIMIT 1
            """, (tech['id'],))
            if ci and ci[0]['latitude']:
                tech_lat = float(ci[0]['latitude'])
                tech_lon = float(ci[0]['longitude'])
                loc_source = f"Last check-in {ci[0]['check_in'].strftime('%m/%d') if ci[0]['check_in'] else ''}"

        if not tech_lat and tech['gps_lat']:
            tech_lat = float(tech['gps_lat'])
            tech_lon = float(tech['gps_lon'])
            loc_source = f"GPS {tech['last_gps'].strftime('%m/%d') if tech['last_gps'] else ''}"

        if not tech_lat:
            continue

        dist_to_job = haversine_miles(job_lat, job_lon, tech_lat, tech_lon)
        if dist_to_job > max_miles:
            continue

        if not stops:
            # Tech has no jobs that day — rank by distance from current location
            results.append({
                "tech_id": tech['id'],
                "tech_name": tech['tech_name'],
                "phone": tech['phone_number'],
                "jobs_that_day": 0,
                "distance_to_site_miles": round(dist_to_job, 1),
                "added_miles": round(dist_to_job, 1),
                "best_insertion": "Only stop of the day",
                "location_source": loc_source,
                "recommendation": "free day",
            })
        else:
            # Build ordered coordinate list: [tech_start] + stops
            coords = [(tech_lat, tech_lon)] + [(float(s['latitude']), float(s['longitude'])) for s in stops]
            stop_labels = [f"{s['address']}, {s['city']}, {s['state']}" for s in stops]

            # Current route total miles
            current_miles = sum(haversine_miles(coords[i][0], coords[i][1], coords[i+1][0], coords[i+1][1])
                                for i in range(len(coords) - 1))

            # Try inserting new job at each position (after index i)
            best_added = float('inf')
            best_label = ""
            new_job = (job_lat, job_lon)

            for i in range(len(coords)):
                before = coords[i]
                after = coords[i + 1] if i + 1 < len(coords) else None

                if after is None:
                    # Append at end
                    added = haversine_miles(before[0], before[1], new_job[0], new_job[1])
                    label = f"After stop {i} ({stop_labels[i-1] if i > 0 else 'start'})"
                else:
                    # Insert between i and i+1
                    original_leg = haversine_miles(before[0], before[1], after[0], after[1])
                    new_leg = (haversine_miles(before[0], before[1], new_job[0], new_job[1]) +
                               haversine_miles(new_job[0], new_job[1], after[0], after[1]))
                    added = new_leg - original_leg
                    if i == 0:
                        label = f"First stop, before {stop_labels[0]}"
                    else:
                        label = f"Between stop {i} and stop {i+1}"

                if added < best_added:
                    best_added = added
                    best_label = label

            results.append({
                "tech_id": tech['id'],
                "tech_name": tech['tech_name'],
                "phone": tech['phone_number'],
                "jobs_that_day": len(stops),
                "current_route_miles": round(current_miles, 1),
                "distance_to_site_miles": round(dist_to_job, 1),
                "added_miles": round(best_added, 1),
                "best_insertion": best_label,
                "location_source": loc_source,
                "recommendation": "route fit" if best_added < 30 else "detour",
            })

    # Sort: best route fits first (fewest added miles)
    results.sort(key=lambda x: x['added_miles'])

    return {
        "job_site": job_site_label,
        "date": date,
        "suggestions": results
    }


def find_replacement_techs(tech_id: int, date: str, max_miles: float = 300):
    # Get the absent tech's jobs for the day
    jobs = query("""
        SELECT s.id, s.schedule_order, s.schedule_title, s.schedule_type, s.location_id,
               COALESCE(sv.site_id, wo.site_id) as site_id,
               si.address, si.city, si.state, si.latitude, si.longitude
        FROM schedules s
        LEFT JOIN visits sv ON sv.id = s.location_id AND s.schedule_type = 'visit'
        LEFT JOIN filtrex_one_work_orders wo ON wo.id = s.location_id AND s.schedule_type = 'workOrder'
        LEFT JOIN sites si ON si.id = COALESCE(sv.site_id, wo.site_id)
        WHERE s.tech_id = %s AND s.schedule_date = %s
          AND s.schedule_type IN ('visit', 'workOrder')
          AND si.latitude IS NOT NULL
        ORDER BY s.schedule_order
    """, (tech_id, date))

    tech = query("SELECT tech_name FROM techs WHERE id = %s", (tech_id,))
    tech_name = tech[0]['tech_name'] if tech else f"Tech {tech_id}"

    if not jobs:
        return {"message": f"{tech_name} has no scheduled jobs on {date}"}

    result = {
        "absent_tech": tech_name,
        "date": date,
        "jobs_to_reassign": []
    }

    for job in jobs:
        suggestions = suggest_tech_for_job(job['site_id'], date, max_miles)
        # Filter out the absent tech from suggestions
        filtered = [s for s in suggestions.get('suggestions', []) if s['tech_id'] != tech_id]
        result["jobs_to_reassign"].append({
            "schedule_id": job['id'],
            "job": job['schedule_title'],
            "site": f"{job['address']}, {job['city']}, {job['state']}",
            "top_replacements": filtered[:3]
        })

    return result


def get_weekly_overview(date_from: str = None, date_to: str = None, company_id: int = None):
    from datetime import timedelta
    today = date.today()
    if not date_from:
        date_from = today.strftime("%Y-%m-%d")
    if not date_to:
        date_to = (today + timedelta(days=7)).strftime("%Y-%m-%d")

    # Unassigned = Pending work orders with no schedule entry linking a tech
    sql = """
        SELECT wo.id, wo.status, wo.due_date, wo.schedule_date,
               f.name as form_name,
               c.name as customer_name,
               s.site_number, s.address, s.city, s.state
        FROM filtrex_one_work_orders wo
        LEFT JOIN filtrex_one_forms f ON f.id = wo.form_id
        LEFT JOIN customers c ON c.id = wo.customer_id
        LEFT JOIN sites s ON s.id = wo.site_id
        WHERE wo.deactivated = 0
          AND wo.end_time IS NULL
          AND wo.status = 'Pending'
          AND wo.project_id IS NULL
          AND NOT EXISTS (
              SELECT 1 FROM schedules sc
              WHERE sc.location_id = wo.id AND sc.schedule_type = 'workOrder'
          )
    """
    params = []
    if company_id:
        sql += " AND wo.company_id = %s"
        params.append(company_id)
    if date_from and date_to:
        sql += " AND (wo.due_date BETWEEN %s AND %s OR wo.schedule_date BETWEEN %s AND %s)"
        params.extend([date_from, date_to, date_from, date_to])

    sql += " ORDER BY wo.due_date ASC LIMIT 50"
    rows = query(sql, tuple(params))

    return {
        "week": f"{date_from} to {date_to}",
        "unassigned_count": len(rows),
        "unassigned_work_orders": rows
    }


def get_tech_workload(tech_id: int, date_from: str = None, date_to: str = None):
    from datetime import timedelta
    today = date.today()
    if not date_from:
        date_from = today.strftime("%Y-%m-%d")
    if not date_to:
        date_to = (today + timedelta(days=7)).strftime("%Y-%m-%d")

    tech = query("SELECT tech_name, phone_number FROM techs WHERE id = %s", (tech_id,))
    if not tech:
        return {"error": f"Tech {tech_id} not found"}

    rows = query("""
        SELECT schedule_date, COUNT(*) as job_count
        FROM schedules
        WHERE tech_id = %s AND schedule_date BETWEEN %s AND %s
          AND schedule_type IN ('visit', 'workOrder')
        GROUP BY schedule_date
        ORDER BY schedule_date
    """, (tech_id, date_from, date_to))

    total_days = (datetime.strptime(date_to, "%Y-%m-%d") - datetime.strptime(date_from, "%Y-%m-%d")).days + 1
    total_jobs = sum(r['job_count'] for r in rows)
    avg_per_day = round(total_jobs / total_days, 1) if total_days else 0
    overloaded = any(r['job_count'] > 3 for r in rows)

    return {
        "tech_id": tech_id,
        "tech_name": tech[0]['tech_name'],
        "phone": tech[0]['phone_number'],
        "date_range": f"{date_from} to {date_to}",
        "total_jobs": total_jobs,
        "avg_jobs_per_day": avg_per_day,
        "overloaded": overloaded,
        "daily_breakdown": [{"date": str(r['schedule_date']), "jobs": r['job_count']} for r in rows]
    }


def schedule_tech(tech_id: int, schedule_date: str, schedule_title: str,
                  schedule_type: str, company_id: int,
                  location_id: int = None, schedule_time: str = None):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    sql = """
        INSERT INTO schedules
            (tech_id, schedule_date, schedule_time, schedule_type, schedule_title,
             location_id, company_id, schedule_order, email_sent, created_at, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, 0, 0, %s, %s)
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, (tech_id, schedule_date, schedule_time, schedule_type,
                              schedule_title, location_id, company_id, now, now))
            conn.commit()
            new_id = cur.lastrowid
        return {"created": True, "schedule_id": new_id}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Dispatcher — called from main.py
# ---------------------------------------------------------------------------

def handle_tool(tool_name: str, tool_input: dict):
    if tool_name == "get_techs":
        return get_techs(**tool_input)
    elif tool_name == "get_tech_schedule":
        return get_tech_schedule(**tool_input)
    elif tool_name == "get_vendors":
        return get_vendors(**tool_input)
    elif tool_name == "get_vendor_work_orders":
        return get_vendor_work_orders(**tool_input)
    elif tool_name == "assign_vendor_to_work_order":
        return assign_vendor_to_work_order(**tool_input)
    elif tool_name == "get_visits":
        return get_visits(**tool_input)
    elif tool_name == "get_visit_detail":
        return get_visit_detail(**tool_input)
    elif tool_name == "search_customers":
        return search_customers(**tool_input)
    elif tool_name == "search_sites":
        return search_sites(**tool_input)
    elif tool_name == "get_work_order_forms":
        return get_work_order_forms(**tool_input)
    elif tool_name == "create_work_order":
        return create_work_order(**tool_input)
    elif tool_name == "find_nearest_techs":
        return find_nearest_techs(**tool_input)
    elif tool_name == "get_tech_schedule_summary":
        return get_tech_schedule_summary(**tool_input)
    elif tool_name == "get_open_work_orders_near_site":
        return get_open_work_orders_near_site(**tool_input)
    elif tool_name == "get_work_order":
        return get_work_order(**tool_input)
    elif tool_name == "suggest_tech_for_job":
        return suggest_tech_for_job(**tool_input)
    elif tool_name == "find_replacement_techs":
        return find_replacement_techs(**tool_input)
    elif tool_name == "get_weekly_overview":
        return get_weekly_overview(**tool_input)
    elif tool_name == "get_tech_workload":
        return get_tech_workload(**tool_input)
    elif tool_name == "schedule_tech":
        return schedule_tech(**tool_input)
    else:
        return {"error": f"Unknown tool: {tool_name}"}
