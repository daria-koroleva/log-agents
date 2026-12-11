import os
from qdrant_client import QdrantClient, models
from qdrant_client.http.exceptions import (
    ResponseHandlingException,
    UnexpectedResponse
)
from memory.embeddings import generate_embedding
from uuid import uuid4
from datetime import datetime, timezone
import httpx

# Database configuration
COLLECTION_NAME = "incidents"
VECTOR_SIZE = 384
SIMILARITY_THRESHOLD = 0.80

# Available Qdrant endpoints
NODES =os.environ.get(
   "QDRANT_NODES",
   "http://localhost:6333,http://localhost:6343,http://localhost:6353",
   ).split(",")



def execute_with_failover(operation):
    """Execute an operation using an available node."""

    errors = []

    # Try each node until the operation succeeds
    for node in NODES:

        client = None

        try:
            client = QdrantClient(
                url=node,
                timeout=10,
                check_compatibility=False
            )

            # Execute the requested database operation
            result = operation(client)

            print(f"Operation successful on {node}")

            return result

        except (ResponseHandlingException,
                httpx.TransportError) as error:

            print(f"Connection problem: {node}")
            errors.append(f"{node}: {error}")

        except UnexpectedResponse as error:

            # Retry temporary server-side failures
            if error.status_code in (408, 429, 500, 502, 503, 504):
                print(f"Temporary server problem: {node}")
                errors.append(f"{node}: {error}")
            else:
                # Do not hide invalid requests or other errors
                raise

        finally:
            if client is not None:
                client.close()

    # All available endpoints were attempted
    raise RuntimeError(
        "Operation failed on all Qdrant nodes:\n"
        + "\n".join(errors)
    )


def create_collection():
    """Initialize the replicated incidents collection."""

    def operation(client):

        if client.collection_exists(COLLECTION_NAME):
            return "Collection already exists."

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

        return "Collection created successfully!"

    print(execute_with_failover(operation))


def save_incident(incident, analysis, severity,
                  incident_id=None):
    """Store an incident using automatic failover."""

    # Generate the ID only once, before any retries
    if incident_id is None:
        incident_id = str(uuid4())

    # Generate the embedding only once
    vector = generate_embedding(incident).tolist()

    # Create the payload only once
    payload = {
        "incident": incident,
        "analysis": analysis,
        "severity": severity,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

    # Construct the point before attempting the write
    point = models.PointStruct(
        id=incident_id,
        vector=vector,
        payload=payload
    )

    def operation(client):

        return client.upsert(
            collection_name=COLLECTION_NAME,
            points=[point],
            wait=True
        )

    # Retry the same point on another node if necessary
    result = execute_with_failover(operation)

    # Verify that Qdrant reports a completed write
    if result.status != models.UpdateStatus.COMPLETED:
        raise RuntimeError(
            f"Write not confirmed: {incident_id}, {result.status}"
        )

    print("Incident saved successfully!")

    return incident_id


def find_similar_incidents(
        incident,
        threshold=SIMILARITY_THRESHOLD,
        limit=5,
        consistency=1):

    """Search for similar incidents using automatic failover."""

    query_vector = generate_embedding(incident).tolist()

    def operation(client):
        return client.query_points(
            collection_name=COLLECTION_NAME,
            query=query_vector,
            score_threshold=threshold,
            limit=limit,
            with_payload=True,
            consistency=consistency
        )

    response = execute_with_failover(operation)

    return response.points

def count_incidents():
    """Count stored incidents using automatic failover."""

    def operation(client):

        return client.count(
            collection_name=COLLECTION_NAME,
            exact=True
        )

    return execute_with_failover(operation).count


if __name__ == "__main__":

    # Initialize the shared memory
    create_collection()

    # Display the number of stored incidents
    print("Total stored incidents:", count_incidents())
