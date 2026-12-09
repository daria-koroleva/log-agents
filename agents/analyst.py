# analyst.py - Analyst agent: reads a watcher batch and replies with severity and cause
# Aryan. Drafted in Cursor to match the watcher message format.
# Prompt: "Answer each watcher batch with one severity and cause per block, then tell the Reporter."

import asyncio
import json
import os

from google.adk.agents import BaseAgent
from google.adk.events import Event
from google.genai import types
from google.adk.a2a.utils.agent_to_a2a import to_a2a
from a2a.client import create_client
from a2a.helpers import new_text_message
from a2a.types import SendMessageRequest, Role

from incident import search_incidents
from llm import ask, load_env, number
from reply import fix_reply, read_json

REPORTER_WAIT = 120  # the reply to the watcher is sent without waiting for this
PORT = 8001
HOST = os.environ.get("AGENT_HOST", "localhost")
_background = set()

INSTRUCTION = """You receive a JSON batch of suspicious log blocks from a distributed system.
For every block in "blocks", give one cause of at most 12 words
and rate severity as low, medium or high.
high: crash, data loss, or a node that stopped.
medium: a failed or timed-out operation that may recover.
low: a warning or a single refused connection.
Reply with JSON only, in this exact form:
{"batch_id": "<same as input>", "results": [{"block_id": "...", "severity": "...", "cause": "..."}]}
Include exactly one result for every block_id in the input. Do not skip any.

Batch:
"""


def reporter_url():
    load_env()
    return os.environ.get("REPORTER_URL", "http://localhost:8002")


async def _send_reporter(payload):
    client = await create_client(reporter_url())
    try:
        msg = new_text_message(json.dumps(payload), role=Role.ROLE_USER)
        async for _ in client.send_message(SendMessageRequest(message=msg)):
            pass
    finally:
        try:
            await client.close()
        except Exception:
            pass


async def tell_reporter(payload):
    # best effort: a missing or slow Reporter must not stop the reply to the watcher
    try:
        await asyncio.wait_for(_send_reporter(payload), REPORTER_WAIT)
    except Exception as e:
        print(f"[analyst] reporter not reachable, continuing: {e}")


def hand_off(payload):
    task = asyncio.create_task(tell_reporter(payload))
    _background.add(task)
    task.add_done_callback(_background.discard)


async def past_by_block(blocks):
    # Each block is searched by its own log lines. A miss leaves that block on its own.
    # The embedding call runs off this thread. A stuck model must not block the reply.
    grouped = {}
    notes = []
    for block in blocks or []:
        if not isinstance(block, dict) or not block.get("block_id"):
            continue
        block_id = block["block_id"]
        grouped.setdefault(block_id, [])
        try:
            found = await asyncio.wait_for(
                asyncio.to_thread(search_incidents, block.get("lines") or []),
                timeout=60,
            )
        except Exception as e:
            print(f"[analyst] past-incident search failed, continuing: {e}")
            continue
        for item in found:
            if not isinstance(item, dict):
                continue
            note = {
                "block_id": item.get("block_id", ""),
                "Severity": item.get("Severity", ""),
                "Description": item.get("Description", ""),
            }
            notes.append(note)
            grouped[block_id].append(note)
    return notes, grouped


def incidents_for(batch, reply, grouped):
    by_id = {}
    for block in batch.get("blocks") or []:
        if isinstance(block, dict) and block.get("block_id"):
            by_id[block["block_id"]] = block
    incidents = []
    for result in reply["results"]:
        block = by_id.get(result["block_id"], {})
        incidents.append({
            "block_id": result["block_id"],
            "severity": result["severity"],
            "cause": result["cause"],
            "reasons": block.get("reasons", []),
            "lines": block.get("lines", []),
            "similar_incidents": list(grouped.get(result["block_id"], [])),
        })
    return incidents


class Analyst(BaseAgent):
    async def _run_async_impl(self, ctx):
        load_env()
        try:
            raw = ctx.user_content.parts[0].text
            batch = json.loads(raw)
            if not isinstance(batch, dict):
                raise ValueError("batch is not an object")
        except Exception as e:
            print(f"[analyst] bad batch, empty reply: {e}")
            reply = {"batch_id": "", "results": []}
        else:
            blocks = [b for b in batch.get("blocks") or [] if isinstance(b, dict) and b.get("block_id")]
            prompt = INSTRUCTION + json.dumps(batch)
            notes, grouped = await past_by_block(blocks)
            if notes:
                prompt += "\n\nPast incidents, background only:\n" + json.dumps(notes)
            else:
                prompt += "\n\nPast incidents: none"
            try:
                text = await asyncio.to_thread(ask, prompt, number("ANALYST_MAX_TOKENS", 400))
                data = read_json(text)
            except Exception as e:
                print(f"[analyst] model call failed, using fallback: {e}")
                data = None
            reply = fix_reply(batch, data)
            if reply["results"] and all(item["cause"] == "Not assessed." for item in reply["results"]):
                print("[analyst] model reply had no usable causes, whole batch left unassessed")
            if reply["results"]:
                hand_off({
                    "batch_id": reply["batch_id"],
                    "watcher": batch.get("watcher", ""),
                    "incidents": incidents_for(batch, reply, grouped),
                })

        text = json.dumps(reply)
        yield Event(author=self.name, content=types.Content(role="model", parts=[types.Part(text=text)]))


analyst = Analyst(name="analyst", description="Reads suspicious log blocks and rates severity and cause")
a2a_app = to_a2a(analyst, host=HOST, port=PORT)
