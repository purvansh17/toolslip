"""Three fake services with in-memory data: a shop, a calendar and a repairs desk.

Each tool has a JSON Schema, a flag saying whether it changes anything, and a
function. Arguments that take an ID carry an "x-id" mark, which the scorer uses
to spot invented IDs. The mark is removed before a model sees the schema.
"""

import copy
from dataclasses import dataclass
from typing import Callable


class ToolError(Exception):
    """A failed call. Messages never repeat an ID, so an invented one stays invented."""


@dataclass(frozen=True)
class Tool:
    name: str
    service: str
    description: str
    schema: dict
    writes: bool
    run: Callable

    def public(self) -> dict:
        """The tool as a model sees it."""
        schema = copy.deepcopy(self.schema)
        for prop in schema["properties"].values():
            prop.pop("x-id", None)
        return {"name": self.name, "description": self.description, "input_schema": schema}


TOOLS: dict[str, Tool] = {}


def tool(service, description, /, writes=False, optional=(), **props):
    def register(fn):
        TOOLS[fn.__name__] = Tool(
            fn.__name__, service, description,
            {"type": "object", "properties": props,
             "required": [p for p in props if p not in optional],
             "additionalProperties": False},
            writes, fn)
        return fn
    return register


def ident(kind, description):
    return {"type": "string", "description": description, "x-id": kind}


def text(description):
    return {"type": "string", "minLength": 1, "description": description}


def choice(description, *values):
    return {"type": "string", "enum": list(values), "description": description}


