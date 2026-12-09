# worker.py - the watcher: reads Kafka, flags lines, groups them, sends batches
# Samuel Israel. First draft written with Claude (Anthropic), checked and run by me.
# Prompt: "Help me implement my watcher design: read from our 3 Kafka topics as one consumer group, flag lines with rules, group by block, send batches of 15 to the Analyst over A2A, max 10 calls/min, and save progress safely."
import argparse
import json
import os
import time
from collections import deque

from rules import check, group_ids

SERVERS = "localhost:29092,localhost:39092,localhost:49092"
TOPICS = "hdfs-logs,openstack-logs,zookeeper-logs"
OUT = "output"

MAX_LINES = 20         # lines kept per block
MAX_WAIT = 30          # seconds before a smaller batch is sent anyway
MAX_TRIES = 3          # tries per block before giving up
SAVE_EVERY = 1000      # lines between progress saves
LOG_EVERY = 10000      # lines between speed logs


def load_dotenv():
    # repo-root .env, without overriding variables already set in the shell
    path = os.path.join(os.path.dirname(__file__), "..", ".env")
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value


def number(name, default):
    raw = os.environ.get(name, "").strip()
    try:
        value = int(raw)
    except ValueError:
        return default
    if value < 1:
        return default
    return value


load_dotenv()
BATCH_SIZE = number("BATCH_SIZE", 15)          # blocks per batch
CALLS_PER_MIN = number("CALLS_PER_MIN", 10)    # limit on calls to the Analyst (LLM)


