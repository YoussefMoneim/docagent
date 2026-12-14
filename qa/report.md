# Local browser checks — invoice workflow

Tested against the Docker service on `127.0.0.1:8765`, not Render. Desktop: 1260 × 920. Mobile emulation: 390 × 780. No captured JS exceptions or console errors in the checked paths.

- [x] Arabic example: the review shows AED 860 stated vs AED 840 calculated. Approval disabled; correction to ٨٤٠ enables approval. Exercised the final approval.
- [x] English example: passes validation, can be rejected by the reviewer.
- [x] Unfamiliar label: recovery runs once and the second validation is visible in the execution trace.
- [x] Missing number: cannot approve; rejection works.
- [x] Narrow layout: no document-level horizontal overflow. Scrolled to the result and rejected the mismatched invoice.

[Desktop capture](review.png) · [Phone capture](mobile.png). Visual check: no clipping; retained the original dark and lavender visual system. Design checklist: 0/10 unwanted patterns. These checks do not exercise a language model or measure extraction accuracy on real invoices.