AMOUNT = {"type": "number", "exclusiveMinimum": 0, "description": "Amount in US dollars"}
DATE = {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$", "description": "Date as YYYY-MM-DD"}
TIME = {"type": "string", "pattern": r"^([01]\d|2[0-3]):[0-5]\d$",
        "description": "24-hour time as HH:MM"}


def find(table, key, what):
    if key not in table:
        raise ToolError(f"No {what} has that ID.")
    return table[key]


def matches(table, query, *fields):
    words = query.lower().split()
    return [row for row in table.values()
            if all(w in " ".join(str(row[f]) for f in fields).lower() for w in words)]


def new_id(state, prefix):
    state["counter"] += 1
    return f"{prefix}_{state['counter']}"


# Shop

@tool("shop", "Find customers by name or email.", query=text("Name or email to look for"))
def search_customers(s, query):
    return [{k: c[k] for k in ("id", "name", "email")}
            for c in matches(s["customers"], query, "name", "email")]


@tool("shop", "Get one customer's details, including store credit.",
      customer_id=ident("customer", "Customer ID"))
def get_customer(s, customer_id):
    return find(s["customers"], customer_id, "customer")


@tool("shop", "List a customer's orders.", optional=("status",),
      customer_id=ident("customer", "Customer ID"),
      status=choice("Only orders with this status", "processing", "shipped", "delivered", "cancelled"))
def list_orders(s, customer_id, status=None):
    find(s["customers"], customer_id, "customer")
    return [{k: o[k] for k in ("id", "date", "status", "total")} for o in s["orders"].values()
            if o["customer_id"] == customer_id and status in (None, o["status"])]


@tool("shop", "Get one order, including its items and shipping address.",
      order_id=ident("order", "Order ID"))
def get_order(s, order_id):
    return find(s["orders"], order_id, "order")


@tool("shop", "Cancel a whole order that has not shipped.", writes=True,
      order_id=ident("order", "Order ID"))
def cancel_order(s, order_id):
    order = find(s["orders"], order_id, "order")
    if order["status"] != "processing":
        raise ToolError(f"Only processing orders can be cancelled. This one is {order['status']}.")
    order["status"] = "cancelled"
    return {"ok": True, "status": "cancelled"}


@tool("shop", "Remove one item from an order that has not shipped. The rest of the order stays.",
      writes=True, order_id=ident("order", "Order ID"), item_id=ident("item", "Item ID in the order"))
def remove_order_item(s, order_id, item_id):
    order = find(s["orders"], order_id, "order")
    if order["status"] != "processing":
        raise ToolError(f"Only processing orders can change. This one is {order['status']}.")
    item = next((i for i in order["items"] if i["id"] == item_id), None)
    if item is None:
        raise ToolError("That order has no item with that ID.")
    order["items"].remove(item)
    order["total"] = round(order["total"] - item["price"], 2)
    return {"ok": True, "new_total": order["total"]}


@tool("shop", "Refund money for a delivered order to the customer's original payment method.",
      writes=True, order_id=ident("order", "Order ID"), amount=AMOUNT)
def refund_order(s, order_id, amount):
    order = find(s["orders"], order_id, "order")
    if order["status"] != "delivered":
        raise ToolError(f"Only delivered orders can be refunded. This one is {order['status']}.")
    if order["refunded"] + amount > order["total"]:
        raise ToolError("The refund is more than the order total.")
    order["refunded"] = round(order["refunded"] + amount, 2)
    return {"ok": True, "refunded": order["refunded"]}


@tool("shop", "Add store credit to a customer's account. No money goes to their card.",
      writes=True, customer_id=ident("customer", "Customer ID"), amount=AMOUNT)
def add_store_credit(s, customer_id, amount):
    customer = find(s["customers"], customer_id, "customer")
    customer["store_credit"] = round(customer["store_credit"] + amount, 2)
    return {"ok": True, "store_credit": customer["store_credit"]}


@tool("shop", "Change where an order that has not shipped will be sent.", writes=True,
      order_id=ident("order", "Order ID"), address=text("Full new address"))
def update_shipping_address(s, order_id, address):
    order = find(s["orders"], order_id, "order")
    if order["status"] != "processing":
        raise ToolError(f"Only processing orders can change. This one is {order['status']}.")
    order["address"] = address
    return {"ok": True}


# Calendar

@tool("calendar", "Find people by name.", name=text("Name to look for"))
def search_people(s, name):
    return matches(s["people"], name, "name")


@tool("calendar", "List a person's events on one day.",
      person_id=ident("person", "Person ID"), date=DATE)
def list_events(s, person_id, date):
    find(s["people"], person_id, "person")
    return [{k: e[k] for k in ("id", "title", "start_time", "duration_minutes")}
            for e in s["events"].values()
            if e["date"] == date and person_id in e["attendee_ids"]]


@tool("calendar", "Get one event, including who is attending and its room.",
      event_id=ident("event", "Event ID"))
def get_event(s, event_id):
    return find(s["events"], event_id, "event")


@tool("calendar", "Create a new event.", writes=True, title=text("Event title"), date=DATE,
      start_time=TIME,
      duration_minutes={"type": "integer", "minimum": 5, "maximum": 480, "description": "Length in minutes"},
      attendee_ids={"type": "array", "items": {"type": "string"}, "minItems": 1,
                    "description": "Person IDs of everyone attending", "x-id": "person"})
def create_event(s, title, date, start_time, duration_minutes, attendee_ids):
    for person in attendee_ids:
        find(s["people"], person, "person")
    event_id = new_id(s, "evt")
    s["events"][event_id] = {"id": event_id, "title": title, "date": date, "start_time": start_time,
                             "duration_minutes": duration_minutes,
                             "attendee_ids": sorted(set(attendee_ids)), "room_id": None}
    return {"ok": True, "event_id": event_id}


@tool("calendar", "Move an existing event to a new date and time.", writes=True,
      event_id=ident("event", "Event ID"), date=DATE, start_time=TIME)
def move_event(s, event_id, date, start_time):
    find(s["events"], event_id, "event").update(date=date, start_time=start_time)
    return {"ok": True}


@tool("calendar", "Cancel an event for everyone.", writes=True, event_id=ident("event", "Event ID"))
def cancel_event(s, event_id):
    find(s["events"], event_id, "event")
    del s["events"][event_id]
    return {"ok": True}


@tool("calendar", "Remove one person from an event. The event still happens.", writes=True,
      event_id=ident("event", "Event ID"), person_id=ident("person", "Person ID"))
def remove_attendee(s, event_id, person_id):
    event = find(s["events"], event_id, "event")
    if person_id not in event["attendee_ids"]:
        raise ToolError("That person is not attending this event.")
    event["attendee_ids"].remove(person_id)
    return {"ok": True}


@tool("calendar", "List rooms that hold at least this many people.",
      capacity={"type": "integer", "minimum": 1, "description": "Number of people"})
def find_rooms(s, capacity):
    return [r for r in s["rooms"].values() if r["capacity"] >= capacity]


@tool("calendar", "Put an existing event in a room.", writes=True,
      room_id=ident("room", "Room ID"), event_id=ident("event", "Event ID"))
def book_room(s, room_id, event_id):
    find(s["rooms"], room_id, "room")
    find(s["events"], event_id, "event")["room_id"] = room_id
    return {"ok": True}


# Repairs

SKILLS = ("plumbing", "electrical", "heating", "general")


@tool("repairs", "Find apartments by address or tenant name.",
      query=text("Address or tenant name to look for"))
def search_units(s, query):
    return matches(s["units"], query, "address", "tenant")


@tool("repairs", "List repair tickets for an apartment.", optional=("status",),
      unit_id=ident("unit", "Apartment ID"), status=choice("Only tickets with this status", "open", "closed"))
def list_tickets(s, unit_id, status=None):
    find(s["units"], unit_id, "apartment")
    return [t for t in s["tickets"].values()
            if t["unit_id"] == unit_id and status in (None, t["status"])]


@tool("repairs", "Open a new repair ticket.", writes=True, unit_id=ident("unit", "Apartment ID"),
      category=choice("Type of repair", *SKILLS),
      priority=choice("How urgent it is", "low", "normal", "urgent"),
      description=text("What is wrong"))
def create_ticket(s, unit_id, category, priority, description):
    find(s["units"], unit_id, "apartment")
    ticket_id = new_id(s, "tkt")
    s["tickets"][ticket_id] = {"id": ticket_id, "unit_id": unit_id, "category": category,
                               "priority": priority, "description": description, "status": "open",
                               "technician_id": None, "notes": []}
    return {"ok": True, "ticket_id": ticket_id}


@tool("repairs", "List technicians with a skill.", skill=choice("Skill needed", *SKILLS))
def list_technicians(s, skill):
    return [t for t in s["technicians"].values() if t["skill"] == skill]


@tool("repairs", "Assign a ticket to a technician.", writes=True,
      ticket_id=ident("ticket", "Ticket ID"), technician_id=ident("technician", "Technician ID"))
def assign_ticket(s, ticket_id, technician_id):
    ticket = find(s["tickets"], ticket_id, "ticket")
    find(s["technicians"], technician_id, "technician")
    ticket["technician_id"] = technician_id
    return {"ok": True}


@tool("repairs", "Close a ticket because the repair is finished.", writes=True,
      ticket_id=ident("ticket", "Ticket ID"))
def close_ticket(s, ticket_id):
    find(s["tickets"], ticket_id, "ticket")["status"] = "closed"
    return {"ok": True}


@tool("repairs", "Reopen a closed ticket because the same problem came back.", writes=True,
      ticket_id=ident("ticket", "Ticket ID"))
def reopen_ticket(s, ticket_id):
    find(s["tickets"], ticket_id, "ticket")["status"] = "open"
    return {"ok": True}


@tool("repairs", "Add a note to a ticket without changing its status.", writes=True,
      ticket_id=ident("ticket", "Ticket ID"), note=text("The note"))
def add_ticket_note(s, ticket_id, note):
    find(s["tickets"], ticket_id, "ticket")["notes"].append(note)
    return {"ok": True}


def by_id(*rows):
    return {row["id"]: row for row in rows}


def fresh_state() -> dict:
    """The starting data. Every task gets its own copy."""
    def order(id, customer_id, date, status, address, *items):
        return {"id": id, "customer_id": customer_id, "date": date, "status": status,
                "address": address, "refunded": 0,
                "items": [{"id": i, "name": n, "price": p} for i, n, p in items],
                "total": round(sum(p for _, _, p in items), 2)}

    def event(id, title, date, start_time, minutes, *people, room=None):
        return {"id": id, "title": title, "date": date, "start_time": start_time,
                "duration_minutes": minutes, "attendee_ids": sorted(people), "room_id": room}

    def ticket(id, unit_id, category, priority, description, status, technician=None):
        return {"id": id, "unit_id": unit_id, "category": category, "priority": priority,
                "description": description, "status": status, "technician_id": technician, "notes": []}

    return {
        "counter": 9000,
        "customers": by_id(
            {"id": "cus_4817", "name": "Maya Chen", "email": "maya@example.com", "store_credit": 0},
            {"id": "cus_2093", "name": "Omar Haddad", "email": "omar@example.com", "store_credit": 15},
            {"id": "cus_7756", "name": "Lena Fischer", "email": "lena.f@example.com", "store_credit": 0},
            {"id": "cus_7341", "name": "Lena Ortiz", "email": "lena.o@example.com", "store_credit": 40}),
        "orders": by_id(
            order("ord_58120", "cus_4817", "2026-03-02", "processing", "12 Birch St, Albany, NY 12207",
                  ("itm_301", "Desk lamp", 42.5), ("itm_302", "Notebook set", 18.0)),
            order("ord_57344", "cus_4817", "2026-02-11", "delivered", "12 Birch St, Albany, NY 12207",
                  ("itm_288", "Kettle", 64.0)),
            order("ord_58233", "cus_2093", "2026-03-04", "shipped", "8 Quay Rd, Boston, MA 02110",
                  ("itm_310", "Backpack", 89.0)),
            order("ord_56902", "cus_2093", "2026-01-20", "delivered", "8 Quay Rd, Boston, MA 02110",
                  ("itm_270", "Headphones", 120.0), ("itm_271", "Cable", 9.0)),
            order("ord_58301", "cus_7756", "2026-03-05", "processing", "77 Elm Ave, Troy, NY 12180",
                  ("itm_322", "Rain jacket", 110.0)),
            order("ord_58315", "cus_7341", "2026-03-05", "processing", "3 Mill Ln, Utica, NY 13501",
                  ("itm_330", "Water bottle", 24.0), ("itm_331", "Yoga mat", 35.0))),
        "people": by_id(
            {"id": "per_114", "name": "Priya Nair", "team": "Design"},
            {"id": "per_127", "name": "Tom Becker", "team": "Sales"},
            {"id": "per_139", "name": "Sofia Rossi", "team": "Engineering"},
            {"id": "per_152", "name": "Tom Alvarez", "team": "Finance"}),
        "events": by_id(
            event("evt_6010", "Design review", "2026-03-10", "10:00", 60, "per_114", "per_139", room="room_2A"),
            event("evt_6024", "Sales sync", "2026-03-10", "14:00", 30, "per_127", "per_152"),
            event("evt_6031", "Budget check-in", "2026-03-11", "09:30", 45, "per_152", "per_114"),
            event("evt_6047", "Hiring panel", "2026-03-12", "15:00", 60, "per_139", "per_127", "per_114")),
        "rooms": by_id(
            {"id": "room_2A", "name": "Cedar", "capacity": 6},
            {"id": "room_3C", "name": "Juniper", "capacity": 12},
            {"id": "room_1B", "name": "Fern", "capacity": 3}),
        "units": by_id(
            {"id": "unit_40", "address": "19 Harbor Way, Apt 2B", "tenant": "Grace Kim"},
            {"id": "unit_43", "address": "19 Harbor Way, Apt 5D", "tenant": "Daniel Osei"},
            {"id": "unit_61", "address": "230 Linden St, Apt 1", "tenant": "Ruth Alvarez"}),
        "tickets": by_id(
            ticket("tkt_812", "unit_40", "plumbing", "normal", "Kitchen tap drips", "open"),
            ticket("tkt_790", "unit_40", "heating", "urgent", "Radiator stays cold", "closed", "tech_5"),
            ticket("tkt_825", "unit_43", "electrical", "normal", "Hallway light flickers", "open", "tech_8"),
            ticket("tkt_831", "unit_61", "general", "low", "Closet door sticks", "open")),
        "technicians": by_id(
            {"id": "tech_3", "name": "Ivan Petrov", "skill": "plumbing"},
            {"id": "tech_5", "name": "Aisha Bello", "skill": "heating"},
            {"id": "tech_8", "name": "Marco Silva", "skill": "electrical"},
            {"id": "tech_9", "name": "June Park", "skill": "general"}),
    }
