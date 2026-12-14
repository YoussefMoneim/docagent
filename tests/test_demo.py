import pytest
from fastapi.testclient import TestClient

EN = """Tax invoice
Supplier: Paper House
Invoice no: INV-204
Date: 2026-10-18
Subtotal: 1200.00
VAT: 60.00
Total: 1260.00"""


def client():
    from app.main import app

    return TestClient(app)


def process(text):
    response = client().post("/triage", json={"text": text})
    assert response.status_code == 200, response.text
    return response.json()


def test_real_graph_on_balanced_invoice():
    r = process(EN)
    assert r["status"] == "ready"
    assert r["fields"]["number"] == "INV-204"
    assert r["expected"] == "1260.00"
    assert r["steps"] == ["classify", "extract", "validate", "route"]
    assert r["ms"] >= 0


AR = """فاتورة ضريبية
المورد: دار الورق
رقم الفاتورة: SHJ-082
التاريخ: 2026-10-18
المجموع الفرعي: ٨٠٠٫٠٠
الضريبة: ٤٠٫٠٠
الإجمالي: ٨٦٠٫٠٠"""


def test_arabic_mismatch_is_not_accepted():
    r = process(AR)
    assert r["language"] == "ar" and r["expected"] == "840.00"
    assert r["status"] == "review" and r["fields"]["total"] == "860.00"
    assert "20.00" in r["issues"][0]
    assert process(AR.replace("٨٦٠", "٨٤٠"))["status"] == "ready"


@pytest.mark.parametrize("bad", ["-10", "NaN", "1,2,60.00", "1260.000", "0", "1e3", ""])
def test_invalid_amounts_need_review(bad):
    assert process(EN.replace("1260.00", bad))["status"] == "review"


@pytest.mark.parametrize(
    "text",
    [
        EN.replace("2026-10-18", "2026-02-30"),
        EN + "\nTotal: 1260",
        EN.replace("Tax invoice", "Quotation"),
        EN.replace("Paper House", ""),
        EN.replace("60.00\nTotal: 1260", "40.00\nTotal: 1240"),
        "unrelated",
    ],
)
def test_incomplete_or_out_of_scope_not_ready(text):
    assert process(text)["status"] == "review"


@pytest.mark.parametrize("text", ["", "   ", "x" * 2001])
def test_input_size(text):
    assert client().post("/triage", json={"text": text}).status_code == 422


def test_recovery_handles_unfamiliar_label_but_requires_review():
    r = process(EN.replace("Invoice no", "Invoice refernce"))
    assert r["steps"] == [
        "classify",
        "extract",
        "validate",
        "recover",
        "validate",
        "route",
    ]
    assert r["fields"]["number"] == "INV-204"
    assert r["status"] == "review"
    assert "number" in r["suggested"]


def test_no_number_invented_and_no_retry_loop():
    r = process(EN.replace("Invoice no: INV-204", ""))
    assert r["steps"].count("recover") == 1
    assert not r["fields"].get("number") and r["status"] == "review"


def test_recovered_label_can_never_overwrite_an_existing_value():
    r = process(EN + "\nGrand total: 300")
    assert r["status"] == "review" and r["fields"]["total"] == "1260.00"


def decide(result, action):
    return client().post("/review", json={"run_id": result["run_id"], "action": action})


def test_approval_is_once_only_and_scoped_to_run():
    first, second = process(EN), process(EN)
    assert first["run_id"] != second["run_id"]
    assert decide(first, "approve").json()["status"] == "approved"
    assert decide(first, "reject").status_code == 410
    assert decide(second, "reject").json()["status"] == "rejected"


def test_reviewers_cannot_approve_bad_math():
    r = process(AR)
    assert decide(r, "approve").status_code == 409
    assert decide(r, "reject").status_code == 200


def test_manual_confirmation_after_field_recovery():
    r = process(EN.replace("Invoice no", "Invoice refernce"))
    assert decide(r, "approve").status_code == 200


def test_version_exposes_deployed_revision_without_caching(monkeypatch):
    sha = "f5976e4ba5bc851ce01dded3c2e07fb7dabb87d5"
    monkeypatch.setenv("RENDER_GIT_COMMIT", sha)
    api = client()
    result = api.get("/version")
    assert result.status_code == 200
    assert result.headers["cache-control"] == "no-store"
    assert result.json() == {
        "version": api.get("/openapi.json").json()["info"]["version"],
        "commit": sha,
    }


@pytest.mark.parametrize("value", [None, "not-a-revision", "a" * 41])
def test_version_omits_missing_or_invalid_commit(monkeypatch, value):
    if value is None:
        monkeypatch.delenv("RENDER_GIT_COMMIT", raising=False)
    else:
        monkeypatch.setenv("RENDER_GIT_COMMIT", value)
    assert client().get("/version").json()["commit"] is None


def test_health_is_independent_of_external_accounts():
    assert client().get("/health").json() == {"status": "ok"}


def test_browser_serves_workflow_not_legacy_proxy():
    page = client().get("/")
    assert page.status_code == 200
    assert "DocTriage" in page.text and "netlify" not in page.text
    assert "/triage" in client().get("/static/demo.js").text
    assert client().get("/README.md").status_code == 404


@pytest.mark.parametrize(
    "text",
    [
        EN,
        AR,
        "Other",
        EN.replace("Invoice no", "Invoice refernce"),
        EN.replace("Date", "Issue date"),
        EN.replace("Total:", "Due:"),
        EN.replace("INV-204", ""),
    ],
)
def test_portable_engine_matches_graph(text):
    from app.core import in_browser

    output = process(text)
    actual = in_browser(text)
    for key in [
        "steps",
        "fields",
        "issues",
        "expected",
        "status",
        "can_approve",
        "language",
        "kind",
        "suggested",
    ]:
        assert output.get(key) == actual.get(key)


def test_llm_unavailable_keeps_review_blocked(monkeypatch):
    import app.workflow as graph

    def offline(label):
        raise graph.Unavailable

    monkeypatch.setenv("DOCTRIAGE_RECOVERY", "local-llm")
    monkeypatch.setattr(graph, "predict_label", offline)
    r = process(EN.replace("Invoice no", "Invoice reference"))
    assert not r["can_approve"] and r["engine"] == "unavailable"


def test_blank_invoice_label_does_not_crash():
    assert process(EN.replace("Invoice no:", ":"))["can_approve"] is False


def test_in_browser_trims_same_whitespace():
    from app.core import in_browser

    with pytest.raises(ValueError):
        in_browser("    ")


def test_swagger_examples_demonstrate_a_block_and_an_approval():
    schema = client().get("/openapi.json").json()
    operation = schema["paths"]["/triage"]["post"]
    examples = operation["requestBody"]["content"]["application/json"]["examples"]
    for name, expected in [("mismatch", False), ("balanced", True)]:
        response = client().post("/triage", json=examples[name]["value"])
        assert response.status_code == 200
        r = response.json()
        assert r["can_approve"] is expected
        assert decide(r, "approve").status_code == (200 if expected else 409)


def test_review_docs_explain_rejected_and_consumed_runs():
    schema = client().get("/openapi.json").json()
    review = schema["paths"]["/review"]["post"]
    assert {"409", "410"} <= review["responses"].keys()
    assert "run_id" in review["description"]
    assert "can_approve" in schema["components"]["schemas"]["TriageResult"]["required"]


def test_cloud_review_links_to_browser_alternative_and_same_host_docs():
    page = client().get("/").text
    assert 'href="https://youssefmoneim.github.io/docagent/"' in page
    assert 'href="/docs"' in page
    assert 'href="https://github.com/YoussefMoneim/docagent"' in page
