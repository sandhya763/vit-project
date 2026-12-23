"""Print live events.  python -m scripts.ws_listener [ws://127.0.0.1:8000/ws/events]"""

import asyncio
import sys

from websockets.asyncio.client import connect


async def main(url: str) -> None:
    async with connect(url) as socket:
        async for message in socket:
            print(message, flush=True)


if __name__ == "__main__":
    try:
        asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "ws://127.0.0.1:8000/ws/events"))
    except KeyboardInterrupt:
        pass
