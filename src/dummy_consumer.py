import asyncio
import websockets

async def handler(ws):
    print("✅ consumer connected")
    async for msg in ws:
        print("📩 received:", msg)

async def main():
    async with websockets.serve(handler, "localhost", 8002):
        print("✅ dummy consumer running on ws://localhost:8002")
        await asyncio.Future()

asyncio.run(main())
