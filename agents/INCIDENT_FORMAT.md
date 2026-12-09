# Incident report

One report is one block. Ahad scores on `block_id`, so a batch is not a row. The same block in a later batch is a new report, because more lines may have arrived.

`save_incident` and `search_incidents` in [`incident.py`](incident.py) call `save_hdfs_incident` and `find_similar_hdfs_incidents` in `memory/hdfs_shared_memory.py`. `check_incident` stays as it is. The Qdrant collection is HDFS only.

## Fields

```json
{
  "block_id": "blk_-3102267849859399193",
  "Source": "hdfs",
  "Time": "2008-11-09 20:36:15",
  "Severity": "medium",
  "Description": "The datanode timed out while the block was being written.",
  "similar_incidents": [
    {
      "block_id": "blk_-4584260656075541553",
      "Severity": "medium",
      "Description": "An earlier write on this block also reset the connection."
    }
  ]
}
```

| Field | Meaning |
|---|---|
| `block_id` | The id Ahad scores on. HDFS `blk_...`, OpenStack `instance-<uuid>`, or `zookeeper-logs:p3`. |
| `Source` | Where the block came from: `hdfs`, `openstack`, or the topic name such as `zookeeper-logs`. |
| `Time` | Timestamp from the first log line that has one. HDFS `081109 203615` is stored as `2008-11-09 20:36:15`. Empty string when the line has no time. |
| `Severity` | `low`, `medium` or `high`. |
| `Description` | One or two sentences about this block only. |
| `similar_incidents` | Earlier reports for this block, from `search_incidents`. A list. Each item has a `block_id`. May be empty. |

`output/reports.jsonl` has one of these objects per line.

## Functions

`save_incident(record, logs) -> bool`

- Run `check_incident(record)` first. An invalid record is not stored and returns `False`.
- An HDFS record calls `save_hdfs_incident(block_id, logs, analysis, severity)`. `analysis` is `Description`. `logs` are the block's lines.
- A non-HDFS record is not sent to this collection. The report file is still written.

`search_incidents(logs, limit=3) -> list`

- `logs` are one block's lines. The call is `find_similar_hdfs_incidents(logs, limit=limit)`.
- Each hit is returned as a report: `analysis` becomes `Description`, `severity` becomes `Severity`.
- Every returned report passes `check_incident`. No hits, or Qdrant down: return `[]`.

`check_incident(record) -> list of strings`

- Already written. An empty list means the report is valid. Do not change the rules.

## What the agents do with it

- The Analyst calls `search_incidents` with each block's lines before the model call. Hits are background for the model, and they are copied onto `similar_incidents` for that block.
- The Reporter writes one line per block to `output/reports.jsonl` and calls `save_incident` with the same object and that block's lines.
