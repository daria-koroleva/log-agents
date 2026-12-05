# incident.py - one report per block_id, plus the save and search hooks for Student 5
# Aryan. Drafted in Cursor to match the watcher style.
# Prompt: "Key every incident by block_id so Ahad can score it. Leave Qdrant to Student 5."

import os
import sys
import re

SEVERITIES = ("low", "medium", "high")
HDFS_TIME = re.compile(r"^(\d{2})(\d{2})(\d{2})\s+(\d{2})(\d{2})(\d{2})")
ISO_TIME = re.compile(r"(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2}:\d{2})")

# One record is one block. Ahad scores on block_id, so there is no batch row.
# memory/ is the repo root. uvicorn is started in agents/, so add the root first.
# See INCIDENT_FORMAT.md.
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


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


def hdfs_memory():
    from memory import hdfs_shared_memory
    return hdfs_shared_memory


def save_incident(record, logs=None):
    # HDFS goes to save_hdfs_incident. Return False when the record is invalid or the write fails.
    problems = check_incident(record)
    if problems:
        print("[incident] not saved: " + "; ".join(problems))
        return False
    if record.get("Source") != "hdfs":
        print(f"[incident] {record.get('block_id')} is not hdfs, Qdrant store skipped")
        return True
    lines = [str(line) for line in (logs if logs is not None else []) if str(line).strip()]
    if not lines:
        print(f"[incident] {record.get('block_id')} has no log lines, Qdrant store skipped")
        return False
    try:
        hdfs_memory().save_hdfs_incident(
            block_id=record["block_id"],
            logs=lines,
            analysis=record["Description"],
            severity=record["Severity"],
        )
    except Exception as e:
        print(f"[incident] Qdrant save failed: {e}")
        return False
    print(f"[incident] saved {record.get('block_id')}")
    return True


def search_incidents(logs, limit=3):
    # One block's lines. find_similar_hdfs_incidents returns other incidents, not a block-id lookup.
    # Every returned record passes check_incident. No hits: return [].
    lines = [str(line) for line in logs or [] if str(line).strip()]
    if not lines:
        return []
    try:
        matches = hdfs_memory().find_similar_hdfs_incidents(lines, limit=limit)
    except Exception as e:
        print(f"[incident] Qdrant search failed, continuing: {e}")
        return []
    records = []
    for match in matches or []:
        if not isinstance(match, dict):
            continue
        severity = str(match.get("severity") or "").strip().lower()
        if severity not in SEVERITIES:
            severity = "medium"
        record = {
            "block_id": str(match.get("block_id") or ""),
            "Source": "hdfs",
            "Time": "",
            "Severity": severity,
            "Description": str(match.get("analysis") or "").strip(),
            "similar_incidents": [],
        }
        if check_incident(record):
            continue
        records.append(record)
    return records