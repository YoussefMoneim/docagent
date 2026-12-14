# DocTriage · Bilingual invoice review

[**Try in your browser**](https://youssefmoneim.github.io/docagent/) · [**Run on Docker / Render**](https://doctriage-invoices.onrender.com/) · [Interactive API](https://doctriage-invoices.onrender.com/docs) · [Model comparison](evaluation/README.md) · [Build and tests](https://github.com/YoussefMoneim/docagent/actions/workflows/doctriage.yml)

**Try it:** Change the last amount in the Arabic sample from `٨٦٠٫٠٠` to `٨٤٠٫٠٠`. Run checks again. The workflow now allows a reviewer to approve it. Try the misspelled label to see a recovery pass, or remove the invoice number to see why a retry cannot fill in missing evidence.

![Arabic invoice with a mismatched total](qa/review.png)

## What runs where

- **Public demo:** Python runs in your browser via [Pyodide](https://github.com/pyodide/pyodide/tree/0.29.3) (MPL-2.0). No login or model downloads; the first load fetches the Python runtime. Approval is a one-tab simulation. The browser uses the same [validation and recovery functions](app/core.py) as the server, with a lightweight driver instead of LangGraph.
- **Docker API:** FastAPI, LangGraph, single-use review decisions and live API docs. GitHub Actions builds and smoke-tests this container before publishing the browser app. GitHub Pages does **not** host the API.
- **Local LLM experiment:** Qwen3-0.6B classified 24/30 synthetic field labels correctly versus 16/30 for the default classifier. But it made four wrong suggestions versus one. That is why suggestions require human confirmation. These are label-level results, not invoice accuracy. [Read the mistakes, raw results and setup instructions](evaluation/README.md).

## Try the deployed API

The [Docker service](https://doctriage-invoices.onrender.com/) runs on Render Free. Its first request after inactivity can take about a minute. The [on-device version](https://youssefmoneim.github.io/docagent/) works independently. Opening the server version starts a fresh sample; your edits are not transferred. Use synthetic invoices only.

1. Open [Swagger UI](https://doctriage-invoices.onrender.com/docs), expand `POST /triage` and choose **Try it out**. Select the Arabic example and press **Execute**.
2. Look for `expected: "840.00"` and `can_approve: false`. Paste the returned `run_id` into `POST /review` and try `approve`. The server returns **409**, even if the UI is bypassed.
3. Run the balanced English example through `POST /triage`. Use its new `run_id` to approve it once (**200**). Repeating that decision returns **410**.

The [health endpoint](https://doctriage-invoices.onrender.com/health) checks reachability. To exercise the actual workflow, run `python tests/smoke.py https://doctriage-invoices.onrender.com` after the service wakes up. The public service uses nearest-neighbour recovery, not the optional local Qwen model.

## Run locally

```sh
docker build -t doctriage:local .
docker run --rm --name doctriage-demo --memory=512m -p 127.0.0.1:8765:8000 doctriage:local
```

Open [the review desk](http://127.0.0.1:8765/) or [API docs](http://127.0.0.1:8765/docs). No keys or hosted inference needed. Use fictional examples only. This is a limited invoice demo, not a payment system, OCR service or tax compliance tool.

## How it works

The FastAPI app serves its own UI. `POST /triage` executes a [LangGraph workflow](app/workflow.py) adapted from the original notebook. The browser displays actual node updates and server-side graph duration, not a timed animation.

```mermaid
flowchart LR
    Classify --> Extract --> Validate
    Validate -->|Missing field, once| Recover --> Validate
    Validate --> Route --> Review
```

- **Fast path:** parse a supported invoice heading and one `label: value` per line. Normalize Arabic-Indic digits. Check the date, required fields, invoice number, duplicate labels, positive subtotal, 5% demo VAT and stated total using decimal arithmetic. The displayed calculated total is subtotal plus *stated* VAT. Tax is checked separately.
- **Recovery:** [a lightweight 1-nearest-neighbour classifier](app/recovery.py) compares unfamiliar labels to a small bilingual example set using cosine similarity of character bigrams and trigrams. Minimum similarity 0.65 and minimum margin 0.12 are heuristics, not calibrated probabilities. Suggestions must come from text in the invoice and require explicit confirmation. The model does not determine whether arithmetic passes. This version does **not** run the notebook’s LLM agents.
- **Human review:** `POST /review` consumes a single-use run ID. Hard errors block approval on the server. The demo retains only the approval flag and expiry per pending ID for up to ten minutes (512 entries maximum, one worker, reset on restart). It does not persist decisions or documents. No external business action is taken.
- **Scope:** English or Arabic sample-style text, ISO dates, AED, no thousands separators. Up to 2,000 characters. Not a general-purpose invoice parser. No real-document accuracy claim. [Browser checks and screenshots](qa/report.md).

## Development and verification

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
ruff check app tests && ruff format --check app tests
python -m pytest -q
node --check app/static/demo.js
python tests/smoke.py  # requires the container above
```

For local development without Docker: `uvicorn app.main:app --port 8765 --reload`. Runtime and dev dependencies are pinned separately. The [CI workflow](.github/workflows/doctriage.yml) runs lint, tests, a container build and an HTTP smoke test. [Render blueprint](render.yaml) specifies free Docker hosting with `/health` and a CI gate. The live API uses this deployment configuration. Only `app/` and runtime dependencies enter the image.

### Rebuild the browser demo

```sh
# Node 22 and the Python environment above
npm ci --ignore-scripts
python pages/build.py
node tests/pages.mjs
python -m http.server 8080 --bind 127.0.0.1 --directory _site
```

## Original research prototype

[Notebook](Agentic_Document_System_v2.ipynb) · [Original project notes](docs/notebook.md). The older root HTML files and Netlify prototype are separate experiments, not entry points for the Docker app. The notebook uses external model APIs and may incur costs. Its multi-agent features and sample outputs are not claims about this demo.
