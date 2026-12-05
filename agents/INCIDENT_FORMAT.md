# Incident report

One report is one block. Ahad scores on `block_id`, so a batch is not a row. The same block in a later batch is a new report, because more lines may have arrived.

Student 5 (Qdrant, `memory/`) stores and searches this shape. The agents do not open Qdrant. They call `save_incident` and `search_incidents` in [`incident.py`](incident.py). Student 5 replaces the body of those two functions. `check_incident` stays as it is.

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

## Functions Student 5 implements

`save_incident(record) -> bool`

- Run `check_incident(record)` first.
- If the list is not empty, store nothing and return `False`.
- Upsert the record in Qdrant. The lookup key is `block_id`. Keep more than one report for the same `block_id` when `Time` or `Description` differs. Return `True`.

`search_incidents(block_ids, limit=3) -> list`

- `block_ids` is a list of strings.
- Return at most `limit` stored reports for each of those block ids, newest first.
- Every returned report must pass `check_incident`.
- No hits, or Qdrant down: return `[]`. Do not raise.

`check_incident(record) -> list of strings`

- Already written. An empty list means the report is valid. Use it in tests. Do not change the rules.

## What the agents do with it

- The Analyst calls `search_incidents` with the block ids in the batch. Hits are background for the model, and they are copied onto `similar_incidents` for that block.
- The Reporter writes one line per block to `output/reports.jsonl` and calls `save_incident` with the same object.
