# Agents flow report (Aryan)

**Owner:** Aryan · folder `agents/`  
**What it shows:** two Google ADK agents talking over **A2A**  
**Model:** Groq `qwen/qwen3.8-27b` · `BATCH_SIZE=2`

---

## What my part is

My part is the **agents flow** after the watcher has flagged suspicious log blocks.

There are two agents:

| Agent | Port | Job |
|---|---|---|
| **Analyst** | 8001 | Rate each block: severity + short cause. Answer the watcher. |
| **Reporter** | 8002 | Turn that into a saved incident report (and store it in Qdrant). |

They are separate processes. The watcher only calls the Analyst. The Analyst calls the Reporter over A2A in the background. That split is the distributed design this part owns.

---

## Agents flow (one batch)

![A2A sequence: Watcher waits for Analyst, then background Reporter handoff](report-assets/sequence-a2a.png)

*Figure 1. Agents flow (Archify sequence). Top = sync reply to the watcher. Bottom = background handoff to the Reporter.*

### Step by step

1. **Watcher → Analyst (A2A)**  
   JSON batch: `batch_id`, `watcher`, `blocks[]` (`block_id`, `reasons`, `lines`).

2. **Analyst → Qdrant**  
   Search similar past HDFS incidents for those log lines (optional context).

3. **Analyst → Groq**  
   One model call for the whole batch. Output: severity (`low` / `medium` / `high`) and a cause of at most 12 words, one per `block_id`.

4. **Analyst → Watcher (A2A reply)**  
   JSON results go back immediately. The watcher is done for this batch.

5. **Analyst → Reporter (A2A handoff, background)**  
   Same results plus `lines` and `similar_incidents`. The watcher does **not** wait for this.

6. **Reporter → Groq**  
   One model call: one `Description` sentence per block (at most 12 words).

7. **Reporter saves**  
   One line per `block_id` in `output/reports.jsonl`, then `save_hdfs_incident` into Qdrant.

Where the agents sit relative to Kafka / Groq / Qdrant:

![Architecture around Analyst and Reporter](report-assets/architecture-a2a.png)

*Figure 2. System context (Archify architecture). Orange box = Agents (Aryan).*

---

## What each agent sends

**Watcher → Analyst** (input to my part):

```json
{
  "batch_id": "w1-000042",
  "watcher": "w1",
  "blocks": [
    {
      "block_id": "blk_...",
      "reasons": ["exception"],
      "lines": ["081109 203615 ..."]
    }
  ]
}
```

**Analyst → Watcher** (sync reply):

```json
{
  "batch_id": "w1-000042",
  "results": [
    { "block_id": "blk_...", "severity": "medium", "cause": "..." }
  ]
}
```

**Analyst → Reporter** (background A2A):

```json
{
  "batch_id": "w1-000042",
  "watcher": "w1",
  "incidents": [
    {
      "block_id": "blk_...",
      "severity": "medium",
      "cause": "...",
      "reasons": ["exception"],
      "lines": ["..."],
      "similar_incidents": []
    }
  ]
}
```

Full field notes: `docs/MESSAGE_FORMAT.md`. Saved report shape: `INCIDENT_FORMAT.md`.

---

## Analyst vs Reporter

| | Analyst | Reporter |
|---|---|---|
| Listens on | `:8001` | `:8002` |
| Called by | Watcher | Analyst (A2A) |
| Model output | Severity + cause | Description |
| Qdrant | Search before Groq | Save after writing the report |
| If Groq fails | `Not assessed.` for each block | Keep Analyst cause; still write the row |
| Blocks the watcher? | Yes (until reply) | No |

The handoff uses `asyncio.create_task`. If the Reporter is slow, the Analyst logs `reporter not reachable, continuing` and the watcher already has its answer.

---

## Groq limit and why batch size is 2

Groq counts **reserved** output tokens (not only tokens written) against about **1000 OTPM**.

- Analyst reserves `ANALYST_MAX_TOKENS=400`
- Reporter reserves `REPORTER_MAX_TOKENS=300`
- Together = 700 per minute with `CALLS_PER_MIN=1`

A full Analyst JSON is about **80 tokens per block**. With batch size **3 or 4**, the reply often hits 400 tokens, the JSON is cut off, parse fails, and **every** block in that batch becomes `Not assessed.`

So for HDFS we use:

```
BATCH_SIZE=2
CALLS_PER_MIN=1
```

| Batch size | Fits in 400 tokens? | Result |
|---|---|---|
| 2 | Yes | Real causes |
| 3–4 | Often no | Whole batch `Not assessed.` |

---

## How I tested the agents flow

**Unit tests** (no live Groq / Qdrant), from `agents/`:

```
python test_reply.py
python test_incident.py
```

- `test_reply.py` — JSON shaping, fallbacks, provider join, token env parsing  
- `test_incident.py` — report record shape, HDFS save/search hooks (mocked)

**End-to-end agents flow** — watcher calls Analyst; Analyst hands off to Reporter; reports land in `output/reports.jsonl`.

**Daria’s HDFS run (reported):**

| Outcome | Count |
|---|---|
| Assessed | **69** |
| `Not assessed.` | **8** |

Both agents also run in Docker (`docker-compose.yml`): Analyst uses `REPORTER_URL=http://reporter:8002`.

---

## Fault handling in the flow

- Bad batch → empty `results` (watcher can continue)
- Groq failure on Analyst → `medium` + `Not assessed.` per block
- Groq failure on Reporter → keep Analyst `cause`, still append the report
- Qdrant search failure → judge the batch without similar incidents
- Qdrant save failure → keep the `reports.jsonl` line
- Reporter timeout → watcher reply already sent

---

## Files for this part

| File | Role |
|---|---|
| `analyst.py` | Analyst A2A service |
| `reporter.py` | Reporter A2A service |
| `llm.py` | Shared LiteLLM / Groq call |
| `reply.py` | Force one valid result per `block_id` |
| `incident.py` | Report shape + Qdrant save/search hooks |
| `test_reply.py` / `test_incident.py` | Unit tests |
| `DETAILED_REPORT.md` / `detailed_report.pdf` | This report |

**Course point:** multi-agent **A2A** with an async handoff — watcher stays responsive if Reporter/Groq is slow.
