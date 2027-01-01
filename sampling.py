"""Listen to per-job progress without relying on the transport for rendering."""
import asyncio
import json
import threading
import uuid
from contextlib import contextmanager


def describe(packet, prompt, graph):
    data = packet.get("data", {})
    if packet.get("type") != "progress" or data.get("prompt_id") != prompt:
        return None
    node = str(data.get("node"))
    if graph.get(node, {}).get("class_type") != "KSampler":
        return None
    value, total = int(data["value"]), int(data["max"])
    if total < 1 or not 0 <= value <= total:
        return None
    phase = {"7": "基础绘制", "13": "高清细化"}.get(node, "局部重绘")
    return f"{phase}  ·  采样 {value}/{total} 步  ·  {value*100//total}%"


@contextmanager
def monitor(address, graph, report):
    client = uuid.uuid4().hex
    ready = threading.Event()
    stop = threading.Event()
    submitted = {}

    async def listen():
        import aiohttp
        async with aiohttp.ClientSession() as session:
            url = address.replace("https://","wss://",1).replace("http://","ws://",1) + "/ws?clientId=" + client
            async with session.ws_connect(url, timeout=3) as socket:
                ready.set()
                while not stop.is_set():
                    try:
                        msg = await socket.receive(timeout=.4)
                    except asyncio.TimeoutError:
                        continue
                    if msg.type in (aiohttp.WSMsgType.CLOSED,aiohttp.WSMsgType.CLOSE,aiohttp.WSMsgType.ERROR):
                        break
                    if msg.type == aiohttp.WSMsgType.TEXT and submitted.get("prompt_id"):
                        text = describe(json.loads(msg.data),submitted["prompt_id"],graph)
                        if text and not stop.is_set():
                            report(text)

    def worker():
        try:
            asyncio.run(listen())
        except Exception:
            # The regular history request is authoritative, even without push updates.
            pass
        finally:
            ready.set()
    thread = threading.Thread(target=worker,daemon=True)
    thread.start()
    ready.wait(2)
    try:
        yield client, submitted
    finally:
        stop.set()
        thread.join(.6)
