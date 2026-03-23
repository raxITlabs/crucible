"""Async Channel for agent-platform communication.

Adapted from the OASIS project (Apache 2.0 license).
Original: https://github.com/camel-ai/oasis
"""

import asyncio
import uuid


class AsyncSafeDict:
    """Thread/task-safe dictionary backed by an asyncio lock."""

    def __init__(self):
        self.dict = {}
        self.lock = asyncio.Lock()

    async def put(self, key, value):
        async with self.lock:
            self.dict[key] = value

    async def get(self, key, default=None):
        async with self.lock:
            return self.dict.get(key, default)

    async def pop(self, key, default=None):
        async with self.lock:
            return self.dict.pop(key, default)

    async def keys(self):
        async with self.lock:
            return list(self.dict.keys())


class Channel:
    """Async message channel between agents and a platform.

    Messages flow in two directions:
    - Agents write actions into ``receive_queue`` via :meth:`write_to_receive_queue`.
    - The platform reads from ``receive_queue`` via :meth:`receive_from`.
    - The platform writes results into ``send_dict`` via :meth:`send_to`.
    - Agents poll ``send_dict`` for their response via :meth:`read_from_send_queue`.
    """

    def __init__(self):
        self.receive_queue = asyncio.Queue()
        self.send_dict = AsyncSafeDict()

    async def receive_from(self):
        """Block until a message is available on the receive queue."""
        message = await self.receive_queue.get()
        return message

    async def send_to(self, message):
        """Place a response into the send dict keyed by message_id."""
        message_id = message[0]
        await self.send_dict.put(message_id, message)

    async def write_to_receive_queue(self, action_info):
        """Enqueue an action and return a unique message_id."""
        message_id = str(uuid.uuid4())
        await self.receive_queue.put((message_id, action_info))
        return message_id

    async def read_from_send_queue(self, message_id):
        """Poll until the response for *message_id* is available."""
        while True:
            if message_id in await self.send_dict.keys():
                message = await self.send_dict.pop(message_id, None)
                if message:
                    return message
            await asyncio.sleep(0.1)
