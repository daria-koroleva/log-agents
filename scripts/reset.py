# reset.py - empty Kafka, Qdrant, and the local report files, then create the collection again
# Run from the repo root: python scripts/reset.py
# Docker Desktop must be running. Kafka container kafka-1 and the Qdrant nodes must be up.

import subprocess
import time
from pathlib import Path

from qdrant_client import QdrantClient, models

ROOT = Path(__file__).resolve().parent.parent
TOPICS = ["hdfs-logs", "openstack-logs", "zookeeper-logs"]
PARTITIONS = "6"
REPLICATION = "1"
NODES = [
    "http://localhost:6333",
    "http://localhost:6343",
    "http://localhost:6353",
]
# The agents store HDFS incidents here. "incidents" is the other collection in memory/.
COLLECTIONS = ["hdfs_incidents", "incidents"]
HDFS_COLLECTION = "hdfs_incidents"
VECTOR_SIZE = 384


def kafka(*args):
    command = [
        "docker", "exec", "kafka-1",
        "/opt/kafka/bin/kafka-topics.sh",
        "--bootstrap-server", "kafka-1:19092",
        *args,
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    text = (result.stdout or result.stderr).strip()
    if text:
        print(text)
    return result.returncode == 0


def reset_kafka():
    print("Kafka: deleting topics")
    for topic in TOPICS:
        kafka("--delete", "--topic", topic)
    time.sleep(2)
    print("Kafka: creating empty topics")
    for topic in TOPICS:
        ok = kafka(
            "--create", "--topic", topic,
            "--partitions", PARTITIONS,
            "--replication-factor", REPLICATION,
        )
        if not ok:
            raise SystemExit(f"Could not create {topic}. Is kafka-1 running?")
    kafka("--list")


def qdrant():
    errors = []
    for url in NODES:
        client = None
        try:
            client = QdrantClient(url=url, timeout=10, check_compatibility=False)
            client.get_collections()
            print(f"Qdrant: using {url}")
            return client
        except Exception as error:
            errors.append(f"{url}: {error}")
            if client is not None:
                client.close()
    raise SystemExit("Qdrant is not reachable:\n" + "\n".join(errors))


def reset_qdrant():
    client = qdrant()
    try:
        existing = {item.name for item in client.get_collections().collections}
        for name in COLLECTIONS:
            if name in existing:
                client.delete_collection(name)
                print(f"Qdrant: deleted {name}")
        client.create_collection(
            collection_name=HDFS_COLLECTION,
            vectors_config=models.VectorParams(
                size=VECTOR_SIZE,
                distance=models.Distance.COSINE,
            ),
            shard_number=1,
            replication_factor=3,
            write_consistency_factor=2,
        )
        print(f"Qdrant: created {HDFS_COLLECTION}")
    finally:
        client.close()


def reset_files():
    paths = [
        ROOT / "agents" / "output" / "reports.jsonl",
        ROOT / "agents" / "output" / "incidents_mock.jsonl",
    ]
    watcher = ROOT / "watcher" / "output"
    if watcher.is_dir():
        paths.extend(path for path in watcher.iterdir() if path.is_file())
    for path in paths:
        if not path.is_file():
            continue
        path.write_text("", encoding="utf-8")
        print(f"Cleared {path.relative_to(ROOT)}")


def main():
    reset_files()
    reset_kafka()
    reset_qdrant()
    print("Reset done. Kafka topics are empty. Qdrant collection is new.")


if __name__ == "__main__":
    main()
