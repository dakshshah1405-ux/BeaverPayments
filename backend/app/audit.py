from sqlalchemy.orm import Session

from .models import AuditLog


def audit(db: Session, user_id: int | None, action: str, detail: str = "", allowed: bool = True) -> None:
    """Write one audit row. Committed immediately so denied attempts are kept even when the
    request itself fails (QA-SE-01: denied attempts show up in the audit log)."""
    db.add(AuditLog(user_id=user_id, action=action, detail=detail, allowed=allowed))
    db.commit()
