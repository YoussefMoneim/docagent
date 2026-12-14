import pytest


@pytest.mark.local_llm
def test_live_label_in_langgraph(monkeypatch):
    from app.workflow import workflow

    monkeypatch.setenv("DOCTRIAGE_RECOVERY", "local-llm")
    text = "Invoice\nInvoice ID: A-22\nSubtotal: 100\nVAT: 5\nTotal: 109\nDate: 2026-01-01\nSupplier: Print"
    r = workflow.invoke({"text": text})
    assert r["engine"] == "local-llm"
    assert r["fields"]["number"] == "A-22"
    assert r["suggested"] == ["number"]
    assert not r["can_approve"]
