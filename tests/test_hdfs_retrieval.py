from uuid import uuid4

from memory.hdfs_parser import group_logs_by_block
from memory import hdfs_shared_memory as memory
from memory.shared_memory import execute_with_failover


def main():

    # Preserve the original collection name
    original_collection = memory.COLLECTION_NAME

    # Generate a unique temporary test collection name
    test_collection = f"hdfs_incidents_test_{uuid4().hex}"

    # Redirect shared memory operations to the test collection
    memory.COLLECTION_NAME = test_collection

    try:

        # Create the replicated test collection
        memory.create_hdfs_collection()

        # Load actual HDFS block histories
        block_logs = group_logs_by_block()

        # Select the reference incident
        reference_block = "blk_-8531310335568756456"

        # Insert an illustrative incident into the test collection
        incident_id = memory.save_hdfs_incident(
            block_id=reference_block,
            logs=block_logs[reference_block],
            analysis="Illustrative analysis for retrieval testing only.",
            severity="Unknown"
        )

        # Define the expected retrieval behavior
        test_cases = [
            ("blk_-8531310335568756456", True),
            ("blk_3947106522258141922", True),
            ("blk_-3544583377289625738", False)
        ]

        # Execute the retrieval tests
        for block_id, expected_match in test_cases:

            print("\nBlock ID:", block_id)

            matches = memory.find_similar_hdfs_incidents(
                block_logs[block_id],
                consistency="quorum"
            )

            print("Candidates found:", len(matches))

            # Display the retrieved candidates
            for match in matches:
                print("Matched block:", match["block_id"])
                print("Cosine:", match["cosine_similarity"])
                print("Jaccard:", match["jaccard_similarity"])

            # Verify the expected retrieval behavior
            assert bool(matches) == expected_match

            # Verify the identity of the retrieved incident
            if expected_match:
                assert matches[0]["incident_id"] == incident_id

            print("Test: PASSED")

        print("\nALL HDFS RETRIEVAL TESTS PASSED")

    finally:

        # Restore the original collection name
        memory.COLLECTION_NAME = original_collection

        # Remove only the temporary test collection
        execute_with_failover(
            lambda client: client.delete_collection(
                collection_name=test_collection
            )
        )

        print("Temporary test collection removed.")


if __name__ == "__main__":
    main()