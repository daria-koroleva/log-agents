# Agents (Aryan)

Two Google ADK agents on A2A. The Analyst rates each flagged block and answers the watcher. The Reporter writes one report per `block_id`, which is the id Ahad scores on. Qdrant save and search belong to Student 5. The record shape and the check are in `incident.py`.

The watcher contract is unchanged: [`watcher/MESSAGE_FORMAT.md`](../watcher/MESSAGE_FORMAT.md).

## Gemini key and ADK quickstart

From the log-agents folder, with the project venv active:

```
pip install -r requirements.txt
```

The repo-root `.env` is the switch (that file is not uploaded). `LLM_PROVIDER` is the host. `LLM_MODEL` is that host's model id. Leave `LLM_API_BASE` and `LLM_API_KEY` empty so they are not sent to every provider.

Groq, the current choice:

```
LLM_PROVIDER=groq
LLM_MODEL=qwen/qwen3.8-27b
GROQ_API_KEY=your-key
```

Self-hosted Ollama:

```
LLM_PROVIDER=ollama
LLM_MODEL=llama3.2
OLLAMA_API_BASE=http://localhost:11434
```

Gemini:

```
LLM_PROVIDER=gemini
LLM_MODEL=gemini-2.5-flash
GEMINI_API_KEY=your-key
```

From this `agents` folder, start the Reporter, then the Analyst. Each is an ADK `BaseAgent` served by `to_a2a`, same shape as `watcher/fake_analyst.py`.

```
uvicorn reporter:a2a_app --host localhost --port 8002
uvicorn analyst:a2a_app --host localhost --port 8001
```

Agent card: `http://localhost:8001/.well-known/agent-card.json`

From `watcher/`:

```
python worker.py w1 --analyst http://localhost:8001
```

OpenAI is `LLM_PROVIDER=openai` and `LLM_MODEL=gpt-4o-mini` with `OPENAI_API_KEY`. OpenRouter is `LLM_PROVIDER=openrouter` and `LLM_MODEL=google/gemini-2.5-flash` with `OPENROUTER_API_KEY`. Restart both agents after changing `.env`.

## Files

- `llm.py` - one LiteLLM call. `LLM_MODEL` picks the provider
- `reply.py` - makes sure every block_id has a valid severity and cause
- `analyst.py` - Analyst, port 8001. Forwards the batch to the Reporter over A2A
- `reporter.py` - Reporter, port 8002, one report per block in `output/reports.jsonl`
- `incident.py` - record shape, `check_incident`, and the save/search hooks for Student 5
- `INCIDENT_FORMAT.md` - that contract
- `test_reply.py` - checks the JSON shaping, no model call
- `test_incident.py` - checks the incident record, no Qdrant
- `Dockerfile`, `docker-compose.yml` - both agents in containers
- `report_for_daria.pdf` - short report paragraph

## Run in Docker

From this folder. Docker Desktop must be running. Ollama on the host is reached at `host.docker.internal:11434`. For Gemini, set `LLM_MODEL` and `GEMINI_API_KEY` in the shell before this command.

```
docker compose up --build
```

The watcher on the host still uses `http://localhost:8001`. Inside the compose network the Analyst calls the Reporter at `http://reporter:8002`.

## What they send

The watcher sends one batch as JSON. The Analyst replies with one result per block: `block_id`, `severity` (`low`, `medium`, `high`), and `cause`.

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
- The Reporter still writes the paragraph if the model call fails, using the causes already in the message.
- A record that fails `check_incident` is not passed to `save_incident`. The paragraph file is still written.

## For Student 5

`save_incident` and `search_incidents` in `incident.py` are the only Qdrant hooks. Replace their bodies. Keep `check_incident`. The field list is in `INCIDENT_FORMAT.md`.

```
python test_incident.py
```

## Output (not uploaded)

- `output/reports.jsonl` - one report per block_id
