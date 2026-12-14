# When should a model suggest an invoice field?

**Question:** If exact matching fails, can a small local language model map more unfamiliar labels to the correct fields without increasing false suggestions? On this diagnostic it recovered more, but made more wrong suggestions too.

Both methods got the [same 30 labels](labels.csv), one at a time, without values or neighbouring lines. There are 15 per language, including three distractors per language. We count an `unknown` response as correct for a distractor; otherwise it is a miss. A wrong named field is a wrong suggestion. [All predictions and elapsed times](results.csv).

| Method | English correct | Arabic correct | Total correct | Wrong suggestions | Misses | Median per label |
|---|---:|---:|---:|---:|---:|---:|
| Character n-gram 1-NN | 7/15 | 9/15 | 16/30 | 1 | 13 | 0.022 ms |
| Qwen3-0.6B Q4_K_M | 13/15 | 11/15 | 24/30 | 4 | 2 | 178.045 ms |

Qwen recognized “Sold by” as supplier where 1-NN abstained. But it assigned “اسم العميل” (customer name) to supplier. It also treated “رقم الطلب” (order number) as invoice number. The nearest-neighbour classifier sometimes makes plausible mistakes too: it confused “مبلغ الضريبة” (tax amount) with subtotal. For both methods we require a person to check any proposed mapping. Neither can invent values or overrule a failed arithmetic check.

**Limits:** author-written examples for a narrow label task, including ambiguous references; not an independent test set or an estimate of accuracy on invoices. One sequential pass on an Apple Silicon laptop, already-loaded model; elapsed times include the loopback HTTP call for Qwen but not startup. The public demo uses the small classifier; no weight download for visitors. The optional server integration limits LLM inference to one candidate per invoice; additional unknown lines still block approval.

## Reproduce locally

1. Install [llama.cpp b13267](https://github.com/ggml-org/llama.cpp/releases/tag/b13267). Download [the quantized model](https://huggingface.co/unsloth/Qwen3-0.6B-GGUF/blob/50968a4468ef4233ed78cd7c3de230dd1d61a56b/Qwen3-0.6B-Q4_K_M.gguf) outside the repo; SHA-256 `ac2d97712095a558e31573f62f466a3f9d93990898b0ec79d7c974c1780d524a`.
2. Run the model only on loopback:

```sh
llama-server -m /path/to/Qwen3-0.6B-Q4_K_M.gguf --alias qwen3-0.6b --host 127.0.0.1 --port 18764 -t 2 --ctx-size 1024 --parallel 1 --reasoning off --no-webui --no-warmup
```

3. From the repo root, in the development environment:

```sh
python -m pytest -m local_llm -q
python -m evaluation.compare  # overwrites results.csv
DOCTRIAGE_RECOVERY=local-llm uvicorn app.main:app --host 127.0.0.1 --port 8766
```

Use `Invoice ID: A-22` in place of the invoice number line. The server sends just the unfamiliar field label to the local model. If the provider fails, the workflow blocks approval. The default test suite and Docker demo require no model server. The opt-in test checks a specific model prediction; different builds and hardware can change outputs.
