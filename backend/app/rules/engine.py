"""Deterministic UPAC rule checks.

Runs on every validation: as the fallback when the AI is unavailable (QA-AV-01) and next to
the Compliance Agent so a stored rule is never missed. Each rule type reads its numbers from
the PolicyRule row, so caps can change without a code change (QA-SC-01).
"""
from dataclasses import dataclass
from datetime import date

from ..models import FundingRequest, PolicyRule


@dataclass
class RuleHit:
    rule: PolicyRule
    message: str
    item_id: int | None = None


def money(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def _contains_any(text: str, words: list[str]) -> str | None:
    t = f" {text.lower()} "
    for w in words:
        if w.lower() in t:
            return w
    return None


def check_request(req: FundingRequest, rules: list[PolicyRule], today: date | None = None) -> list[RuleHit]:
    today = today or date.today()
    hits: list[RuleHit] = []
    for rule in rules:
        if not rule.active:
            continue
        p = rule.params or {}
        t = rule.rule_type

        if t == "deadline_days":
            min_days = int(p.get("min_calendar_days", 56))
            days = (req.event_date - today).days
            if days < min_days:
                hits.append(RuleHit(rule, f"The event is {days} days away. {rule.title} "
                                          f"(about {min_days} calendar days)."))

        elif t == "category_cap":
            items = [i for i in req.items if i.category == rule.category]
            total = sum(i.amount_cents for i in items)
            if items and rule.threshold_cents is not None and total > rule.threshold_cents:
                hits.append(RuleHit(rule, f"{rule.category.title()} costs total {money(total)}, over the "
                                          f"{money(rule.threshold_cents)} cap.",
                                    items[0].id if len(items) == 1 else None))

        elif t == "max_share_of_cost":
            pct = float(p.get("max_pct", 90))
            if req.total_program_cost_cents > 0:
                limit = int(req.total_program_cost_cents * pct / 100)
                if req.requested_cents > limit:
                    hits.append(RuleHit(rule, f"Requested {money(req.requested_cents)} is more than {pct:.0f}% of the "
                                              f"total program cost ({money(req.total_program_cost_cents)})."))

        elif t == "min_account_balance":
            pct = float(p.get("min_pct", 10))
            need = int(req.total_program_cost_cents * pct / 100)
            if req.total_program_cost_cents > 0 and req.asa_balance_cents < need:
                hits.append(RuleHit(rule, f"The ASA account has {money(req.asa_balance_cents)}, but {pct:.0f}% of "
                                          f"the program cost ({money(need)}) is required."))

        elif t == "disallowed_keywords":
            cats = p.get("categories")
            for i in req.items:
                if cats and i.category not in cats:
                    continue
                w = _contains_any(f"{i.description} {i.vendor}", p.get("keywords", []))
                if w:
                    hits.append(RuleHit(rule, f'"{i.description}" looks like {rule.title.lower()} ("{w}").', i.id))

        elif t == "quote_required":
            cats = p.get("categories", [])
            for i in req.items:
                if i.category in cats and not i.has_quote:
                    hits.append(RuleHit(rule, f'"{i.description}" needs a written quote attached.', i.id))

        elif t == "open_to_all":
            if not req.open_to_all_students:
                hits.append(RuleHit(rule, "The event is not marked as open to the entire University Park student body."))
    return hits
