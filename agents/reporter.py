# reporter.py - Reporter agent: writes one incident report per block_id
# Aryan. Drafted in Cursor to match the watcher style.
# Prompt: "Save one report per block_id with Source, Time, Severity, Description, and similar incidents."

import asyncio
import json
import os

from google.adk.agents import BaseAgent
from google.adk.events import Event
from google.genai import types
from google.adk.a2a.utils.agent_to_a2a import to_a2a

from incident import check_incident, make_incident, save_incident
from llm import ask, load_env, number
from reply import read_json

PORT = 8002
HOST = os.environ.get("AGENT_HOST", "localhost")
OUT = os.path.join(os.path.dirname(__file__), "output")

INSTRUCTION = """You write one incident description per block_id.
Use the severity, the cause, and the log lines.
One sentence of at most 12 words. Do not merge blocks into a single paragraph.
Reply with JSON only:
{"results": [{"block_id": "...", "Description": "..."}]}
Include every block_id in the input.

Incidents:
"""


def descriptions(text):
    parsed = read_json(text)
    found = {}
    if isinstance(parsed, dict):
        for item in parsed.get("results") or []:
            if not isinstance(item, dict):
                continue
            block_id = item.get("block_id")
            description = str(item.get("Description") or "").strip()
            if block_id and description:
                found[block_id] = description
    return found


def save(row):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "reports.jsonl")
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


class Reporter(BaseAgent):
    async def _run_async_impl(self, ctx):
        load_env()
        try:
            data = json.loads(ctx.user_content.parts[0].text)
        except Exception as e:
            print(f"[reporter] bad message: {e}")
            data = {}
        if not isinstance(data, dict):
            data = {}

        found = {}
        try:
            text = await asyncio.to_thread(ask, INSTRUCTION + json.dumps(data), number("REPORTER_MAX_TOKENS", 300))
            found = descriptions(text)
        except Exception as e:
            print(f"[reporter] model call failed, using the causes: {e}")

        records = []
        for block in data.get("incidents") or []:
            if not isinstance(block, dict) or not block.get("block_id"):
                continue
            description = found.get(block["block_id"]) or block.get("cause") or "Not assessed."
            record = make_incident(block, description, block.get("similar_incidents"))
            problems = check_incident(record)
            if problems:
                print("[reporter] skip save: " + "; ".join(problems))
                continue
            save(record)
            records.append(record)
            try:
                # Embedding and Qdrant run off this thread, so a stuck model cannot hold the request.
                await asyncio.wait_for(
                    asyncio.to_thread(save_incident, record, block.get("lines")),
                    timeout=60,
                )
            except Exception as e:
                print(f"[reporter] save failed, report file kept: {e}")
        reply = json.dumps({"results": records})
        yield Event(author=self.name, content=types.Content(role="model", parts=[types.Part(text=reply)]))


reporter = Reporter(name="reporter", description="Writes one incident report per block_id")
a2a_app = to_a2a(reporter, host=HOST, port=PORT)
