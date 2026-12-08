
import json
import hashlib

from pathlib import Path
from memory.hdfs_parser import group_logs_by_block
from memory.weighted_block_embeddings import calculate_event_weights


# Configuration file location
CONFIG_FILE = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "idf_weights.json"
)


def prepare_embedding_config():
    """Generate and save a fixed embedding configuration."""

    # Prevent accidental replacement of an existing configuration
    if CONFIG_FILE.exists():
        print("Configuration already exists.")
        print("Existing configuration preserved.")
        return

    # Load reference HDFS block histories
    block_logs = group_logs_by_block()

    # Calculate fixed IDF weights
    event_weights = calculate_event_weights(block_logs)

    # Prepare configuration and metadata
    config = {
        "version": "1.0",
        "model": "all-MiniLM-L6-v2",
        "vector_size": 384,
        "normalization_version": "1.0",
        "pooling_method": "idf_weighted_mean",
        "reference_blocks": len(block_logs),
        "distinct_events": len(event_weights),
        "event_weights": {
            event: float(weight)
            for event, weight in event_weights.items()
        }
    }

    # Generate a fingerprint for this configuration
    serialized = json.dumps(
        config,
        sort_keys=True
    )

    config["config_id"] = hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()

    # Save the configuration as a JSON file
    with open(CONFIG_FILE, "w", encoding="utf-8") as file:

        json.dump(
            config,
            file,
            indent=4,
            sort_keys=True
        )

    print("--- Embedding Configuration ---")
    print("Version:", config["version"])
    print("Model:", config["model"])
    print("Vector size:", config["vector_size"])
    print("Reference blocks:", config["reference_blocks"])
    print("Distinct events:", config["distinct_events"])
    print("Configuration ID:", config["config_id"])
    print("Saved to:", CONFIG_FILE)

    print("\nEMBEDDING CONFIGURATION SAVED")


if __name__ == "__main__":

    prepare_embedding_config()
