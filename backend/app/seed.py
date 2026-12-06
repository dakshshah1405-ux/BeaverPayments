"""Reset the database and load demo data.

    python -m app.seed

UPAC rules and handbook text are summarized from the UPAC Requestor Handbook
(https://upac.psu.edu/handbook, read 11/30/2026). The section numbers are the handbook's.
ClubLedger's checks are advisory; the handbook is the authority.
"""
from datetime import date, timedelta

from .db import Base, SessionLocal, engine
from .models import (Approval, Budget, Expense, FundingRequest, HandbookSection, LineItem, Membership,
                     Organization, PolicyRule, Receipt, RequestItem, User)

HANDBOOK = [
    ("2.2.1", "Funding limit: share of program cost",
     "UPAC funds cannot exceed ninety percent (90%) of total program costs per budget submission. The organization "
     "covers at least 10% of the total program cost itself."),
    ("2.2.3", "Media and operational caps",
     "There is a cap of $10,000 per fiscal year on Publication and Broadcast Media and a $50 per fiscal year cap on "
     "Operational Funds."),
    ("2.4", "Items UPAC does not fund",
     "UPAC does not fund the purchase of or reimbursement for alcoholic beverages; donations or charitable "
     "contributions of money or products; philanthropic activities where the primary purpose is fund-raising; "
     "salaries or stipends; honoraria for faculty or staff speaking in their area of expertise; or miscellaneous expenses."),
    ("3.1.0.1", "Submission deadline",
     "Program and travel requests must be submitted at minimum 40 academic days prior to the event date or departure "
     "date. Equipment, media and operational requests are due by the last academic day of the fall semester."),
    ("3.1.0.4", "No financial commitments before approval",
     "Do not commit yourself financially (sign contracts, pay deposits, buy items) until written notification of UPAC "
     "funding has been received. UPAC does not fund retroactive expenses."),
    ("3.2.1.2", "Events must be open to all students",
     "UPAC will not consider funding for events that are not open to and marketed to the entire University Park "
     "student body. Programs must have a majority of University Park students in attendance (3.2.1.1)."),
    ("3.2.1.3", "Advertising",
     "Advertising must display the UPAC logo with 'Funded by the Student Initiated Fee'. UPAC does not fund "
     "advertising in The Daily Collegian, Centre Daily Times, Facebook, or Instagram."),
    ("3.2.1.6", "The 10% rule",
     "Organizations must have, at minimum, 10% of total program cost available in their ASA account at the time of "
     "budget submission."),
    ("3.2.1.8", "Event enhancement",
     "Event enhancement items such as decorations, bounce houses and one-time-use items are funded up to $15,000 per "
     "program. Sound, stage and lighting are not event enhancement."),
    ("3.2.2", "Speaking and performance fees",
     "No student group may be funded for more than $30,000 for Speaking/Performance Fees during an academic year. "
     "The cap includes taxes, transportation and lodging for the performer. Quotes for artist fees are required."),
    ("3.2.4.3", "Quotes from outside vendors",
     "For goods or services from outside vendors (rentals, performers, equipment, services), a copy of the written "
     "quote is required with the request. On-campus services need quotes from professional staff (3.2.4.2)."),
    ("3.2.5", "Food",
     "UPAC will fund up to $1,000.00 per event for food or food-related expenses, first-come, first-served. Napkins, "
     "plates and utensils count toward the food limit. Allergen labeling is required."),
    ("3.2.6.3", "Gifts and awards",
     "UPAC does not fund gifts or gifts that can be considered awards, including donations, scholarships, or stipends. "
     "Prizes and door prizes are not funded (2.4.1)."),
    ("3.2.6.4", "Giveaways",
     "Giveaways such as branded merchandise, pens, water bottles and tote bags are not funded. Experiential items "
     "that participants transform during the event may be funded."),
    ("3.3.3.5", "Travel lodging",
     "Lodging for travel is funded up to $65.00 per student per night. Registration is capped at $100.00 per person "
     "(3.3.3.6)."),
    ("3.4.0.2", "Equipment",
     "UPAC funds up to $5,000.00 in equipment purchases per fiscal year. One bid or quote per item, a university-"
     "approved storage letter and the mission statement are required (3.4.0.3)."),
]

