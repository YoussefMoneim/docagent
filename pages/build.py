"""Compile a static demo from an explicit allowlist. Run from the repository root."""

from pathlib import Path
from shutil import copyfile

out = Path("_site")
assets = Path("app/static")
(out / "runtime").mkdir(parents=True, exist_ok=True)
for name in [
    "pyodide.mjs",
    "pyodide.asm.js",
    "pyodide.asm.wasm",
    "python_stdlib.zip",
    "pyodide-lock.json",
]:
    copyfile(Path("node_modules/pyodide") / name, out / "runtime" / name)
for name in [
    "app/core.py",
    "app/recovery.py",
    "app/static/demo.js",
    "app/static/style.css",
    "pages/start.mjs",
    "pages/client.mjs",
]:
    copyfile(name, out / Path(name).name)
html = (assets / "index.html").read_text()
for old, new in [
    ("/static/style.css", "./style.css"),
    ('defer src="/static/demo.js"', 'type="module" src="./start.mjs"'),
    ('href="/docs"', 'href="https://github.com/YoussefMoneim/docagent"'),
    ("API docs ↗", "Code &amp; tests ↗"),
    ("LangGraph execution", "Python execution"),
    (
        "FastAPI · LangGraph · Python validation",
        "Python in your browser · Invoice stays on this device",
    ),
    ("Waiting for a run", "Loading Python…"),
    ("WORKFLOW DEMO", "ON-DEVICE DEMO"),
]:
    assert old in html, old
    html = html.replace(old, new)
(out / "index.html").write_text(html)
