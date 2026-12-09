
import json
import hashlib

from pathlib import Path
from uuid import uuid4
from datetime import datetime, timezone

from qdrant_client import models
from memory.shared_memory import execute_with_failover

from memory.weighted_block_embeddings import (
    generate_weighted_block_embedding
)

from memory.event_signatures import(
    generate_event_signature,
    compare_event_signatures
)


# Database configuration
COLLECTION_NAME = "hdfs_incidents"
VECTOR_SIZE = 384

# Preliminary similarity thresholds
COSINE_THRESHOLD = 0.95
JACCARD_THRESHOLD = 0.80

# Location of the frozen embedding configuration
CONFIG_FILE = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "idf_weights.json"
)


def load_embedding_config():
    """Load and verify the frozen embedding configuration."""

    # Read the configuration file
    with open(CONFIG_FILE, "r", encoding="utf-8") as file:
        config = json.load(file)

    # Extract the stored configuration fingerprint
    stored_id = config.pop("config_id")

    # Recalculate the fingerprint
    serialized = json.dumps(
        config,
        sort_keys=True
    )

    calculated_id = hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()

    # Verify configuration integrity
    if stored_id != calculated_id:
        raise ValueError(
            "Embedding configuration fingerprint mismatch."
        )

    # Restore the configuration identifier
    config["config_id"] = stored_id

    # Verify vector dimension
    if config["vector_size"] != VECTOR_SIZE:
        raise ValueError("Invalid vector dimension.")

    return config


# Load the configuration once
EMBEDDING_CONFIG = load_embedding_config()

EVENT_WEIGHTS = EMBEDDING_CONFIG["event_weights"]
CONFIG_ID = EMBEDDING_CONFIG["config_id"]


def create_hdfs_collection():
    """Create the replicated HDFS incident collection."""

    def operation(client):

        # Avoid creating an existing collection
        if client.collection_exists(COLLECTION_NAME):
            return "HDFS collection already exists."

        client.create_collection(
            collection_name=COLLECTION_NAME,

            vectors_config=models.VectorParams(
                size=VECTOR_SIZE,
                distance=models.Distance.COSINE
            ),

            shard_number=1,
            replication_factor=3,
            write_consistency_factor=2
        )

        return "HDFS collection created successfully!"

    print(execute_with_failover(operation))


def save_hdfs_incident(
        block_id,
        logs,
        analysis,
        severity,
        incident_id=None):

    """Store an analyzed HDFS incident in shared memory."""

    # Reject empty block histories
    if not logs:
        raise ValueError("Block history cannot be empty.")

    # Generate a unique ID once before any retries
    if incident_id is None:
        incident_id = str(uuid4())

    # Generate the weighted block embedding
    # Output shape: (384,)
    vector = generate_weighted_block_embedding(
        logs,
        EVENT_WEIGHTS
    ).tolist()

    # Generate the event-frequency signature
    signature = generate_event_signature(logs)

    # Construct incident metadata
    payload = {
        "block_id": block_id,
        "logs": list(logs),
        "analysis": analysis,
        "severity": severity,
        "event_signature": signature,
        "event_count": len(logs),
        "config_id": CONFIG_ID,
        "timestamp": datetime.now(
            timezone.utc
        ).isoformat()
    }

    # Construct a Qdrant point
    point = models.PointStruct(
        id=incident_id,
        vector=vector,
        payload=payload
    )

    def operation(client):

        # Insert the same point during failover retries
        return client.upsert(
            collection_name=COLLECTION_NAME,
            points=[point],
            wait=True
        )

    # Execute with automatic client-side failover
    result = execute_with_failover(operation)

    # Verify successful completion
    if result.status != models.UpdateStatus.COMPLETED:
        raise RuntimeError(
            f"HDFS incident write not confirmed: {result.status}"
        )

    print("HDFS incident saved successfully!")

    return incident_id


def count_hdfs_incidents():
    """Count stored HDFS incidents."""

    def operation(client):

        return client.count(
            collection_name=COLLECTION_NAME,
            exact=True
        )

    return execute_with_failover(operation).count

def find_similar_hdfs_incidents(
        logs,
        cosine_threshold=COSINE_THRESHOLD,
        jaccard_threshold=JACCARD_THRESHOLD,
        limit=5,
        candidate_limit=50,
        consistency=1):

    """Retrieve similar HDFS incidents using hybrid similarity."""

    # Validate input
    if not logs:
        raise ValueError("Block history cannot be empty.")

    if limit < 1 or candidate_limit < limit:
        raise ValueError("Invalid retrieval limits.")

    # Generate the weighted embedding
    query_vector = generate_weighted_block_embedding(
        logs,
        EVENT_WEIGHTS
    ).tolist()

    # Generate the event-frequency signature
    query_signature = generate_event_signature(logs)

    # Search only compatible embedding configurations
    query_filter = models.Filter(
        must=[
            models.FieldCondition(
                key="config_id",
                match=models.MatchValue(value=CONFIG_ID)
            )
        ]
    )

    def operation(client):

        return client.query_points(
            collection_name=COLLECTION_NAME,
            query=query_vector,
            query_filter=query_filter,
            score_threshold=cosine_threshold,
            limit=candidate_limit,
            with_payload=True,
            consistency=consistency
        )

    # Search Qdrant with automatic failover
    response = execute_with_failover(operation)

    matches = []

    # Apply Jaccard similarity filtering
    for point in response.points:

        payload = point.payload or {}

        stored_signature = payload.get("event_signature")

        if not stored_signature:
            continue

        jaccard_score = compare_event_signatures(
            query_signature,
            stored_signature
        )

        if jaccard_score >= jaccard_threshold:

            matches.append({
                "incident_id": str(point.id),
                "block_id": payload["block_id"],
                "analysis": payload["analysis"],
                "severity": payload["severity"],
                "cosine_similarity": float(point.score),
                "jaccard_similarity": jaccard_score,
                "config_id": payload["config_id"]
            })

    # Sort candidates by similarity
    matches.sort(
        key=lambda item: (
            item["cosine_similarity"],
            item["jaccard_similarity"]
        ),
        reverse=True
    )

    return matches[:limit]


if __name__ == "__main__":

    create_hdfs_collection()

    print("Embedding configuration:", CONFIG_ID)

    print(
        "Total stored HDFS incidents:",
        count_hdfs_incidents()
    )
