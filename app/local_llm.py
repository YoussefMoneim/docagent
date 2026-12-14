"""Optional on-device recovery. Only a short unfamiliar label goes to llama.cpp."""

import json
from http.client import HTTPConnection, HTTPException

from .core import REQUIRED


class Unavailable(Exception):
    pass


def predict_label(label: str) -> str | None:
    if not label.strip() or len(label) > 80:
        return None
    payload = {
        "model": "qwen3-0.6b",
        "temperature": 0,
        "max_tokens": 32,
        "seed": 42,
        "messages": [
            {
                "role": "system",
                "content": "Classify one English or Arabic invoice field label. number = invoice reference, supplier = seller, date = issue date, subtotal = net before tax, vat = tax amount, total = final amount due. For any other field use unknown. Output JSON.",
            },
            {
                "role": "user",
                "content": json.dumps({"label": label}, ensure_ascii=False),
            },
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "field",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": {
                        "field": {"type": "string", "enum": [*REQUIRED, "unknown"]}
                    },
                    "required": ["field"],
                    "additionalProperties": False,
                },
            },
        },
    }
    conn = HTTPConnection("127.0.0.1", 18764, timeout=8)
    try:
        conn.request(
            "POST",
            "/v1/chat/completions",
            json.dumps(payload).encode(),
            {"Content-Type": "application/json"},
        )
        response = conn.getresponse()
        if response.status != 200:
            raise Unavailable
        message = json.loads(response.read(65536))["choices"][0]["message"]
        key = json.loads(message["content"])["field"]
        if key == "unknown":
            return None
        if key not in REQUIRED:
            raise Unavailable
        return key
    except (OSError, HTTPException, KeyError, IndexError, TypeError, ValueError) as exc:
        raise Unavailable from exc
    finally:
        conn.close()
