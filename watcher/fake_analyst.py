# fake_analyst.py - a stand-in Analyst agent (ADK + A2A, no LLM) for testing
# Samuel Israel. First draft written with Claude (Anthropic), checked and run by me.
# Prompt: "Help me make a test Analyst with ADK and A2A that answers without an LLM, so I can test before the real agent is ready."

import json

from google.adk.agents import BaseAgent
from google.adk.events import Event
from google.genai import types
from google.adk.a2a.utils.agent_to_a2a import to_a2a


# a stand-in for the Analyst: same A2A setup, answers without an LLM
class FakeAnalyst(BaseAgent):
    async def _run_async_impl(self, ctx):
        batch = json.loads(ctx.user_content.parts[0].text)
        results = []
        for b in batch["blocks"]:
            results.append({"block_id": b["block_id"], "severity": "low", "cause": "test answer, no LLM used"})
        reply = json.dumps({"batch_id": batch["batch_id"], "results": results})
        yield Event(author=self.name, content=types.Content(role="model", parts=[types.Part(text=reply)]))


analyst = FakeAnalyst(name="fake_analyst", description="Test analyst that answers without an LLM")
a2a_app = to_a2a(analyst, port=8001)