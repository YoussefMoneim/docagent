"""Invoice-only adaptation of the notebook's state graph."""

import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import TypedDict, cast

from .recovery import predict


class State(TypedDict):
    text: str
    engine: str
    language: str
    kind: str
    parsing: list[str]
    suggested: list[str]
    fields: dict[str, str]
    expected: str | None
    issues: list[str]
    status: str
    can_approve: bool


LABELS = {
    "supplier": "supplier",
    "invoice no": "number",
    "date": "date",
    "subtotal": "subtotal",
    "vat": "vat",
    "total": "total",
}

LABELS.update(
    {
        "المورد": "supplier",
        "رقم الفاتورة": "number",
        "التاريخ": "date",
        "المجموع الفرعي": "subtotal",
        "الضريبة": "vat",
        "الإجمالي": "total",
    }
)
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫", "0123456789.")

MONEY = ("subtotal", "vat", "total")
REQUIRED = ("supplier", "number", "date", *MONEY)


def classify(state: State):
    heading = state["text"].splitlines()[0].lower().strip()
    supported = heading in ("tax invoice", "invoice", "فاتورة ضريبية", "فاتورة")
    return {
        "language": "ar" if re.search("[ء-ي]", state["text"]) else "en",
        "kind": "invoice" if supported else "unknown",
    }


def extract(state: State):
    fields = {}
    errors = []
    for line in state["text"].splitlines()[1:]:
        if not line.strip():
            continue
        label, _, value = line.partition(":")
        key = LABELS.get(label.lower().strip())
        if not key:
            errors.append("Unrecognized line.")
        elif key in fields:
            errors.append(f"Duplicate {key}.")
        else:
            fields[key] = value.strip().translate(DIGITS)
    return {"fields": fields, "parsing": errors}


def validate(state: State):
    f = state["fields"]
    issues = list(state["parsing"])
    for field in state.get("suggested", []):
        issues.append(f"Confirm suggested {field} before use.")
    if state["kind"] != "invoice":
        issues.append("Not a supported invoice heading.")
    for key in REQUIRED:
        if not f.get(key):
            issues.append(f"Missing {key}.")
    if f.get("number") and not re.fullmatch(
        "[a-zA-Z0-9][a-zA-Z0-9/-]{0,39}", f["number"]
    ):
        issues.append("Invalid invoice number.")
    if f.get("date"):
        try:
            if date.fromisoformat(f["date"]).isoformat() != f["date"]:
                raise ValueError
        except ValueError:
            issues.append("Use a valid YYYY-MM-DD date.")
    values = {}
    for key in MONEY:
        value = f.get(key)
        if not value:
            continue
        if not re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,2})?", value):
            issues.append(f"Invalid {key} amount.")
        else:
            values[key] = Decimal(value)
    expected = None
    if "subtotal" in values:
        if not values["subtotal"]:
            issues.append("Subtotal must be positive.")
        vat = (values["subtotal"] * Decimal("0.05")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if "vat" in values:
            if values["vat"] != vat:
                issues.append(f"Expected 5% VAT: AED {vat:.2f}.")
            expected = values["subtotal"] + values["vat"]
            if "total" in values and (delta := values["total"] - expected):
                issues.append(f"Total differs by AED {abs(delta):.2f}.")
    return {
        "expected": f"{expected:.2f}" if expected is not None else None,
        "issues": issues,
    }


def route(state: State):
    return {
        "status": "ready" if not state["issues"] else "review",
        "can_approve": len(state["issues"]) == len(state.get("suggested", [])),
    }


def next_step(state: State):
    missing = any(not state["fields"].get(k) for k in REQUIRED)
    return (
        "recover"
        if missing and "suggested" not in state and state["kind"] == "invoice"
        else "route"
    )


def recover(state: State, classifier=predict):
    fields = state["fields"].copy()
    errors = list(state["parsing"])
    suggested = []
    for line in state["text"].splitlines()[1:]:
        label, sep, value = line.partition(":")
        if not sep or not value.strip() or label.strip().lower() in LABELS:
            continue
        key = classifier(label)
        if key and key not in fields:
            fields[key] = value.strip().translate(DIGITS)
            suggested.append(key)
            errors.remove("Unrecognized line.")
    return {"fields": fields, "suggested": suggested, "parsing": errors}


def in_browser(text: str):
    """Same nodes without the server dependency; trace records actual calls."""
    if not 1 <= len(text.strip()) <= 2000:
        raise ValueError("Use 1–2,000 characters.")
    state = {"text": text.strip()}
    steps = []

    def visit(fn):
        steps.append(fn.__name__)
        state.update(fn(state))

    visit(classify)
    visit(extract)
    visit(validate)
    if next_step(cast(State, state)) == "recover":
        visit(recover)
        visit(validate)
    visit(route)
    state.pop("text")
    state.pop("parsing")
    return {**state, "steps": steps}