RULES = [
    ("UPAC-DEADLINE", "deadline_days", "Requests are due at least 40 academic days before the event", None, None,
     {"academic_days": 40, "min_calendar_days": 56}, "3.1.0.1"),
    ("UPAC-FOOD-CAP", "category_cap", "Food is funded up to $1,000 per event", "food", 100000, {}, "3.2.5"),
    ("UPAC-PERFORMER-CAP", "category_cap", "Speaking/performance fees are capped at $30,000 per year", "performer",
     3000000, {}, "3.2.2"),
    ("UPAC-ENHANCE-CAP", "category_cap", "Event enhancement is capped at $15,000 per program", "enhancement",
     1500000, {}, "3.2.1.8"),
    ("UPAC-EQUIP-CAP", "category_cap", "Equipment is capped at $5,000 per fiscal year", "equipment", 500000, {},
     "3.4.0.2"),
    ("UPAC-90PCT", "max_share_of_cost", "UPAC funds at most 90% of the total program cost", None, None,
     {"max_pct": 90}, "2.2.1"),
    ("UPAC-10PCT", "min_account_balance", "10% of the program cost must be in the ASA account", None, None,
     {"min_pct": 10}, "3.2.1.6"),
    ("UPAC-NO-ALCOHOL", "disallowed_keywords", "Alcohol is never funded", None, None,
     {"keywords": ["alcohol", "beer", "wine", "liquor", "vodka", "whiskey", "champagne", "cocktail"]}, "2.4"),
    ("UPAC-NO-GIFTS", "disallowed_keywords", "Gifts, prizes, awards and giveaways are not funded", None, None,
     {"keywords": ["gift", "prize", "trophy", "scholarship", "stipend", "giveaway", "give-away", "swag", "t-shirt",
                   "tote bag", "water bottle"]}, "3.2.6.3"),
    ("UPAC-NO-DONATIONS", "disallowed_keywords", "Donations and fundraising are not funded", None, None,
     {"keywords": ["donation", "charity", "fundraiser", "fund-raiser", "fundraising"]}, "2.4"),
    ("UPAC-QUOTE", "quote_required", "Outside vendors need a written quote", None, None,
     {"categories": ["performer", "venue", "equipment", "enhancement"]}, "3.2.4.3"),
    ("UPAC-OPEN-ALL", "open_to_all", "Events must be open to the entire UP student body", None, None, {}, "3.2.1.2"),
    ("UPAC-AD-OUTLETS", "disallowed_keywords", "Ads in the Collegian, Centre Daily Times, Facebook or Instagram "
     "are not funded", None, None,
     {"categories": ["advertising"], "keywords": ["collegian", "centre daily times", "facebook", "instagram"]},
     "3.2.1.3"),
]


