# sender.py - sends a batch to the Analyst agent over A2A and reads the reply
# Samuel Israel. First draft written with Claude (Anthropic), checked and run by me.
# Prompt: "Help me send a JSON batch to the Analyst agent over A2A and read back the JSON reply in our agreed format."

import asyncio
import json

from a2a.client import create_client
from a2a.helpers import new_text_message, get_stream_response_text
from a2a.types import SendMessageRequest, Role


class Analyst:
    def __init__(self, url, wait=120):
        self.url = url
        self.wait = wait
        self.loop = asyncio.new_event_loop()
        self.client = None

    def send(self, batch):
        try:
            return self.loop.run_until_complete(asyncio.wait_for(self._send(batch), self.wait))
        except Exception:
            self.client = None
            raise

    async def _send(self, batch):
        if self.client is None:
            self.client = await create_client(self.url)
        msg = new_text_message(json.dumps(batch), role=Role.ROLE_USER)
        answer = ""
        async for resp in self.client.send_message(SendMessageRequest(message=msg)):
            text = get_stream_response_text(resp)
            if text.strip():
                answer = text
        return read_reply(answer)

    def close(self):
        if self.client is not None:
            try:
                self.loop.run_until_complete(self.client.close())
            except Exception:
                pass
        self.loop.close()


def read_reply(text):
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        return []
    try:
        data = json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return []
    results = data.get("results", [])
    return [r for r in results if isinstance(r, dict) and r.get("block_id")]