
from collections import Counter

from memory.log_normalizer import normalize_log
from memory.hdfs_parser import group_logs_by_block


def generate_event_signature(logs):
    """Generate the event-frequency signature of a block."""

    # Normalize each log entry
    normalized_logs = [
        normalize_log(log)
        for log in logs
    ]

    # Count occurrences of each event template
    signature = Counter(normalized_logs)

    # Return a dictionary suitable for JSON storage
    return dict(signature)


def compare_event_signatures(signature1, signature2):
    """Calculate weighted Jaccard similarity."""

    # Find all event types appearing in either block
    all_events = set(signature1) | set(signature2)

    # Calculate the total intersection of event frequencies
    intersection = sum(
        min(
            signature1.get(event, 0),
            signature2.get(event, 0)
        )
        for event in all_events
    )

    # Calculate the total union of event frequencies
    union = sum(
        max(
            signature1.get(event, 0),
            signature2.get(event, 0)
        )
        for event in all_events
    )

    # Return weighted Jaccard similarity
    return intersection / union if union else 0.0


if __name__ == "__main__":

    # Load actual HDFS block histories
    block_logs = group_logs_by_block()

    # Use our three previously examined anomalous blocks
    block_ids = [
        "blk_-3544583377289625738",
        "blk_-8531310335568756456",
        "blk_3947106522258141922"
    ]

    signatures = []

    print("--- Event Signatures ---")

    for block_id in block_ids:

        signature = generate_event_signature(
            block_logs[block_id]
        )

        signatures.append(signature)

        print("\nBlock ID:", block_id)
        print("Total events:", sum(signature.values()))
        print("Distinct events:", len(signature))

        # Display event templates and their frequencies
        for event, count in signature.items():
            print(f"{count:>4} | {event}")

    # Compare event-frequency signatures
    print("\n--- Weighted Jaccard Similarity ---")

    for i in range(len(signatures)):

        for j in range(i + 1, len(signatures)):

            score = compare_event_signatures(
                signatures[i],
                signatures[j]
            )

            print(
                f"Block {i+1} vs Block {j+1}: "
                f"{score:.4f}"
            )

    print("\nEVENT SIGNATURE EXPERIMENT COMPLETED")
