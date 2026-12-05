# incident.py - one report per block_id, plus the save and search hooks for Student 5
# Aryan. Drafted in Cursor to match the watcher style.
# Prompt: "Key every incident by block_id so Ahad can score it. Leave Qdrant to Student 5."

import json
import os
import re

SEVERITIES = ("low", "medium", "high")
HDFS_TIME = re.compile(r"^(\d{2})(\d{2})(\d{2})\s+(\d{2})(\d{2})(\d{2})")
ISO_TIME = re.compile(r"(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2}:\d{2})")

# One record is one block. Ahad scores on block_id, so there is no batch row.
# Student 5 replaces the two functions below with Qdrant. Until then they use this file.
# See INCIDENT_FORMAT.md.
MOCK_PATH = os.path.join(os.path.dirname(__file__), "output", "incidents_mock.jsonl")


def check_incident(record):
    # empty list means the record is valid
    problems = []
    if not isinstance(record, dict):
        return ["record must be an object"]

    block_id = record.get("block_id")
    if not isinstance(block_id, str) or not block_id.strip():
        problems.append("block_id must be a non-empty string")

    source = record.get("Source")
    if not isinstance(source, str) or not source.strip():
        problems.append("Source must be a non-empty string")

    if not isinstance(record.get("Time"), str):
        problems.append("Time must be a string")

    if record.get("Severity") not in SEVERITIES:
        problems.append("Severity must be low, medium or high")

    description = record.get("Description")
    if not isinstance(description, str) or not description.strip():
        problems.append("Description must be a non-empty string")

    similar = record.get("similar_incidents")
    if not isinstance(similar, list):
        problems.append("similar_incidents must be a list")
    else:
        for item in similar:
            if not isinstance(item, dict) or not str(item.get("block_id") or "").strip():
                problems.append("each similar incident needs a block_id")
                break
    return problems


def source_of(block_id):
    if block_id.startswith("blk_"):
        return "hdfs"
    if block_id.startswith("instance-"):
        return "openstack"
    if ":" in block_id:
        return block_id.split(":", 1)[0]
    return "unknown"


def time_of(lines):
    for line in lines or []:
        text = str(line).strip()
        match = HDFS_TIME.match(text)
        if match:
            yy, mm, dd, hh, mi, ss = match.groups()
            return f"20{yy}-{mm}-{dd} {hh}:{mi}:{ss}"
        match = ISO_TIME.search(text)
        if match:
            return match.group(1) + " " + match.group(2)
    return ""


def make_incident(block, description, similar=None):
    block_id = block.get("block_id", "")
    severity = str(block.get("severity") or block.get("Severity") or "").strip().lower()
    if severity not in SEVERITIES:
        severity = "medium"
    return {
        "block_id": block_id,
        "Source": source_of(block_id),
        "Time": time_of(block.get("lines")),
        "Severity": severity,
        "Description": (description or "").strip(),
        "similar_incidents": list(similar or []),
    }


def save_incident(record):
    # Mock of the Qdrant upsert. Student 5 replaces this body.
    # Return True only after the record is stored. Return False when check_incident fails.
    problems = check_incident(record)
    if problems:
        print("[incident] not saved: " + "; ".join(problems))
        return False
    os.makedirs(os.path.dirname(MOCK_PATH), exist_ok=True)
    with open(MOCK_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")
    print(f"[incident] mocked save {record.get('block_id')}")
    return True


def search_incidents(block_ids, limit=3):
    # Mock of the Qdrant search. Student 5 replaces this body.
    # Return at most `limit` records for each block_id, newest first.
    # Every record must pass check_incident. No hits: return [].
    wanted = [str(block_id) for block_id in block_ids or [] if str(block_id).strip()]
    if not wanted or not os.path.exists(MOCK_PATH):
        return []
    try:
        with open(MOCK_PATH, encoding="utf-8") as f:
            lines = f.readlines()
    except OSError as e:
        print(f"[incident] mock search failed, continuing: {e}")
        return []
    found = {block_id: [] for block_id in wanted}
    for line in reversed(lines):
        if all(len(items) >= limit for items in found.values()):
            break
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        block_id = str(record.get("block_id") or "") if isinstance(record, dict) else ""
        if block_id not in found or len(found[block_id]) >= limit:
            continue
        if check_incident(record):
            continue
        found[block_id].append(record)
    results = []
    for block_id in wanted:
        results.extend(found[block_id])
    return results
