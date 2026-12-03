
import csv
import re
from collections import Counter
from pathlib import Path


# Locate the data directory in the repository root
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
LABEL_FILE = DATA_DIR / "anomaly_label.csv"
LOG_FILE = DATA_DIR / "hdfs_sample.log"


def load_ground_truth():
    """Load the HDFS answer key into a dictionary."""

    ground_truth = {}

    with open(LABEL_FILE, "r", encoding="utf-8-sig") as file:

        reader = csv.DictReader(file)

        for row in reader:
            block_id = row["BlockId"]
            label = row["Label"]

            ground_truth[block_id] = label

    return ground_truth


def extract_block_ids():
    """Extract distinct HDFS block IDs from the log file."""

    block_ids = set()

    # Pattern for positive and negative HDFS block IDs
    pattern = re.compile(r"blk_-?\d+")

    with open(LOG_FILE, "r", encoding="utf-8") as file:

        for line in file:

            # Find all block IDs in the current log entry
            matches = pattern.findall(line)

            # Add IDs without duplicates
            block_ids.update(matches)

    return block_ids



def evaluate_predictions(predicted_anomalies):
    """Evaluate predicted anomalies against the HDFS answer key."""

    # Load ground-truth labels
    ground_truth = load_ground_truth()

    # Extract distinct blocks from our sample dataset
    sample_blocks = extract_block_ids()

    # Restrict evaluation to blocks with known labels
    evaluated_blocks = sample_blocks.intersection(ground_truth)

    # Identify actual anomalous blocks
    actual_anomalies = {
        block_id
        for block_id in evaluated_blocks
        if ground_truth[block_id] == "Anomaly"
    }

    # Convert predictions into a set to remove duplicates
    predicted_anomalies = set(predicted_anomalies)

    # Identify predictions outside the evaluation dataset
    ignored_predictions = predicted_anomalies - evaluated_blocks

    # Restrict predictions to evaluated blocks
    predicted_anomalies &= evaluated_blocks

    # Calculate confusion matrix values
    tp = len(actual_anomalies & predicted_anomalies)
    fp = len(predicted_anomalies - actual_anomalies)
    fn = len(actual_anomalies - predicted_anomalies)

    tn = len(
        evaluated_blocks -
        (actual_anomalies | predicted_anomalies)
    )

    # Calculate performance metrics
    precision = tp / (tp + fp) if tp + fp else 0

    recall = tp / (tp + fn) if tp + fn else 0

    f1 = (
        2 * tp / (2 * tp + fp + fn)
        if 2 * tp + fp + fn else 0
    )

    accuracy = (
        (tp + tn) / (tp + tn + fp + fn)
        if tp + tn + fp + fn else 0
    )

    # Return all evaluation results
    return {
        "caught": tp,
        "missed": fn,
        "false_alarms": fp,
        "true_negatives": tn,
        "precision": precision,
        "recall": recall,
        "f1_score": f1,
        "accuracy": accuracy,
        "ignored_predictions": len(ignored_predictions)
    }


def evaluate_llm_savings(total_incidents, llm_calls):
    """Calculate LLM call savings using shared memory."""

    # Validate input values
    if total_incidents < 0:
        raise ValueError("Total incidents cannot be negative.")

    if not 0 <= llm_calls <= total_incidents:
        raise ValueError("Invalid number of LLM calls.")

    # Calculate the number of avoided LLM calls
    calls_saved = total_incidents - llm_calls

    # Calculate the reduction rate
    savings_rate = (
        calls_saved / total_incidents
        if total_incidents else 0
    )

    # Return the evaluation results
    return {
        "total_incidents": total_incidents,
        "llm_calls": llm_calls,
        "llm_calls_saved": calls_saved,
        "savings_rate": savings_rate
    }



if __name__ == "__main__":

    # Load all ground-truth labels
    ground_truth = load_ground_truth()

    # Count labels in the complete answer key
    total_counts = Counter(ground_truth.values())

    print("--- Complete HDFS Answer Key ---")
    print("Total blocks:", len(ground_truth))
    print("Normal blocks:", total_counts["Normal"])
    print("Anomalous blocks:", total_counts["Anomaly"])

    # Extract unique block IDs from our sample
    sample_blocks = extract_block_ids()

    # Identify blocks covered by the answer key
    matched_blocks = sample_blocks.intersection(ground_truth)

    # Identify blocks missing from the answer key
    unmatched_blocks = sample_blocks.difference(ground_truth)

    # Count labels for the sample dataset
    sample_counts = Counter(
        ground_truth[block_id]
        for block_id in matched_blocks
    )

    print("\n--- HDFS Sample Dataset ---")
    print("Distinct blocks:", len(sample_blocks))
    print("Matched blocks:", len(matched_blocks))
    print("Unmatched blocks:", len(unmatched_blocks))
    print("Normal blocks:", sample_counts["Normal"])
    print("Anomalous blocks:", sample_counts["Anomaly"])

    # Calculate answer-key coverage
    if sample_blocks:
        coverage = len(matched_blocks) / len(sample_blocks)
        print(f"Label coverage: {coverage:.2%}")

    # Calculate anomaly percentage among labeled blocks
    if matched_blocks:
        anomaly_rate = (
            sample_counts["Anomaly"] / len(matched_blocks)
        )

        print(f"Anomaly rate: {anomaly_rate:.2%}")
