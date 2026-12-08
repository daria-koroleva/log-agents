
import numpy as np

from collections import Counter
from memory.embeddings import model
from memory.log_normalizer import normalize_log
from memory.hdfs_parser import group_logs_by_block

def calculate_event_weights(block_logs):
    """Calculate IDF weights for normalized log events."""

    # Number of reference block histories
    total_blocks = len(block_logs)

    # Count how many blocks contain each event
    document_frequency = Counter()

    for logs in block_logs.values():

        # Count each event only once per block
        unique_events = {
            normalize_log(log)
            for log in logs
        }

        document_frequency.update(unique_events)

    # Calculate smoothed IDF weights
    event_weights = {
        event: 1 + np.log(
            (total_blocks + 1) / (frequency + 1)
        )
        for event, frequency in document_frequency.items()
    }

    return event_weights


def generate_weighted_block_embedding(logs, event_weights):
    """Generate an IDF-weighted block embedding."""

    if not logs:
        raise ValueError("Block history cannot be empty.")

    # Normalize all log entries
    normalized_logs = [
        normalize_log(log)
        for log in logs
    ]

    # Generate embeddings for all normalized logs
    # Output shape: (number of logs, 384)
    vectors = model.encode(
        normalized_logs,
        batch_size=32,
        normalize_embeddings=True,
        show_progress_bar=False
    )

    # Retrieve the importance weight of every event
    weights = np.array([
        event_weights.get(event, 1.0)
        for event in normalized_logs
    ])

    # Calculate the weighted average vector
    # Output shape: (384,)
    weighted_vector = np.average(
        vectors,
        axis=0,
        weights=weights
    )

    # Calculate the Euclidean norm
    norm = np.linalg.norm(weighted_vector)

    if norm == 0:
        raise ValueError("Weighted vector has zero norm.")

    # Return the normalized embedding
    return weighted_vector / norm


if __name__ == "__main__":

    # Load actual HDFS block histories
    block_logs = group_logs_by_block()

    # Calculate event importance weights
    event_weights = calculate_event_weights(block_logs)

    print("--- Event Weight Statistics ---")

    print("Total blocks:", len(block_logs))
    print("Distinct normalized events:", len(event_weights))

    weights = list(event_weights.values())

    print(f"Minimum weight: {min(weights):.4f}")
    print(f"Maximum weight: {max(weights):.4f}")
    print(f"Average weight: {np.mean(weights):.4f}")

    # Display five events with the lowest weights
    sorted_events = sorted(
        event_weights.items(),
        key=lambda item: item[1]
    )

    print("\n--- Five Lowest-Weight Events ---")

    for event, weight in sorted_events[:5]:

        print(f"\nWeight: {weight:.4f}")
        print(event)

    # Display five events with the highest weights
    print("\n--- Five Highest-Weight Events ---")

    for event, weight in sorted_events[-5:]:

        print(f"\nWeight: {weight:.4f}")
        print(event)

    print("\nEVENT WEIGHT EXPERIMENT COMPLETED")
