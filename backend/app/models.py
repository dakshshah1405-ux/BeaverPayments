"""SQLAlchemy models. Follows the high-level class diagram (requirements doc, Figure 5).
Money is stored as integer cents."""
from datetime import date, datetime, timezone

from sqlalchemy import (JSON, Boolean, Date, DateTime, ForeignKey, Integer, String, Text, TypeDecorator,
                        UniqueConstraint, true)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def now():
    return datetime.now(timezone.utc)


class UTCDateTime(TypeDecorator):
    """Stored as UTC. SQLite drops the timezone, so add it back when reading; otherwise the
    browser shows UTC times as local times."""
    impl = DateTime(timezone=True)
    cache_ok = True

    def process_result_value(self, value, dialect):
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


class Organization(Base):
    __tablename__ = "organizations"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    adviser_limit_cents: Mapped[int] = mapped_column(Integer, default=50000)
    # Off for SASA: the treasurer's approval is final. On (the class demo): large expenses also need the adviser.
    require_adviser_signoff: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())


# Where the money for an expense comes from, and which account it left from.
FUNDING_SOURCES = ("club", "upac")
PAID_FROM = ("asa", "bank", "upac")
SPENT_STATUSES = ("approved", "paid")   # counts as money spent in budgets and event sheets
EVENT_KINDS = ("cultural", "social", "sports", "general", "other")
REVENUE_SOURCES = ("tickets", "sponsorship", "donation", "merch", "dues", "other")


class EventTag(Base):
    """An event the club tracks money for (Diwali, Garba Night, Formal...). Submitters pick it from a dropdown."""
    __tablename__ = "event_tags"
    __table_args__ = (UniqueConstraint("org_id", "name", name="uq_event_tags_org_name"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"))
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(20), default="other")         # see EVENT_KINDS
    event_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    semester: Mapped[str | None] = mapped_column(String(20), nullable=True)
    planned_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)   # the event's own budget
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    psu_email: Mapped[str] = mapped_column(String(200), unique=True)


class Membership(Base):
    __tablename__ = "memberships"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"))
    role: Mapped[str] = mapped_column(String(20))  # treasurer | officer | member | adviser | viewer (read-only)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(20), default="active")  # active | invited | removed
    user: Mapped[User] = relationship()
    org: Mapped[Organization] = relationship()


class Budget(Base):
    __tablename__ = "budgets"
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"))
    semester: Mapped[str] = mapped_column(String(20))  # e.g. "Fall 2026"
    status: Mapped[str] = mapped_column(String(20), default="active")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now)
    line_items: Mapped[list["LineItem"]] = relationship(back_populates="budget", cascade="all, delete-orphan",
                                                        order_by="LineItem.id")


class LineItem(Base):
    __tablename__ = "line_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    budget_id: Mapped[int] = mapped_column(ForeignKey("budgets.id"))
    category: Mapped[str] = mapped_column(String(100))
    planned_cents: Mapped[int] = mapped_column(Integer)
    budget: Mapped[Budget] = relationship(back_populates="line_items")


class PolicyRule(Base):
    __tablename__ = "policy_rules"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)          # e.g. UPAC-FOOD-CAP
    rule_type: Mapped[str] = mapped_column(String(40))                  # see rules/engine.py
    title: Mapped[str] = mapped_column(String(200))
    category: Mapped[str | None] = mapped_column(String(40), nullable=True)
    threshold_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    params: Mapped[dict] = mapped_column(JSON, default=dict)
    handbook_ref: Mapped[str] = mapped_column(String(40))               # e.g. "3.2.5"
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class HandbookSection(Base):
    __tablename__ = "handbook_sections"
    id: Mapped[int] = mapped_column(primary_key=True)
    ref: Mapped[str] = mapped_column(String(40), unique=True)
    title: Mapped[str] = mapped_column(String(200))
    text: Mapped[str] = mapped_column(Text)


