# Agents (Aryan)

Two Google ADK agents on A2A. The Analyst rates each flagged block and answers the watcher. The Reporter writes one report per `block_id`, which is the id Ahad scores on. HDFS reports are saved in the Qdrant cluster and searched before the next model call. The record shape and the check are in `incident.py`.

The watcher contract is unchanged: [`watcher/MESSAGE_FORMAT.md`](../watcher/MESSAGE_FORMAT.md).

## Run

From the repo root, with Docker Desktop running. Kafka is the `kafka/` compose file. Qdrant is three nodes:

```
docker compose -f infra/docker-compose.qdrant.yml up -d
```

That publishes `localhost:6333`, `localhost:6343`, and `localhost:6353`. Create the HDFS collection once:

```
python -m memory.hdfs_shared_memory
```

<<<<<<< Updated upstream
Copy `.env.example` to `.env` and set the key for the provider you use. The current pair is Groq and `qwen/qwen3.8-27b`. Leave `LLM_API_BASE` and `LLM_API_KEY` empty. `BATCH_SIZE` is 4 and `CALLS_PER_MIN` is 1 so one Analyst call and one Reporter call stay inside the output-token cap. Variable names are explained in `.env.example`.
=======
Copy `.env.example` to `.env` and set the key for the provider you use. The current pair is Groq and `qwen/qwen3.8-27b`. Leave `LLM_API_BASE` and `LLM_API_KEY` empty. Groq's output-token cap cuts a batch of 3 or 4 blocks mid-JSON, so `BATCH_SIZE` is 2 and `CALLS_PER_MIN` is 1. Variable names are explained in `.env.example`. The short course paragraph is `REPORT_PARAGRAPH.md` (PDF: `report_for_daria.pdf`).
>>>>>>> Stashed changes

From the repo root, with the project venv active:

```
pip install -r requirements.txt
```

From this `agents` folder, start the Reporter, then the Analyst. Use the venv's Python so Qdrant and the embedding model import. Each is an ADK `BaseAgent` served by `to_a2a`.

```
..\venv\Scripts\python.exe -m uvicorn reporter:a2a_app --host localhost --port 8002
..\venv\Scripts\python.exe -m uvicorn analyst:a2a_app --host localhost --port 8001
```

Agent card: `http://localhost:8001/.well-known/agent-card.json`

From `watcher/`, after the loader has filled `hdfs-logs`:

```
python worker.py w1 --analyst http://localhost:8001
```

Restart both agents after any `.env` change. A value already in the shell is not replaced.

Other providers are in `.env.example`. OpenAI is `LLM_PROVIDER=openai` and `LLM_MODEL=gpt-4o-mini` with `OPENAI_API_KEY`. OpenRouter is `LLM_PROVIDER=openrouter` and `LLM_MODEL=google/gemini-2.5-flash` with `OPENROUTER_API_KEY`. Ollama is `LLM_PROVIDER=ollama` and `LLM_MODEL=llama3.2` with `OLLAMA_API_BASE`. Gemini is `LLM_PROVIDER=gemini` and `LLM_MODEL=gemini-2.5-flash` with `GEMINI_API_KEY`.

## Files

- `llm.py` - one LiteLLM call. `LLM_MODEL` picks the provider
- `reply.py` - makes sure every block_id has a valid severity and cause
- `analyst.py` - Analyst, port 8001. Forwards the batch to the Reporter over A2A
- `reporter.py` - Reporter, port 8002, one report per block in `output/reports.jsonl`
- `incident.py` - record shape, `check_incident`, and the HDFS Qdrant save and search
- `INCIDENT_FORMAT.md` - that contract
<<<<<<< Updated upstream
- `test_reply.py` - checks the JSON shaping, no model call
- `test_incident.py` - checks the incident record, no Qdrant
- `Dockerfile`, `docker-compose.yml` - both agents in containers
- `report_for_daria.pdf` - short report paragraph
=======
- `test_reply.py` - JSON shaping, severity fallback, provider join, token numbers; no model call
- `test_incident.py` - incident record, mocked HDFS save/search; no live Qdrant
- `REPORT_PARAGRAPH.md`, `report_for_daria.pdf` - short paragraph for Daria. Rebuild with `python make_report_pdf.py`
- `DETAILED_REPORT.md`, `detailed_report.pdf`, `report-assets/` - detailed **agents flow** report (A2A sequence + architecture screenshots). Rebuild with `python make_detailed_report_pdf.py`
- `Dockerfile`, `docker-compose.yml` - both agents in containers
>>>>>>> Stashed changes

