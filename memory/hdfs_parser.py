
import re
from collections import defaultdict
from scoring.evaluation import LOG_FILE, load_ground_truth


def group_logs_by_block():
    """Group HDFS log entries according to their block IDs."""

    # Map each block ID to a list of log entries
    block_logs = defaultdict(list)

    # Regular expression for extracting block IDs
    pattern = re.compile(r"blk_-?\d+")

    with open(LOG_FILE, "r", encoding="utf-8") as file:

        for line in file:

            # Remove unnecessary whitespace
            line = line.strip()

            # Extract distinct block IDs from this line
            block_ids = set(pattern.findall(line))

            # Associate the log entry with each block
            for block_id in block_ids:
                block_logs[block_id].append(line)

    return dict(block_logs)


if __name__ == "__main__":

    # Group log entries by block ID
    block_logs = group_logs_by_block()

    # Load the HDFS ground-truth labels
    ground_truth = load_ground_truth()

    print("--- HDFS Block Histories ---")
    print("Total distinct blocks:", len(block_logs))

    # Calculate the number of logs per block
    sizes = [
        len(logs)
        for logs in block_logs.values()
    ]

    print("Minimum logs per block:", min(sizes))
    print("Maximum logs per block:", max(sizes))
    print(f"Average logs per block: {sum(sizes)/len(sizes):.2f}")

    # Display three actual anomalous block histories
    displayed = 0

    for block_id, logs in block_logs.items():

        if ground_truth.get(block_id) == "Anomaly":

            print("\n" + "=" * 60)
            print("Block ID:", block_id)
            print("Actual label:", ground_truth[block_id])
            print("Number of log entries:", len(logs))
            print("=" * 60)

            # Display up to ten log entries
            for log in logs[:10]:
                print(log)

            displayed += 1

            if displayed == 3:
                break
