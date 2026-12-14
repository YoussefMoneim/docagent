from pathlib import Path
from secrets import token_urlsafe
from threading import Lock
from time import monotonic, perf_counter
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .workflow import workflow

app = FastAPI(title="DocTriage")
static = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=static), name="static")


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(static / "index.html")


class Document(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    text: str = Field(min_length=1, max_length=2000)


@app.post("/triage")
def triage(document: Document):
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
    run_id: str = Field(max_length=64)
    action: Literal["approve", "reject"]


@app.post("/review")
def review(decision: Review):
    with lock:
        expires, allowed = pending.get(decision.run_id, (0, False))
        if expires <= monotonic():
            raise HTTPException(410, "Run unavailable. Check the invoice again.")
        if decision.action == "approve" and not allowed:
            raise HTTPException(409, "Correct the invoice and run the checks again.")
        del pending[decision.run_id]
    return {"status": "approved" if decision.action == "approve" else "rejected"}


@app.get("/health")
def health():
    return {"status": "ok"}
