import os
import re
from pathlib import Path
from secrets import token_urlsafe
from threading import Lock
from time import monotonic, perf_counter
from typing import Annotated, Literal

from fastapi import Body, FastAPI, HTTPException, Response
from fastapi.openapi.models import Example
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .workflow import workflow

app = FastAPI(
    title="DocTriage",
    version="1.1.1",
    description=(
        "**Use synthetic invoices only.** Open `POST /triage`, click **Try it out**, "
        "choose a sample and click **Execute**. Copy `run_id` from the response into "
        "`POST /review` to approve or reject it. No payment or external action occurs.\n\n"
        "[Review desk](/) · [Source and tests](https://github.com/YoussefMoneim/docagent)"
    ),
    swagger_ui_parameters={"defaultModelsExpandDepth": -1},
)
static = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=static), name="static")


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(static / "index.html")


class Document(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    text: str = Field(min_length=1, max_length=2000)


class TriageResult(BaseModel):
    run_id: str
    status: Literal["ready", "review"]
    can_approve: bool
    language: Literal["ar", "en"]
    kind: Literal["invoice", "unknown"]
    fields: dict[str, str]
    expected: str | None
    issues: list[str]
    suggested: list[str] | None = None
    engine: str | None = None
    steps: list[str]
    ms: float = Field(
        description="Server-side workflow time in milliseconds, excluding network latency."
    )


class Decision(BaseModel):
    status: Literal["approved", "rejected"]


INVOICES: dict[str, Example] = {
    "mismatch": {
        "summary": "Arabic · AED 20 mismatch (approval blocked)",
        "value": {
            "text": """فاتورة ضريبية
المورد: دار الورق
رقم الفاتورة: SHJ-082
التاريخ: 2026-10-18
المجموع الفرعي: ٨٠٠٫٠٠
الضريبة: ٤٠٫٠٠
الإجمالي: ٨٦٠٫٠٠"""
        },
    },
    "balanced": {
        "summary": "English · balanced (ready for review)",
        "value": {
            "text": """Tax invoice
Supplier: Paper House
Invoice no: INV-204
Date: 2026-10-18
Subtotal: 1200.00
VAT: 60.00
Total: 1260.00"""
        },
    },
}


@app.post(
    "/triage",
    response_model=TriageResult,
    response_model_exclude_unset=True,
    summary="Check an Arabic or English invoice",
)
def triage(document: Annotated[Document, Body(openapi_examples=INVOICES)]):
    """Compare stated and calculated totals, then inspect `steps`, `issues` and `can_approve`. This does not approve the invoice."""
    start = perf_counter()
    result: dict = {"steps": []}
    for changes in workflow.stream({"text": document.text}, stream_mode="updates"):
        for step, update in changes.items():
            result["steps"].append(step)
            result.update(update)
    result["ms"] = round((perf_counter() - start) * 1000, 2)
    # Keep only the approval policy, never the invoice itself.
    result.pop("parsing", None)
    run_id = token_urlsafe(24)
    with lock:
        while pending:
            oldest = next(iter(pending))
            if len(pending) < 512 and pending[oldest][0] > monotonic():
                break
            del pending[oldest]
        pending[run_id] = (monotonic() + 600, result["can_approve"])
    return {**result, "run_id": run_id}


pending: dict[str, tuple[float, bool]] = {}
lock = Lock()


class Review(BaseModel):
    run_id: str = Field(max_length=64, examples=["paste-run-id-here"])
    action: Literal["approve", "reject"]


@app.post(
    "/review",
    summary="Approve or reject a single run",
    response_model=Decision,
    responses={
        409: {
            "description": "Approval blocked. Reject this run or correct the invoice and run triage again."
        },
        410: {
            "description": "Unknown, expired or already decided. Run triage again for a new ID."
        },
    },
)
def review(decision: Review):
    """Use the `run_id` from POST /triage. A successful decision consumes the ID. Pending IDs last at most ten minutes and are lost on server restart."""
    with lock:
        expires, allowed = pending.get(decision.run_id, (0, False))
        if expires <= monotonic():
            raise HTTPException(410, "Run unavailable. Check the invoice again.")
        if decision.action == "approve" and not allowed:
            raise HTTPException(409, "Correct the invoice and run the checks again.")
        del pending[decision.run_id]
    return {"status": "approved" if decision.action == "approve" else "rejected"}


@app.get("/version", summary="Identify the running API build")
def version(response: Response) -> dict[str, str | None]:
    """Return the public Git commit on Render, or null when it is unavailable."""
    response.headers["Cache-Control"] = "no-store"
    sha = os.getenv("RENDER_GIT_COMMIT", "")
    return {
        "version": app.version,
        "commit": sha if re.fullmatch("[0-9a-fA-F]{40}", sha) else None,
    }


@app.get("/health")
def health():
    return {"status": "ok"}
