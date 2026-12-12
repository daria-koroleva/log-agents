# rules.py - rules that decide if a line is suspicious, and how lines are grouped
# Samuel Israel. First draft written with Claude (Anthropic), checked and run by me.
# Prompt: "Help me write the rules: a keyword list I can tune, and grouping by HDFS block ID, OpenStack instance or Zookeeper partition."

import re

# a line is suspicious if it contains one of these (case does not matter)
# tune this list with find_rules.py and score.py
WORDS = ["exception java", "exception in receiveblock", "exception writing block", "error", "fatal", "fail", "timeout", "timed out", "refused", "interrupted", "empty packet", "addstoredblock request received", "changing block file offset"]

BLOCK = re.compile(r"blk_-?\d+")
INSTANCE = re.compile(r"\[instance: ([0-9a-f-]{36})\]")


def check(line):
    low = line.lower()
    for word in WORDS:
        if word in low:
            return word
    return None


def find_blocks(line):
    return sorted(set(BLOCK.findall(line)))


def group_ids(line, topic, partition):
    # HDFS: block ID, OpenStack: VM instance ID, Zookeeper: one group per partition
    ids = find_blocks(line)
    if ids:
        return ids
    m = INSTANCE.search(line)
    if m:
        return ["instance-" + m.group(1)]
    return [f"{topic}:p{partition}"]