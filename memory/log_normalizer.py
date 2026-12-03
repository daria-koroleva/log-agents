import re



def normalize_log(log):
    """Normalize an HDFS log entry for similarity comparison."""

    # Remove leading timestamp and thread ID
    log = re.sub(
        r"^\d{6}\s+\d{6}\s+\d+\s+",
        "",
        log
    )

    # Replace HDFS block IDs
    log = re.sub(
        r"blk_-?\d+",
        "[BLOCK_ID]",
        log
    )

    # Replace IPv4 addresses with port numbers
    log = re.sub(
        r"/?(?:\d{1,3}\.){3}\d{1,3}:\d+",
        "[ENDPOINT]",
        log
    )

    # Replace remaining IPv4 addresses
    log = re.sub(
        r"/?(?:\d{1,3}\.){3}\d{1,3}",
        "[IP_ADDRESS]",
        log
    )

    # Replace absolute file paths
    log = re.sub(
        r"(?<!\S)/(?:[^\s/]+/)*[^\s/]+",
        "[FILE_PATH]",
        log
    )

    # Replace numerical block sizes
    log = re.sub(
        r"\bsize\s+\d+\b",
        "size [SIZE]",
        log
    )

    # Remove extra whitespace
    log = " ".join(log.split())

    return log