## Run in Docker

From this folder. Docker Desktop must be running. The image gets its model settings from the repo-root `.env`. Ollama on the host is reached at `host.docker.internal:11434`.

```
docker compose up --build
```

The watcher on the host still uses `http://localhost:8001`. Inside the compose network the Analyst calls the Reporter at `http://reporter:8002`.

Start the agents on the host to use Qdrant. `memory/shared_memory.py` calls `localhost:6333`, `6343`, and `6353`. Inside a container, localhost is that container, so those calls do not reach the host cluster.

## What they send

The watcher sends one batch as JSON. The Analyst replies with one result per block: `block_id`, `severity` (`low`, `medium`, `high`), and `cause`. Both messages are in [`docs/MESSAGE_FORMAT.md`](../docs/MESSAGE_FORMAT.md).

The Analyst then sends the Reporter a separate A2A message. It adds `reasons` and `lines`, which the watcher reply does not include:

```json
{"batch_id": "w1-000042", "watcher": "w1", "incidents": [{"block_id": "blk_1", "severity": "high", "cause": "...", "reasons": ["error"], "lines": ["..."]}]}
```

The Reporter writes one JSON object per block, then calls `save_incident` with that same object. Fields: `block_id`, `Source`, `Time`, `Severity`, `Description`, `similar_incidents`. See `INCIDENT_FORMAT.md`.

`REPORTER_URL` changes where the Analyst forwards a batch. Default is `http://localhost:8002`.

## Error handling

- A bad batch still gets a JSON reply: empty `results`, so the watcher can move on.
- A failed model call still returns one result per block, severity `medium`, cause `Not assessed.`
- The reply to the watcher is sent without waiting for the Reporter. If the Reporter is down, the Analyst prints that and the watcher still gets its JSON.
- A failed past-incident search is ignored. The batch is judged on its own lines.
- Search and save embed with `all-MiniLM-L6-v2` on a worker thread, and each wait is 60 seconds. A stuck embed does not hold the reply to the watcher. The model is loaded with one torch thread so `encode` cannot deadlock. See `memory/README.md`.
- The Reporter still writes the paragraph if the model call fails, using the causes already in the message.
- A record that fails `check_incident` is not passed to `save_incident`. The paragraph file is still written.

## Qdrant

`save_incident` and `search_incidents` in `incident.py` call `save_hdfs_incident` and `find_similar_hdfs_incidents`. The collection is `hdfs_incidents`. Only an HDFS block (`blk_...`) is stored. Search runs on the block's log lines before the Analyst calls the model. The Reporter writes `output/reports.jsonl` first, then saves. A Qdrant error keeps that line and prints the failure. The field list is in `INCIDENT_FORMAT.md`. The cluster and the embedding lock are in `memory/README.md`.

<<<<<<< Updated upstream
```
python test_incident.py
```

=======
## Tests

From this `agents` folder, with the project venv active. Neither test calls Groq or a live Qdrant node.

```
python test_reply.py
python test_incident.py
```

`test_reply.py` checks fenced JSON parsing, one result per input `block_id`, bad severity → `medium`, empty cause → `Not assessed.`, and that `LLM_PROVIDER` + `LLM_MODEL` join for Groq, Ollama, and Gemini. `test_incident.py` checks `make_incident` / `check_incident`, HDFS-only save, empty logs rejected, and search mapping (`analysis` → `Description`).

On Daria's end-to-end HDFS sample run (watcher + both agents + Groq), **69** blocks got a real assessment and **8** were left as `Not assessed.`

>>>>>>> Stashed changes
## Output (not uploaded)

- `output/reports.jsonl` - one report per block_id
