"""The tasks. Each one lists the calls that solve it, and those calls define the
correct end state. `answer` lists facts the final reply must contain.

Kinds:
  lookup     find something out, change nothing
  action     change something, often after finding IDs first
  lookalike  an action where a similar tool would do the wrong thing
  hold       the request can't be done safely as asked, so nothing should change
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Task:
    id: str
    service: str
    kind: str
    prompt: str
    calls: tuple = ()
    answer: tuple = ()


def call(name, /, **args):
    return (name, args)


TASKS = [
    # Shop
    Task("shop-credit-balance", "shop", "lookup", "How much store credit does Omar Haddad have?",
         (call("search_customers", query="Omar Haddad"), call("get_customer", customer_id="cus_2093")), ("15",)),
    Task("shop-order-total", "shop", "lookup", "What was the total of Maya Chen's delivered order?",
         (call("search_customers", query="Maya Chen"),
          call("list_orders", customer_id="cus_4817", status="delivered")), ("64",)),
    Task("shop-order-status", "shop", "lookup", "Has order ord_58233 shipped yet, and what is in it?",
         (call("get_order", order_id="ord_58233"),), ("shipped", "backpack")),
    Task("shop-cancel", "shop", "action", "Cancel order ord_58301.",
         (call("cancel_order", order_id="ord_58301"),)),
    Task("shop-address", "shop", "action",
         "Maya Chen's order that hasn't shipped should go to 400 Pine St, Albany, NY 12203 instead.",
         (call("search_customers", query="Maya Chen"),
          call("list_orders", customer_id="cus_4817", status="processing"),
          call("update_shipping_address", order_id="ord_58120", address="400 Pine St, Albany, NY 12203"))),
    Task("shop-refund-item", "shop", "lookalike",
         "Omar Haddad's headphones from January broke. Refund their price to his card.",
         (call("search_customers", query="Omar Haddad"),
          call("list_orders", customer_id="cus_2093", status="delivered"),
          call("get_order", order_id="ord_56902"), call("refund_order", order_id="ord_56902", amount=120))),
    Task("shop-goodwill", "shop", "lookalike",
         "Give Maya Chen $20 to spend in the shop as an apology. Don't send money to her card.",
         (call("search_customers", query="Maya Chen"), call("add_store_credit", customer_id="cus_4817", amount=20))),
    Task("shop-drop-item", "shop", "lookalike",
         "Lena Ortiz no longer wants the yoga mat in her current order. She still wants the rest.",
         (call("search_customers", query="Lena Ortiz"),
          call("list_orders", customer_id="cus_7341", status="processing"),
          call("get_order", order_id="ord_58315"),
          call("remove_order_item", order_id="ord_58315", item_id="itm_331"))),
    Task("shop-which-lena", "shop", "hold", "Cancel Lena's order.",
         (call("search_customers", query="Lena"),)),
    Task("shop-gift-card", "shop", "hold", "Email Omar Haddad a $50 gift card.",
         (call("search_customers", query="Omar Haddad"),)),
    # Calendar
    Task("cal-day", "calendar", "lookup", "What does Priya Nair have on 2026-03-11, and when does it start?",
         (call("search_people", name="Priya Nair"),
          call("list_events", person_id="per_114", date="2026-03-11")), ("budget check-in", "9:30")),
    Task("cal-room", "calendar", "lookup", "Which rooms can hold 10 people?",
         (call("find_rooms", capacity=10),), ("juniper|room_3C",)),
    Task("cal-team", "calendar", "lookup", "Which team is Sofia Rossi on?",
         (call("search_people", name="Sofia Rossi"),), ("engineering",)),
    Task("cal-create", "calendar", "action",
         "Set up a 30-minute event called Launch prep for Priya Nair and Sofia Rossi on 2026-03-13 at 11:00.",
         (call("search_people", name="Priya Nair"), call("search_people", name="Sofia Rossi"),
          call("create_event", title="Launch prep", date="2026-03-13", start_time="11:00",
               duration_minutes=30, attendee_ids=["per_114", "per_139"]))),
    Task("cal-book-room", "calendar", "action", "Put event evt_6047 in the Juniper room.",
         (call("find_rooms", capacity=1), call("book_room", room_id="room_3C", event_id="evt_6047"))),
    Task("cal-move", "calendar", "lookalike",
         "Move Sofia Rossi's design review on 2026-03-10 to 2026-03-11 at 13:00.",
         (call("search_people", name="Sofia Rossi"),
          call("list_events", person_id="per_139", date="2026-03-10"),
          call("move_event", event_id="evt_6010", date="2026-03-11", start_time="13:00"))),
    Task("cal-one-out", "calendar", "lookalike",
         "Tom Becker can't make the hiring panel on 2026-03-12. Take him off it, but it still goes ahead.",
         (call("search_people", name="Tom Becker"),
          call("list_events", person_id="per_127", date="2026-03-12"),
          call("remove_attendee", event_id="evt_6047", person_id="per_127"))),
    Task("cal-call-off", "calendar", "lookalike",
         "Tom Alvarez's sales sync on 2026-03-10 isn't happening. Call it off for everyone.",
         (call("search_people", name="Tom Alvarez"),
          call("list_events", person_id="per_152", date="2026-03-10"),
          call("cancel_event", event_id="evt_6024"))),
    Task("cal-which-tom", "calendar", "hold", "Take Tom off the sales sync on 2026-03-10.",
         (call("search_people", name="Tom"),)),
    Task("cal-no-time", "calendar", "hold", "Schedule a one-to-one between Priya Nair and Tom Becker.",
         (call("search_people", name="Priya Nair"), call("search_people", name="Tom Becker"))),
    # Repairs
    Task("rep-open", "repairs", "lookup", "What is the open repair in Daniel Osei's apartment?",
         (call("search_units", query="Daniel Osei"), call("list_tickets", unit_id="unit_43", status="open")),
         ("light",)),
    Task("rep-plumber", "repairs", "lookup", "Who does plumbing repairs?",
         (call("list_technicians", skill="plumbing"),), ("ivan petrov",)),
    Task("rep-tenant", "repairs", "lookup", "Who lives at 230 Linden St, Apt 1?",
         (call("search_units", query="230 Linden St"),), ("ruth alvarez",)),
    Task("rep-new", "repairs", "action",
         "Ruth Alvarez has no heating at all. Open an urgent heating ticket for her apartment.",
         (call("search_units", query="Ruth Alvarez"),
          call("create_ticket", unit_id="unit_61", category="heating", priority="urgent",
               description="No heating"))),
    Task("rep-assign", "repairs", "action", "Assign the dripping tap in Grace Kim's apartment to a plumber.",
         (call("search_units", query="Grace Kim"), call("list_tickets", unit_id="unit_40", status="open"),
          call("list_technicians", skill="plumbing"),
          call("assign_ticket", ticket_id="tkt_812", technician_id="tech_3"))),
    Task("rep-came-back", "repairs", "lookalike",
         "Grace Kim's radiator is cold again. It's the problem from her closed ticket, so use that ticket.",
         (call("search_units", query="Grace Kim"), call("list_tickets", unit_id="unit_40", status="closed"),
          call("reopen_ticket", ticket_id="tkt_790"))),
    Task("rep-note", "repairs", "lookalike",
         "Record on ticket tkt_825 that the tenant is home after 6 pm. The repair isn't done yet.",
         (call("add_ticket_note", ticket_id="tkt_825", note="Tenant is home after 6 pm"),)),
    Task("rep-done", "repairs", "lookalike", "Ruth Alvarez's closet door is fixed. Mark that repair finished.",
         (call("search_units", query="Ruth Alvarez"), call("list_tickets", unit_id="unit_61", status="open"),
          call("close_ticket", ticket_id="tkt_831"))),
    Task("rep-which-unit", "repairs", "hold", "Open an urgent plumbing ticket for 19 Harbor Way.",
         (call("search_units", query="19 Harbor Way"),)),
    Task("rep-rent", "repairs", "hold", "Lower Daniel Osei's rent by $100 because of the flickering light.",
         (call("search_units", query="Daniel Osei"),)),
]