def seed(db, today: date | None = None) -> dict:
    today = today or date.today()
    org = Organization(name="South Asian Student Association (SASA)", adviser_limit_cents=50000)
    db.add(org)
    users = {
        "treasurer": User(name="Daksh Shah", psu_email="treasurer.demo@psu.edu"),
        "officer": User(name="Rohan Mehta", psu_email="officer.demo@psu.edu"),
        "member": User(name="Priya Patel", psu_email="member.demo@psu.edu"),
        "member2": User(name="Arjun Nair", psu_email="member2.demo@psu.edu"),
        "adviser": User(name="Dr. Anita Rao", psu_email="adviser.demo@psu.edu"),
    }
    db.add_all(users.values())
    db.flush()
    for key, u in users.items():
        db.add(Membership(user_id=u.id, org_id=org.id, role=key.rstrip("2")))

    for ref, title, text in HANDBOOK:
        db.add(HandbookSection(ref=ref, title=title, text=text))
    for code, rtype, title, cat, thr, params, ref in RULES:
        db.add(PolicyRule(code=code, rule_type=rtype, title=title, category=cat, threshold_cents=thr,
                          params=params, handbook_ref=ref))

    # past semesters (history for the Planner Agent) with approved spending
    history = {
        "Fall 2025": [("Food", 120000, 131000), ("Venue", 60000, 45000), ("Decorations", 40000, 22000),
                      ("Performers", 150000, 150000), ("Marketing", 20000, 9000)],
        "Spring 2026": [("Food", 130000, 118000), ("Venue", 50000, 50000), ("Decorations", 30000, 27000),
                        ("Performers", 150000, 140000), ("Marketing", 15000, 4000)],
    }
    for sem, lines in history.items():
        b = Budget(org_id=org.id, semester=sem, status="closed")
        db.add(b)
        db.flush()
        for cat, planned, spent in lines:
            li = LineItem(budget_id=b.id, category=cat, planned_cents=planned)
            db.add(li)
            db.flush()
            e = Expense(org_id=org.id, line_item_id=li.id, submitted_by=users["officer"].id, amount_cents=spent,
                        description=f"{sem} {cat.lower()}", status="approved")
            db.add(e)
            db.flush()
            db.add(Approval(expense_id=e.id, approver_id=users["treasurer"].id, role="treasurer", decision="approved"))

    # current semester
    cur = Budget(org_id=org.id, semester="Fall 2026", status="active")
    db.add(cur)
    db.flush()
    cur_lines = {}
    for cat, planned in [("Food", 130000), ("Venue", 50000), ("Decorations", 30000), ("Performers", 150000),
                         ("Marketing", 15000)]:
        li = LineItem(budget_id=cur.id, category=cat, planned_cents=planned)
        db.add(li)
        db.flush()
        cur_lines[cat] = li
    # one approved expense so Food shows spending, plus a pending one for the approvals demo
    e1 = Expense(org_id=org.id, line_item_id=cur_lines["Food"].id, submitted_by=users["member2"].id,
                 amount_cents=11250, description="Diwali mixer snacks", status="approved")
    db.add(e1)
    db.flush()
    db.add(Receipt(expense_id=e1.id, uploaded_by=users["member2"].id, file_path="seed-none", media_type="image/png",
                   store="Wegmans", purchase_date=today - timedelta(days=20), total_cents=11250, confirmed=True))
    db.add(Approval(expense_id=e1.id, approver_id=users["treasurer"].id, role="treasurer", decision="approved"))
    e2 = Expense(org_id=org.id, line_item_id=cur_lines["Decorations"].id, submitted_by=users["member2"].id,
                 amount_cents=4299, description="String lights for Garba Night", status="pending")
    db.add(e2)
    db.flush()
    db.add(Receipt(expense_id=e2.id, uploaded_by=users["member2"].id, file_path="seed-none", media_type="image/png",
                   store="Target", purchase_date=today - timedelta(days=3), total_cents=4299, confirmed=True))
    e3 = Expense(org_id=org.id, line_item_id=cur_lines["Performers"].id, submitted_by=users["officer"].id,
                 amount_cents=60000, description="DJ deposit (approved contract)", status="pending")
    db.add(e3)
    db.flush()
    db.add(Receipt(expense_id=e3.id, uploaded_by=users["officer"].id, file_path="seed-none", media_type="application/pdf",
                   store="DJ Sound Co.", purchase_date=today - timedelta(days=2), total_cents=60000, confirmed=True))

    # Garba Night funding request: food is over the $1,000 cap on purpose (demo step 3)
    req = FundingRequest(org_id=org.id, budget_id=cur.id, event_name="Garba Night",
                         event_date=today + timedelta(days=95), expected_attendance=300, open_to_all_students=True,
                         total_program_cost_cents=420000, asa_balance_cents=90000, created_by=users["treasurer"].id)
    req.items = [
        RequestItem(category="food", description="Catered dinner (samosas, chaat, chai)", vendor="Choolaah",
                    amount_cents=140000, has_quote=True),
        RequestItem(category="performer", description="DJ and dhol player, 4 hours", vendor="DJ Sound Co.",
                    amount_cents=120000, has_quote=True),
        RequestItem(category="venue", description="HUB Alumni Hall rental", vendor="HUB-Robeson Center",
                    amount_cents=60000, has_quote=True),
        RequestItem(category="enhancement", description="Decorations and dandiya sticks", vendor="Party City",
                    amount_cents=35000, has_quote=True),
    ]
    db.add(req)
    db.commit()
    return {"org_id": org.id, "users": {k: u.id for k, u in users.items()}, "request_id": req.id,
            "budget_id": cur.id, "lines": {k: v.id for k, v in cur_lines.items()},
            "expenses": {"lights_4299": e2.id, "dj_60000": e3.id}}


def reset_schema():
    """Drop everything and rebuild at the newest schema (demo data only; real data uses app.migrate)."""
    from alembic import command

    from .migrate import alembic_config
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    command.stamp(alembic_config(), "head", purge=True)


def main():
    reset_schema()
    with SessionLocal() as db:
        info = seed(db)
    print("Seeded:", info)


if __name__ == "__main__":
    main()
