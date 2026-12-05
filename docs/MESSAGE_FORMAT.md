# Agent message format

Two A2A messages. Each one is a single text part holding JSON.

The watcher contract for the first message is also in [`watcher/MESSAGE_FORMAT.md`](../watcher/MESSAGE_FORMAT.md).

## JSON the watcher sends to the Analyst

`POST` to `http://localhost:8001`. One batch is one model call.

```json
{
  "batch_id": "w1-000042",
  "watcher": "w1",
  "blocks": [
    {
      "block_id": "blk_-1608999687919862906",
      "reasons": ["exception"],
      "lines": [
        "081109 203615 148 WARN dfs.DataNode: ... blk_-1608999687919862906 ..."
      ]
    }
  ]
}
```

| Field | Meaning |
|---|---|
| `batch_id` | Watcher name plus a running number. The reply copies it. |
| `watcher` | Which watcher sent the batch (`w1`, `w2`, ...). |
| `blocks` | Flagged blocks in this batch. Current `.env` uses `BATCH_SIZE=4`. |
| `block_id` | HDFS `blk_...`, OpenStack `instance-<uuid>`, or `topic:pN`. |
| `reasons` | Rule words that matched, such as `exception` or `error`. |
| `lines` | Flagged lines for that block, at most 20, in arrival order. |

The Analyst replies to the watcher with one result per `block_id`: `severity` (`low`, `medium`, or `high`) and `cause`.

## JSON the Analyst sends to the Reporter

`POST` to `http://localhost:8002` (`REPORTER_URL`). This is sent in the background. The watcher does not wait for it.

Each incident is the watcher block plus the Analyst result and any similar incidents found before the model call.

```json
{
  "batch_id": "w1-000042",
  "watcher": "w1",
  "incidents": [
    {
      "block_id": "blk_-1608999687919862906",
      "severity": "medium",
      "cause": "Block write failed due to stream read IOException.",
      "reasons": ["exception"],
      "lines": [
        "081109 203615 148 WARN dfs.DataNode: ... blk_-1608999687919862906 ..."
      ],
      "similar_incidents": [
        {
          "block_id": "blk_591782491993940359",
          "Severity": "medium",
          "Description": "Medium severity block write failed due to stream read IOException."
        }
      ]
    }
  ]
}
```

| Field | Meaning |
|---|---|
| `batch_id` | Same id the watcher sent. |
| `watcher` | Same watcher name. |
| `incidents` | One object per block the Analyst answered. |
| `severity` | `low`, `medium`, or `high`. |
| `cause` | The Analyst's cause for this block. At most 12 words. |
| `reasons` | Copied from the watcher block. |
| `lines` | Copied from the watcher block. The Reporter uses these for the time and the Qdrant save. |
| `similar_incidents` | Past HDFS incidents for this block. Each item has `block_id`, `Severity`, and `Description`. Empty when the search finds nothing. |

The Reporter writes one line per block to `agents/output/reports.jsonl`. That saved record is documented in [`agents/INCIDENT_FORMAT.md`](../agents/INCIDENT_FORMAT.md).
