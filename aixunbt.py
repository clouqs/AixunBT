"""Reference client for the AiXun ES-02 fume extractor over Bluetooth LE.

Protocol: PROTOCOL.md. Needs Python 3.9+ and bleak (pip install bleak).

    python aixunbt.py status               read the state
    python aixunbt.py watch [SECONDS]      print state changes (default 30 s)
    python aixunbt.py on | off
    python aixunbt.py speed 0..100         switch on and set the fan
    python aixunbt.py light 0 | 1 | 2      two colours, 2 = off (switches the unit on)
    python aixunbt.py brightness 0..100    needs light 0 or 1 (switches the unit on)
    python aixunbt.py pair                 then press the light button briefly while its LED blinks
"""
import argparse
import asyncio
import time

EE01 = "0000ee01-0000-1000-8000-00805f9b34fb"  # status: read
EE02 = "0000ee02-0000-1000-8000-00805f9b34fb"  # hello and commands: write

# The extractor remembers five names and a sixth one corrupts its settings: choose a name and keep it.
CLIENT_NAME = "AIXUNBT"

# While attached to an AiXun station the extractor forwards these instead of executing them.
FORWARDED = ("on", "off", "brightness")


def hello(name=CLIENT_NAME):
    """First write after every connection."""
    raw = name.encode("ascii")
    if not 1 <= len(raw) <= 31:
        raise ValueError("the name must be 1 to 31 ASCII characters")  # the firmware does not check
    return bytes([0x31, len(raw)]) + raw + b"\x30\x01\x01"


def command(action, value=0):
    """Bytes to write to EE02 for an action."""
    limit = {"speed": 100, "brightness": 100, "light": 2}.get(action, 0)
    if not 0 <= value <= limit:
        raise ValueError(f"{action}: value must be 0 to {limit}")
    return {
        "on": b"\x36\x01\x01",
        "off": b"\x40\x01\x37",
        "speed": bytes([0x3D, 1, value]),
        "light": bytes([0x10, 2, 0x5C + value, 0]),
        "brightness": bytes([0x3C, 3, value, 0, 0]),
    }[action]


def decode(data):
    """Decode a read of EE01. Returns None if it is not the status of an extractor."""
    state, i = {}, 0
    while i + 2 <= len(data):
        tag, size = data[i], data[i + 1]
        value = data[i + 2:i + 2 + size]  # may be shorter than declared, see PROTOCOL.md section 5
        if tag == 0x30 and value:
            state["paired"] = value[0] == 2
        elif tag == 0x39 and len(value) >= 13 and value[0] == 4 and "on" not in state:
            state.update(
                on=bool(value[1]),
                speed=value[2],
                attached=bool(value[3]),
                light=value[5],
                brightness=value[6],
                filter_hours=value[9] * 256 + value[10] + value[8] / 60 + value[7] / 3600,
                filter_life=value[11] * 256 + value[12],
            )
        i += 2 + size
    return state if "paired" in state and "on" in state else None


def describe(state):
    if state is None:
        return "unrecognised status"
    light = "off" if state["light"] == 2 else f"colour {state['light']} at {state['brightness']}%"
    return (
        f"{'ON' if state['on'] else 'off'}, fan {state['speed']}%, light {light}, "
        f"filter {state['filter_hours']:.1f}/{state['filter_life']} h, "
        f"{'paired' if state['paired'] else 'not paired'}"
        + (", attached to an AiXun station" if state["attached"] else "")
    )


async def read(client):
    return decode(bytes(await client.read_gatt_char(EE01)))


async def watch(client, seconds):
    last, end = None, time.monotonic() + seconds
    while time.monotonic() < end:
        state = await read(client)
        key = state and {k: v for k, v in state.items() if k != "filter_hours"}
        if key != last:
            print(time.strftime("%H:%M:%S"), describe(state), flush=True)
            last = key
        await asyncio.sleep(0.3)


async def pair(client):
    if (await read(client) or {}).get("paired"):
        print("already paired")
        return
    print("Press the light button briefly while its LED blinks (20 s).", flush=True)
    end = time.monotonic() + 24
    while time.monotonic() < end:
        await asyncio.sleep(0.4)
        if (await read(client) or {}).get("paired"):
            print("paired")
            return
    raise SystemExit("no confirmation received")


async def run(action, value):
    from bleak import BleakClient, BleakScanner  # imported here so the packet functions work without bleak

    # The name is only in the scan response, so this must be an active scan (bleak's default).
    device = await BleakScanner.find_device_by_filter(
        lambda d, a: (a.local_name or d.name or "").startswith("TES02_"), timeout=12)
    if device is None:
        raise SystemExit("ES-02 not found: is it powered, and is something else already connected to it?")

    # Without address_type, Windows connects but never discovers the services. Ignored on other systems.
    async with BleakClient(device, timeout=15, winrt={"address_type": "random"}) as client:
        if action == "watch":
            return await watch(client, value)
        state = await read(client)
        print(describe(state))
        if action == "status":
            return
        if state and state["attached"] and action in FORWARDED:
            raise SystemExit("attached to an AiXun station: it would forward this command to it")

        await client.write_gatt_char(EE02, hello(), response=True)
        if action == "pair":
            return await pair(client)
        await client.write_gatt_char(EE02, command(action, value), response=True)

        # The extractor never reports errors: reading the state back is the only check.
        await asyncio.sleep(0.4)
        state = await read(client)
        print("->", describe(state))
        field, expected = {"on": ("on", True), "off": ("on", False)}.get(action, (action, value))
        if state is None or state[field] != expected:
            raise SystemExit(f"the extractor did not apply it: expected {field} = {expected}")


def up_to(top):
    def number(text):
        value = int(text)
        if not 0 <= value <= top:
            raise argparse.ArgumentTypeError(f"must be 0 to {top}")
        return value
    return number


def main():
    parser = argparse.ArgumentParser(description="Control an AiXun ES-02 fume extractor over Bluetooth LE.")
    sub = parser.add_subparsers(dest="action", required=True)
    for name, text in (("status", "read the state"), ("on", "switch on"), ("off", "switch off"),
                       ("pair", "store this client on the extractor")):
        sub.add_parser(name, help=text)
    sub.add_parser("watch", help="print state changes").add_argument("value", type=float, nargs="?", default=30)
    for name, top, text in (("speed", 100, "switch on and set the fan, %%"),
                            ("brightness", 100, "light brightness, %%; needs light 0 or 1"),
                            ("light", 2, "0 and 1 are the two colours, 2 is off")):
        sub.add_parser(name, help=text).add_argument("value", type=up_to(top), metavar=f"0-{top}")
    args = parser.parse_args()
    asyncio.run(run(args.action, getattr(args, "value", 0)))


if __name__ == "__main__":
    main()
