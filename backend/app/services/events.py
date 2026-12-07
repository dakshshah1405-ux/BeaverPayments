"""Event tags (the dropdown on reimbursements and vendor bills) and club settings. Treasurer only for changes."""
from datetime import date

from fastapi import HTTPException
from sqlalchemy import update
from sqlalchemy.orm import Session

from ..audit import audit
from ..models import EVENT_KINDS, EventTag, Expense, Organization
from ..repositories import DecisionRepository, EventRepository


def event_view(ev: EventTag, spent: dict | None = None) -> dict:
    d = {"id": ev.id, "name": ev.name, "kind": ev.kind, "event_date": ev.event_date.isoformat() if ev.event_date else None,
         "semester": ev.semester, "planned_cents": ev.planned_cents, "active": ev.active}
    if spent is not None:
        d["spent_cents"] = spent.get(ev.id, 0)
    return d


class EventService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = EventRepository(db)

    def list(self, org_id: int, include_archived: bool = False) -> list[dict]:
        spent = self.repo.spent_by_event(org_id)
        return [event_view(ev, spent) for ev in self.repo.list(org_id, include_archived)]

    def _fields(self, org_id: int, data: dict, ev: EventTag | None) -> dict:
        out = {}
        if ev is None or "name" in data:
            name = " ".join((data.get("name") or "").split())[:120]
            if not name:
                raise HTTPException(422, "Give the event a name.")
            if name.lower() in ("general", "other"):
                raise HTTPException(422, f'"{name}" is already a built-in choice.')
            dup = self.repo.by_name(org_id, name)
            if dup is not None and (ev is None or dup.id != ev.id):
                raise HTTPException(409, f'There is already an event called "{dup.name}".')
            out["name"] = name
        if ev is None or "kind" in data:
            kind = data.get("kind") or "other"
            if kind not in EVENT_KINDS:
                raise HTTPException(422, f"Kind must be one of: {', '.join(EVENT_KINDS)}.")
            out["kind"] = kind
        if "event_date" in data:
            try:
                out["event_date"] = date.fromisoformat(data["event_date"]) if data.get("event_date") else None
            except ValueError:
                raise HTTPException(422, "Event date must be YYYY-MM-DD.")
        if "semester" in data:
            out["semester"] = (data.get("semester") or "").strip()[:20] or None
        if "planned_cents" in data:
            p = data.get("planned_cents")
            if p is not None and (not isinstance(p, int) or p < 0):
                raise HTTPException(422, "The event budget must be zero or more.")
            out["planned_cents"] = p
        if "active" in data:
            out["active"] = bool(data["active"])
        return out

    def create(self, org_id: int, user_id: int, data: dict) -> dict:
        ev = EventTag(org_id=org_id, created_by=user_id, **self._fields(org_id, data, None))
        self.db.add(ev)
        self.db.commit()
        audit(self.db, user_id, "event.create", ev.name)
        return event_view(ev, self.repo.spent_by_event(org_id))

    def update(self, org_id: int, user_id: int, event_id: int, data: dict) -> dict:
        ev = self.repo.get(org_id, event_id)
        if ev is None:
            raise HTTPException(404, "Event not found")
        for k, v in self._fields(org_id, data, ev).items():
            setattr(ev, k, v)
        self.db.commit()
        audit(self.db, user_id, "event.update", f"#{ev.id} {ev.name} active={ev.active}")
        return event_view(ev, self.repo.spent_by_event(org_id))

    def other_names(self, org_id: int) -> list[dict]:
        return [{"name": n, "count": c, "total_cents": t} for n, c, t in self.repo.other_names(org_id)]

    def absorb_other(self, org_id: int, user_id: int, event_id: int, name: str) -> dict:
        """Move every expense typed as "Other: <name>" onto this event tag."""
        ev = self.repo.get(org_id, event_id)
        if ev is None:
            raise HTTPException(404, "Event not found")
        name = (name or "").strip()
        if not name:
            raise HTTPException(422, "Which typed name should move to this event?")
        res = self.db.execute(update(Expense).where(Expense.org_id == org_id, Expense.event_id.is_(None),
                                                    Expense.event_other == name)
                              .values(event_id=ev.id, event_other=None))
        DecisionRepository(self.db).record(org_id, f'"Other: {name}" moved to event {ev.name}', "edited", user_id,
                                           f"{res.rowcount} expense(s)")
        self.db.commit()
        audit(self.db, user_id, "event.absorb", f"{name} -> #{ev.id} ({res.rowcount})")
        return {"moved": res.rowcount, "event": event_view(ev, self.repo.spent_by_event(org_id))}


class SettingsService:
    def __init__(self, db: Session):
        self.db = db

    def get(self, org_id: int) -> dict:
        org = self.db.get(Organization, org_id)
        return {"name": org.name, "require_adviser_signoff": org.require_adviser_signoff,
                "adviser_limit_cents": org.adviser_limit_cents}

    def update(self, org_id: int, user_id: int, data: dict) -> dict:
        org = self.db.get(Organization, org_id)
        if "require_adviser_signoff" in data:
            org.require_adviser_signoff = bool(data["require_adviser_signoff"])
        if "adviser_limit_cents" in data:
            lim = data["adviser_limit_cents"]
            if not isinstance(lim, int) or lim < 0:
                raise HTTPException(422, "The adviser limit must be zero or more.")
            org.adviser_limit_cents = lim
        self.db.commit()
        audit(self.db, user_id, "settings.update",
              f"adviser_signoff={org.require_adviser_signoff} limit={org.adviser_limit_cents}")
        return self.get(org_id)
