# reply.py - turn model text into the JSON shape the watcher expects
# Aryan. Drafted in Cursor to match the watcher style.
# Prompt: "Check the Analyst reply so every block_id is answered."

import json

SEVERITIES = ("low", "medium", "high")
MISSING = "Not assessed."


def read_json(text):
    # same idea as the watcher: take the outermost {...}, fences included
    if not text:
        return None
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end < start:
        return None
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None


def fix_reply(batch, data):
    by_id = {}
    if isinstance(data, dict):
        for item in data.get("results") or []:
            if isinstance(item, dict) and item.get("block_id"):
                by_id[item["block_id"]] = item

    results = []
    for block in batch.get("blocks") or []:
        block_id = block.get("block_id")
        if not block_id:
            continue
        raw = by_id.get(block_id, {})
        severity = str(raw.get("severity", "")).strip().lower()
        if severity not in SEVERITIES:
            severity = "medium"
        cause = str(raw.get("cause") or "").strip()
        if not cause:
            cause = MISSING
        results.append({"block_id": block_id, "severity": severity, "cause": cause})

    return {"batch_id": batch.get("batch_id", ""), "results": results}
