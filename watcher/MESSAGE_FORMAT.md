# Watcher ↔ Analyst message format

Agreed between Samuel (watchers) and Aryan (Analyst agent).

## How a batch travels

- The watcher sends one A2A message to the Analyst, with **one text part** holding the batch as JSON.
- The Analyst answers with **one text part** holding the reply as JSON.
- Analyst address: `http://localhost:8001` (agent card at `/.well-known/agent-card.json`).

## Batch (watcher → Analyst)

```json
{
  "batch_id": "w1-000042",
  "watcher": "w1",
  "blocks": [
    {
      "block_id": "blk_-1608999687919862906",
      "reasons": ["exception"],
      "lines": [
        "081109 203615 148 WARN dfs.DataNode: ... blk_-1608999687919862906 ...",
        "..."
      ]
    }
  ]
}
```

| Field | Meaning |
|---|---|
| `batch_id` | Watcher name + running number. Unique per batch, so both sides can match answers and spot duplicates. |
| `watcher` | Which watcher sent it (w1, w2, ...). |
| `blocks` | 1 to 15 flagged blocks. |
| `block_id` | The group the lines belong to. HDFS: the block ID (`blk_...`). OpenStack: the VM, as `instance-<uuid>`. Zookeeper: one group per partition, as `zookeeper-logs:p3`. |
| `reasons` | Which rule words matched (exception, error, warn, ...). |
| `lines` | Up to 20 flagged lines for that block, in the order they arrived. |

## Reply (Analyst → watcher)

```json
{
  "batch_id": "w1-000042",
  "results": [
    {
      "block_id": "blk_-1608999687919862906",
      "severity": "high",
      "cause": "Datanode stopped responding while the block was being replicated"
    }
  ]
}
```

| Field | Meaning |
|---|---|
| `batch_id` | Same as in the batch. |
| `results` | **One entry per block in the batch.** |
| `severity` | `low`, `medium` or `high`. |
| `cause` | One or two sentences. |

## Rules

1. **One result per block_id.** If a block is missing from the reply, the watcher sends it again in a later batch (at most 3 tries).
2. **Reply with JSON only.** The watcher also accepts JSON wrapped in ```json fences, but plain JSON is safest.
3. **Blocks can be partial.** A block's lines arrive over time, so the same block can come back later with more lines. Treat each batch on its own.
4. **Limits on the watcher side:** at most 15 blocks per batch, 20 lines per block, 10 calls per minute (changeable).
5. **Errors:** if the Analyst is down or times out (2 minutes), the watcher keeps the blocks and tries again later.

## Suggested instruction for the Analyst agent

```
You receive a JSON batch of suspicious log blocks from a distributed system.
For every block in "blocks", explain in 1-2 sentences what most likely went wrong
and rate severity as low, medium or high.
Reply with JSON only, in this exact form:
{"batch_id": "<same as input>", "results": [{"block_id": "...", "severity": "...", "cause": "..."}]}
Include exactly one result for every block_id in the input. Do not skip any.
```