class FundingRequest(Base):
    __tablename__ = "funding_requests"
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"))
    budget_id: Mapped[int | None] = mapped_column(ForeignKey("budgets.id"), nullable=True)
    event_id: Mapped[int | None] = mapped_column(ForeignKey("event_tags.id"), nullable=True)
    event_name: Mapped[str] = mapped_column(String(200))
    event_date: Mapped[date] = mapped_column(Date)
    expected_attendance: Mapped[int] = mapped_column(Integer, default=0)
    open_to_all_students: Mapped[bool] = mapped_column(Boolean, default=True)
    total_program_cost_cents: Mapped[int] = mapped_column(Integer, default=0)
    asa_balance_cents: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="draft")   # draft | ready
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now)
    validated_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    items: Mapped[list["RequestItem"]] = relationship(back_populates="request", cascade="all, delete-orphan",
                                                      order_by="RequestItem.id")
    flags: Mapped[list["Flag"]] = relationship(back_populates="request", cascade="all, delete-orphan",
                                               order_by="Flag.id")

    @property
    def requested_cents(self) -> int:
        return sum(i.amount_cents for i in self.items)


class RequestItem(Base):
    __tablename__ = "request_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("funding_requests.id"))
    category: Mapped[str] = mapped_column(String(40))  # food | performer | venue | equipment | advertising | enhancement | travel | other
    description: Mapped[str] = mapped_column(String(300))
    amount_cents: Mapped[int] = mapped_column(Integer)
    vendor: Mapped[str] = mapped_column(String(200), default="")
    has_quote: Mapped[bool] = mapped_column(Boolean, default=False)
    request: Mapped[FundingRequest] = relationship(back_populates="items")


class Flag(Base):
    __tablename__ = "flags"
    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("funding_requests.id"))
    item_id: Mapped[int | None] = mapped_column(ForeignKey("request_items.id", ondelete="SET NULL"), nullable=True)
    rule_id: Mapped[int | None] = mapped_column(ForeignKey("policy_rules.id"), nullable=True)
    kind: Mapped[str] = mapped_column(String(20))          # violation | question
    source: Mapped[str] = mapped_column(String(20))        # agent | rules
    message: Mapped[str] = mapped_column(Text)
    handbook_ref: Mapped[str | None] = mapped_column(String(40), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="open")  # open | accepted | dismissed | resolved
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    suggestion_id: Mapped[int | None] = mapped_column(ForeignKey("agent_suggestions.id"), nullable=True)
    request: Mapped[FundingRequest] = relationship(back_populates="flags")
    rule: Mapped[PolicyRule | None] = relationship()


class Expense(Base):
    """Money going out: a member's reimbursement or a bill from a vendor."""
    __tablename__ = "expenses"
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"))
    kind: Mapped[str] = mapped_column(String(20), default="reimbursement", server_default="reimbursement")  # reimbursement | vendor
    line_item_id: Mapped[int | None] = mapped_column(ForeignKey("line_items.id"), nullable=True)
    event_id: Mapped[int | None] = mapped_column(ForeignKey("event_tags.id"), nullable=True)
    event_other: Mapped[str | None] = mapped_column(String(120), nullable=True)   # typed name when "Other" was picked
    funding_source: Mapped[str] = mapped_column(String(10), default="club", server_default="club")  # club | upac
    payee_name: Mapped[str | None] = mapped_column(String(200), nullable=True)    # vendor, or the person repaid
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    submitted_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    amount_cents: Mapped[int] = mapped_column(Integer)
    description: Mapped[str] = mapped_column(String(300), default="")
    # pending | waiting_adviser | approved | rejected | paid
    status: Mapped[str] = mapped_column(String(30), default="pending")
    over_budget: Mapped[bool] = mapped_column(Boolean, default=False)
    reject_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now)
    paid_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    paid_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    paid_from: Mapped[str | None] = mapped_column(String(10), nullable=True)      # asa | bank | upac
    payment_ref: Mapped[str | None] = mapped_column(String(200), nullable=True)   # check no., Zelle/Venmo note
    line_item: Mapped[LineItem | None] = relationship()
    event: Mapped[EventTag | None] = relationship()
    submitter: Mapped[User] = relationship(foreign_keys=[submitted_by])
    payer: Mapped[User | None] = relationship(foreign_keys=[paid_by])

    @property
    def event_label(self) -> str:
        if self.event is not None:
            return self.event.name
        return f"Other: {self.event_other}" if self.event_other else "General"
    receipt: Mapped["Receipt | None"] = relationship(back_populates="expense", uselist=False, cascade="all, delete-orphan")
    approvals: Mapped[list["Approval"]] = relationship(back_populates="expense", order_by="Approval.id")


