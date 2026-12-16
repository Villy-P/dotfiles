import asyncio
import json
import os
from pathlib import Path

from aiohttp import WSMsgType, web

BIND_IP = os.environ.get("SWITCH_BRIDGE_IP", "100.72.60.102")
BIND_PORT = int(os.environ.get("SWITCH_BRIDGE_PORT", "8787"))
SWITCH_IP = os.environ.get("SWITCH_IP", "10.77.19.2")
SWITCH_PORT = int(os.environ.get("SWITCH_PORT", "6000"))
PAGE = Path(__file__).with_name("index.html")
ALLOWED_ORIGINS = {
    "https://pavilionlab.tailc8658b.ts.net:8477",
    "https://pavilionlab.tailc8658b.ts.net:8475",
    f"http://127.0.0.1:{BIND_PORT}",
    f"http://localhost:{BIND_PORT}",
}
BUTTONS = frozenset(
    "A B X Y L R ZL ZR PLUS MINUS LSTICK RSTICK "
    "DUP DDOWN DLEFT DRIGHT HOME CAPTURE".split()
)
NEUTRAL = (frozenset(), (0, 0, 0, 0))
INPUT_TIMEOUT = 1.25
HTTP_OWNER = object()
MAX_STATE_BYTES = 512


def parse_state(data):
    buttons, axes = data["buttons"], data["axes"]
    if not isinstance(buttons, list) or len(buttons) > len(BUTTONS):
        raise ValueError("Invalid buttons")
    if any(not isinstance(button, str) or button not in BUTTONS for button in buttons):
        raise ValueError("Invalid button")
    if not isinstance(axes, list) or len(axes) != 4:
        raise ValueError("Invalid sticks")
    if any(type(value) is not int or not -32767 <= value <= 32767 for value in axes):
        raise ValueError("Invalid stick value")
    return frozenset(buttons), tuple(axes)


def commands_for(previous, requested):
    old_buttons, old_axes = previous
    buttons, axes = requested
    commands = [f"release {button}" for button in sorted(old_buttons - buttons)]
    commands.extend(f"press {button}" for button in sorted(buttons - old_buttons))
    for stick, index in (("LEFT", 0), ("RIGHT", 2)):
        if axes[index:index + 2] != old_axes[index:index + 2]:
            commands.append(f"setStick {stick} {axes[index]} {axes[index + 1]}")
    return commands


class Controller:
    def __init__(self):
        self.lock = asyncio.Lock()
        self.owner = None
        self.reader = None
        self.writer = None
        self.state = NEUTRAL
        self.deadline = 0.0
        self.reset_pending = False

    async def send(self, commands):
        if not commands:
            return
        self.writer.write(("\r\n".join(commands) + "\r\n").encode("ascii"))
        await asyncio.wait_for(self.writer.drain(), 0.6)

    async def connect_locked(self):
        self.reader, self.writer = await asyncio.wait_for(
            asyncio.open_connection(SWITCH_IP, SWITCH_PORT), 0.8
        )
        commands = ["configure echoCommands 0", "configure mainLoopSleepTime 10"]
        if self.reset_pending:
            commands.extend(f"release {button}" for button in sorted(BUTTONS))
            commands.extend(("setStick LEFT 0 0", "setStick RIGHT 0 0"))
        await self.send(commands)
        self.reset_pending = False

    def disconnect_locked(self):
        if self.writer is not None:
            self.writer.close()
        self.reader = self.writer = None
        self.owner = None
        self.state = NEUTRAL
        self.deadline = 0.0

    async def apply(self, owner, state):
        async with self.lock:
            if self.owner not in (None, owner):
                return "busy"
            self.owner = owner
            self.deadline = asyncio.get_running_loop().time() + INPUT_TIMEOUT
            try:
                if self.reader is not None and self.reader.at_eof():
                    raise ConnectionError("Switch closed the controller socket")
                if self.writer is None:
                    await self.connect_locked()
                await self.send(commands_for(self.state, state))
            except (OSError, TimeoutError):
                self.reset_pending |= self.writer is not None
                self.disconnect_locked()
                return "unreachable"

            self.state = state
            return "ready"

    async def release_locked(self):
        try:
            if self.writer is not None:
                await self.send(commands_for(self.state, NEUTRAL))
        except (OSError, TimeoutError):
            self.reset_pending = True
        finally:
            self.disconnect_locked()

    async def release(self, owner):
        async with self.lock:
            if self.owner is owner:
                await self.release_locked()

    async def watchdog(self):
        while True:
            await asyncio.sleep(0.1)
            async with self.lock:
                if self.owner is not None and asyncio.get_running_loop().time() >= self.deadline:
                    await self.release_locked()


def valid_host(request):
    return request.host in {f"127.0.0.1:{BIND_PORT}", f"localhost:{BIND_PORT}"}


async def index(request):
    if not valid_host(request):
        raise web.HTTPForbidden()
    return web.FileResponse(PAGE, headers={"Cache-Control": "no-store"})


def reject_origin(request, require_origin=False):
    origin = request.headers.get("Origin")
    return (origin is not None or require_origin) and origin not in ALLOWED_ORIGINS


async def post_state(request):
    if (
        not valid_host(request)
        or reject_origin(request)
        or request.headers.get("X-Switch-Remote") != "1"
    ):
        raise web.HTTPForbidden()
    if request.content_type != "application/json":
        raise web.HTTPBadRequest(text="Expected JSON")
    try:
        state = parse_state(await request.json())
    except (KeyError, TypeError, ValueError):
        raise web.HTTPBadRequest(text="Invalid controller state") from None
    result = await request.app[CONTROLLER].apply(HTTP_OWNER, state)
    if result == "busy":
        raise web.HTTPConflict(text="Controller is active in another browser.")
    if result == "unreachable":
        raise web.HTTPServiceUnavailable(text="Switch unreachable")
    return web.Response(status=204)


async def controller_socket(request):
    if not valid_host(request) or reject_origin(request, require_origin=True):
        raise web.HTTPForbidden()
    ws = web.WebSocketResponse(
        max_msg_size=MAX_STATE_BYTES, receive_timeout=INPUT_TIMEOUT, compress=False
    )
    await ws.prepare(request)
    controller = request.app[CONTROLLER]
    try:
        result = await controller.apply(ws, NEUTRAL)
        await ws.send_json({"status": result})
        if result != "ready":
            return ws

        async for message in ws:
            if message.type != WSMsgType.TEXT:
                break
            try:
                state = parse_state(json.loads(message.data))
            except (KeyError, TypeError, ValueError):
                await ws.close(code=1003, message=b"Invalid controller state")
                break
            result = await controller.apply(ws, state)
            if result != "ready":
                await ws.send_json({"status": result})
                break
    except (OSError, TimeoutError):
        pass
    finally:
        await controller.release(ws)
        await ws.close()
    return ws


CONTROLLER = web.AppKey("controller", Controller)


async def lifecycle(application):
    controller = application[CONTROLLER]
    task = asyncio.create_task(controller.watchdog())
    yield
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    async with controller.lock:
        await controller.release_locked()


def make_app():
    app = web.Application(client_max_size=MAX_STATE_BYTES)
    app[CONTROLLER] = Controller()
    app.cleanup_ctx.append(lifecycle)
    app.add_routes((
        web.get("/", index),
        web.post("/state", post_state),
        web.get("/socket", controller_socket),
    ))
    return app


if __name__ == "__main__":
    web.run_app(make_app(), host=BIND_IP, port=BIND_PORT, access_log=None,
                shutdown_timeout=3)
