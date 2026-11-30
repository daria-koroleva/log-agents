# score.py - scores rules or flagged blocks against the HDFS labels
# Samuel Israel. First draft written with Claude (Anthropic), checked and run by me.
# Prompt: "Help me compare my flagged blocks with anomaly_label.csv: caught, missed and false alarms."

import sys

from rules import check, find_blocks

# python score.py LOG_FILE anomaly_label.csv              -> tests the rules directly on the file
# python score.py LOG_FILE anomaly_label.csv flagged.txt  -> scores what the watchers flagged

log_path = sys.argv[1]
label_path = sys.argv[2]
flag_path = sys.argv[3] if len(sys.argv) > 3 else None

labels = {}
with open(label_path) as f:
    next(f)
    for row in f:
        b, label = row.strip().split(",")
        labels[b] = label

seen = set()
by_rules = set()
with open(log_path, errors="ignore") as f:
    for line in f:
        ids = find_blocks(line)
        seen.update(ids)
        if check(line):
            by_rules.update(ids)

if flag_path:
    with open(flag_path) as f:
        flagged = {x.strip() for x in f if x.strip()}
else:
    flagged = by_rules

seen = {b for b in seen if b in labels}
flagged = flagged & seen
real = {b for b in seen if labels[b] == "Anomaly"}

caught = len(flagged & real)
missed = len(real - flagged)
false_alarms = len(flagged - real)

print(f"blocks in this data:  {len(seen)}")
print(f"real problems:        {len(real)}")
print(f"flagged:              {len(flagged)}")
print(f"caught:               {caught}")
print(f"missed:               {missed}")
print(f"false alarms:         {false_alarms}")
if real:
    print(f"caught share:         {caught / len(real):.1%}")
if flagged:
    print(f"flags that were real: {caught / len(flagged):.1%}")