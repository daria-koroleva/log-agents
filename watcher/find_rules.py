# find_rules.py - shows which log patterns appear mostly in problem blocks
# Samuel Israel. First draft written with Claude (Anthropic), checked and run by me.
# Prompt: "Help me find which HDFS log patterns appear mostly in problem blocks, so I can choose better rules."
import re
import sys
from collections import defaultdict

from rules import find_blocks

# python find_rules.py LOG_FILE anomaly_label.csv
# shows which kinds of log lines appear mostly in problem blocks,
# so you can pick better words for WORDS in rules.py

log_path = sys.argv[1]
label_path = sys.argv[2]


def pattern(line):
    parts = line.split(None, 5)
    msg = parts[4] + " " + parts[5] if len(parts) > 5 else line
    msg = re.sub(r"blk_-?\d+", "BLK", msg)
    msg = re.sub(r"/?\d+\.\d+\.\d+\.\d+(:\d+)?", "IP", msg)
    msg = re.sub(r"/\S+", "PATH", msg)
    msg = re.sub(r"\d+", "N", msg)
    return msg.strip()


labels = {}
with open(label_path) as f:
    next(f)
    for row in f:
        b, label = row.strip().split(",")
        labels[b] = label

seen = defaultdict(set)
blocks = set()
with open(log_path, errors="ignore") as f:
    for line in f:
        ids = [b for b in find_blocks(line) if b in labels]
        if ids:
            seen[pattern(line)].update(ids)
            blocks.update(ids)

bad = {b for b in blocks if labels[b] == "Anomaly"}
print(f"{len(blocks)} blocks, {len(bad)} of them real problems\n")

rows = []
for p, bs in seen.items():
    a = len(bs & bad)
    n = len(bs) - a
    rows.append((a / len(bs), a, n, p))
rows.sort(reverse=True)

print(f"{'real%':>6} {'problem':>8} {'normal':>8}  pattern")
for share, a, n, p in rows:
    print(f"{share:6.0%} {a:8} {n:8}  {p[:100]}")

print("\nA good rule word comes from a pattern near the top with a high 'problem' count.")
print("Patterns with 0% never appear in problem blocks: never use their words.")