class Receipt(Base):
    __tablename__ = "receipts"
    id: Mapped[int] = mapped_column(primary_key=True)
    expense_id: Mapped[int | None] = mapped_column(ForeignKey("expenses.id"), nullable=True)
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    file_path: Mapped[str] = mapped_column(String(500))
    media_type: Mapped[str] = mapped_column(String(50))
    store: Mapped[str | None] = mapped_column(String(200), nullable=True)
    purchase_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    total_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    expense: Mapped[Expense | None] = relationship(back_populates="receipt")


class Approval(Base):
    __tablename__ = "approvals"
    id: Mapped[int] = mapped_column(primary_key=True)
    expense_id: Mapped[int] = mapped_column(ForeignKey("expenses.id"))
    approver_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    role: Mapped[str] = mapped_column(String(20))
    decision: Mapped[str] = mapped_column(String(20))   # approved | rejected
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now)
    expense: Mapped[Expense] = relationship(back_populates="approvals")
    approver: Mapped[User] = relationship()


class Revenue(Base):
    """Money coming in for an event (tickets, sponsors...). UPAC money is not revenue: UPAC pays the
    expense directly, so it shows as UPAC-funded spending on the event sheet."""
    __tablename__ = "revenue"
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"))
    event_id: Mapped[int | None] = mapped_column(ForeignKey("event_tags.id"), nullable=True)   # None = General
    source: Mapped[str] = mapped_column(String(20), default="other")        # see REVENUE_SOURCES
    description: Mapped[str] = mapped_column(String(300), default="")
    amount_cents: Mapped[int] = mapped_column(Integer)
    received_on: Mapped[date] = mapped_column(Date)
    deposited_to: Mapped[str] = mapped_column(String(10), default="asa")    # asa | bank
    recorded_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now)
    event: Mapped[EventTag | None] = relationship()
    recorder: Mapped[User] = relationship()


class AgentTask(Base):
    __tablename__ = "agent_tasks"
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"))
    agent_type: Mapped[str] = mapped_column(String(30))   # orchestrator | planner | receipt | compliance | audit
    input: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="running")  # running | done | failed | degraded
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)


class AgentSuggestion(Base):
    __tablename__ = "agent_suggestions"
    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("agent_tasks.id"))
    kind: Mapped[str] = mapped_column(String(40))          # budget_line | flag | receipt_fields | answer
    content: Mapped[dict] = mapped_column(JSON, default=dict)
    citations: Mapped[list] = mapped_column(JSON, default=list)
    confidence: Mapped[float | None] = mapped_column(nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending | accepted | edited | rejected
    task: Mapped[AgentTask] = relationship()


class DecisionLog(Base):
    __tablename__ = "decision_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"))
    suggestion_id: Mapped[int | None] = mapped_column(ForeignKey("agent_suggestions.id"), nullable=True)
    subject: Mapped[str] = mapped_column(String(200))      # what was decided on, human readable
    decision: Mapped[str] = mapped_column(String(20))      # accepted | edited | rejected | approved | dismissed
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now)
    decider: Mapped[User] = relationship()


class Handoff(Base):
    """UC-05 Year-End Handoff: summary, audit report and the treasurer role transfer."""
    __tablename__ = "handoffs"
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"))
    from_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    to_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft | waiting_accept | done | cancelled
    summary: Mapped[str] = mapped_column(Text, default="")
    suggestion_id: Mapped[int | None] = mapped_column(ForeignKey("agent_suggestions.id"), nullable=True)
    pdf_key: Mapped[str | None] = mapped_column(String(200), nullable=True)
    csv_key: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now)
    sent_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    reminded_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    done_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    from_user: Mapped[User] = relationship(foreign_keys=[from_user_id])
    to_user: Mapped[User | None] = relationship(foreign_keys=[to_user_id])


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(100))
    detail: Mapped[str] = mapped_column(Text, default="")
    allowed: Mapped[bool] = mapped_column(Boolean, default=True)
    at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now)
