# test_reply.py - checks the reply shaper and the model settings, no network
# Aryan. Drafted in Cursor.
# Prompt: "Test the JSON check without calling a model."

import os

from reply import fix_reply, read_json
import llm

batch = {
    "batch_id": "w1-000042",
    "blocks": [
        {"block_id": "blk_1", "reasons": ["error"], "lines": ["disk failed"]},
        {"block_id": "blk_2", "reasons": ["warn"], "lines": ["slow"]},
    ],
}

fenced = """```json
{"batch_id": "w1-000042", "results": [
  {"block_id": "blk_1", "severity": "HIGH", "cause": "Disk failed while the block was copied."},
  {"block_id": "blk_other", "severity": "low", "cause": "not in this batch"},
  {"block_id": "blk_2", "severity": "urgent", "cause": ""}
]}
```"""

data = read_json(fenced)
assert data is not None
reply = fix_reply(batch, data)
assert reply["batch_id"] == "w1-000042"
assert [item["block_id"] for item in reply["results"]] == ["blk_1", "blk_2"]
assert reply["results"][0]["severity"] == "high"
assert reply["results"][0]["cause"].startswith("Disk failed")
assert reply["results"][1]["severity"] == "medium"
assert reply["results"][1]["cause"] == "Not assessed."
assert "reasons" not in reply["results"][0]
assert "lines" not in reply["results"][0]

empty = fix_reply(batch, None)
assert len(empty["results"]) == 2
assert empty["results"][0]["severity"] == "medium"
assert read_json("no json here") is None
assert read_json("") is None

os.environ["LLM_PROVIDER"] = "ollama"
os.environ["LLM_MODEL"] = "llama3.1"
os.environ["LLM_API_BASE"] = ""
os.environ["LLM_API_KEY"] = ""
model, base, key = llm.config()
assert model == "ollama/llama3.1"
assert base == ""
assert key == ""

os.environ["LLM_PROVIDER"] = "groq"
os.environ["LLM_MODEL"] = "qwen/qwen3.8-27b"
model, base, key = llm.config()
assert model == "groq/qwen/qwen3.8-27b"

os.environ["ANALYST_MAX_TOKENS"] = "400"
assert llm.number("ANALYST_MAX_TOKENS", 2000) == 400
os.environ["ANALYST_MAX_TOKENS"] = "0"
assert llm.number("ANALYST_MAX_TOKENS", 2000) == 2000
os.environ["REPORTER_MAX_TOKENS"] = "nope"
assert llm.number("REPORTER_MAX_TOKENS", 300) == 300

os.environ["LLM_PROVIDER"] = "gemini"
os.environ["LLM_MODEL"] = "gemini-2.5-flash"
os.environ["LLM_API_BASE"] = "http://localhost:8000/v1"
os.environ["LLM_API_KEY"] = "local"
model, base, key = llm.config()
assert model == "gemini/gemini-2.5-flash"
assert base == "http://localhost:8000/v1"
assert key == "local"

os.environ.pop("LLM_PROVIDER", None)
os.environ.pop("LLM_MODEL", None)
saved_env = llm.ENV_PATH
llm.ENV_PATH = "missing.env"
model, base, key = llm.config()
llm.ENV_PATH = saved_env
assert model == "groq/qwen/qwen3.8-27b"

print("reply checks passed")
