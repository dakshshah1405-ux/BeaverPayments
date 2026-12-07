"""Start a real (empty) database for the club: no demo people, expenses or budgets.

    python -m app.setup_org --treasurer-name "Your Name" --treasurer-email you@psu.edu

Creates the newest schema (keeping anything already there), the club, its treasurer and the
UPAC handbook sections and rules. The treasurer then adds event tags and invites members in the app.
Adviser sign-off is off: the treasurer's approval is final (switch it on under Settings)."""
import argparse

from sqlalchemy import select

from .db import SessionLocal
from .migrate import upgrade
from .models import HandbookSection, Membership, Organization, User
from .seed import add_handbook_and_rules


def setup(db, org_name: str, treasurer_name: str, treasurer_email: str) -> dict:
    if db.scalar(select(Organization)) is not None:
        raise SystemExit("This database already has a club. Nothing was changed.")
    org = Organization(name=org_name, require_adviser_signoff=False)
    db.add(org)
    user = db.scalar(select(User).where(User.psu_email == treasurer_email))
    if user is None:
        user = User(name=treasurer_name, psu_email=treasurer_email)
        db.add(user)
    db.flush()
    db.add(Membership(user_id=user.id, org_id=org.id, role="treasurer"))
    if db.scalar(select(HandbookSection)) is None:
        add_handbook_and_rules(db)
    db.commit()
    return {"org_id": org.id, "treasurer_id": user.id}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--org-name", default="South Asian Student Association (SASA)")
    ap.add_argument("--treasurer-name", required=True)
    ap.add_argument("--treasurer-email", required=True)
    a = ap.parse_args()
    upgrade()
    with SessionLocal() as db:
        info = setup(db, a.org_name, a.treasurer_name.strip(), a.treasurer_email.strip().lower())
    print(f"Created {a.org_name} with treasurer {a.treasurer_name}: {info}")


if __name__ == "__main__":
    main()