class Watcher:
    def __init__(self, name, analyst=None):
        self.name = name
        self.analyst = analyst
        self.pending = {}
        self.flagged = set()
        self.calls = deque()
        self.count = 0
        self.alerts = 0
        self.batch_no = 0
        self.sent = 0
        self.save_due = False
        self.start = None
        self.last_msg = None
        self.last_send = time.time()
        self.down_until = 0
        self.consumer = None

        os.makedirs(OUT, exist_ok=True)
        self.flag_file = open(f"{OUT}/flagged_{name}.txt", "a")
        self.answer_file = open(f"{OUT}/answers_{name}.jsonl", "a")
        self.unsent_file = open(f"{OUT}/unsent_{name}.jsonl", "a")
        self.speed_file = open(f"{OUT}/speed_{name}.csv", "a")

    def run(self, consumer):
        self.consumer = consumer
        try:
            while True:
                msg = consumer.poll(1.0)
                if msg is not None:
                    if msg.error():
                        print(f"[{self.name}] error: {msg.error()}")
                    else:
                        self.handle(msg)
                self.maybe_send()
                if self.save_due and not self.pending:
                    self.save()
        except KeyboardInterrupt:
            pass
        finally:
            self.stop()

    def handle(self, msg):
        if self.start is None:
            self.start = time.time()
        self.count += 1
        self.last_msg = time.time()
        value = msg.value()
        if value is None:
            return
        line = value.decode("utf-8", errors="replace").strip()

        reason = check(line)
        if reason:
            self.alerts += 1
            for b in group_ids(line, msg.topic(), msg.partition()):
                self.add(b, reason, line)

        if self.count % SAVE_EVERY == 0:
            self.save_due = True
        if self.count % LOG_EVERY == 0:
            self.log_speed()

    def add(self, b, reason, line):
        if b not in self.flagged:
            self.flagged.add(b)
            self.flag_file.write(b + "\n")
        item = self.pending.setdefault(b, {"reasons": [], "lines": [], "tries": 0})
        if reason not in item["reasons"]:
            item["reasons"].append(reason)
        if len(item["lines"]) < MAX_LINES:
            item["lines"].append(line)

    def maybe_send(self):
        if not self.pending or time.time() < self.down_until:
            return
        full = len(self.pending) >= BATCH_SIZE
        late = time.time() - self.last_send >= MAX_WAIT
        if (full or late) and self.can_call():
            self.send(list(self.pending)[:BATCH_SIZE])

    def can_call(self):
        if self.analyst is None:
            return True
        now = time.time()
        while self.calls and now - self.calls[0] > 60:
            self.calls.popleft()
        return len(self.calls) < CALLS_PER_MIN

    def send(self, ids):
        self.batch_no += 1
        blocks = []
        for b in ids:
            item = self.pending[b]
            blocks.append({"block_id": b, "reasons": item["reasons"], "lines": item["lines"]})
        batch = {"batch_id": f"{self.name}-{self.batch_no:06d}", "watcher": self.name, "blocks": blocks}
        self.last_send = time.time()

        if self.analyst is None:
            self.answer_file.write(json.dumps(batch) + "\n")
            for b in ids:
                del self.pending[b]
            self.sent += 1
            return

        self.calls.append(time.time())
        try:
            results = self.analyst.send(batch)
        except Exception as e:
            # no reply at all: the batch was not processed, so keep it and try again
            print(f"[{self.name}] analyst call failed, retrying in {MAX_WAIT}s: {e}")
            self.down_until = time.time() + MAX_WAIT
            return
        # a reply means these blocks were processed, including a low-severity or fallback cause
        self.sent += 1

        got = set()
        for r in results:
            if r["block_id"] in self.pending:
                got.add(r["block_id"])
                r["batch_id"] = batch["batch_id"]
                self.answer_file.write(json.dumps(r) + "\n")

        for b in ids:
            if b in got:
                del self.pending[b]
            else:
                self.pending[b]["tries"] += 1
                if self.pending[b]["tries"] >= MAX_TRIES:
                    self.unsent_file.write(json.dumps({"block_id": b, **self.pending[b]}) + "\n")
                    del self.pending[b]

    def flush(self):
        while self.pending and self.can_call():
            before = len(self.pending)
            self.send(list(self.pending)[:BATCH_SIZE])
            if len(self.pending) == before:
                break

    def save(self):
        if self.consumer is None:
            return
        try:
            self.consumer.commit(asynchronous=False)
        except Exception:
            pass
        self.save_due = False

    def log_speed(self):
        if self.start is None:
            return
        secs = max((self.last_msg or time.time()) - self.start, 0.001)
        rate = self.count / secs
        print(f"[{self.name}] {self.count} lines, {self.alerts} flagged lines, "
              f"{len(self.flagged)} flagged blocks, {rate:.0f} lines/sec")
        self.speed_file.write(f"{self.name},{self.count},{secs:.1f},{rate:.0f}\n")
        self.speed_file.flush()

    def on_assign(self, consumer, parts):
        print(f"[{self.name}] got partitions {[p.partition for p in parts]}")

    def on_revoke(self, consumer, parts):
        self.flush()
        if not self.pending:
            self.save()

    def stop(self):
        self.flush()
        for b, item in self.pending.items():
            self.unsent_file.write(json.dumps({"block_id": b, **item}) + "\n")
        self.save()
        self.log_speed()
        print(f"[{self.name}] done: {self.count} lines, {len(self.flagged)} flagged blocks, {self.sent} batches sent")
        for f in (self.flag_file, self.answer_file, self.unsent_file, self.speed_file):
            f.close()
        if self.consumer is not None:
            self.consumer.close()
        if self.analyst is not None:
            self.analyst.close()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("name")
    p.add_argument("--server", default=SERVERS)
    p.add_argument("--topics", default=TOPICS)
    p.add_argument("--analyst", default=None)
    args = p.parse_args()

    from confluent_kafka import Consumer

    analyst = None
    if args.analyst:
        from sender import Analyst
        analyst = Analyst(args.analyst)

    w = Watcher(args.name, analyst)
    c = Consumer({
        "bootstrap.servers": args.server,
        "group.id": "watchers",
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False,
    })
    c.subscribe(args.topics.split(","), on_assign=w.on_assign, on_revoke=w.on_revoke)
    w.run(c)


if __name__ == "__main__":
    main()