# AixunBT

The Bluetooth LE protocol of the **AiXun ES-02** fume extractor, reverse engineered and documented, with a small Python client.

AiXun designed the extractor to be driven by its own stations and by its BS08 remote. With this protocol any PC, phone or microcontroller can switch it on and off, set the fan and the light, and read its state. No AiXun soldering station is needed.

## The protocol in one minute

1. Scan **actively** for a name that begins with `TES02_`, and connect. There is no PIN and no bonding.
2. Write the hello to characteristic `0xEE02`. This one introduces you as `AIXUNBT`:

   ```
   31 07 41 49 58 55 4E 42 54 30 01 01
   ```

3. Write commands to `0xEE02`, one per write:

   | Command | Bytes |
   |---|---|
   | On, at the last speed | `36 01 01` |
   | Off | `40 01 37` |
   | On, fan at 40 % | `3D 01 28` |
   | On, light colour 0 | `10 02 5C 00` |
   | On, light colour 1 | `10 02 5D 00` |
   | On, light off | `10 02 5E 00` |
   | On, brightness 80 % | `3C 03 50 00 00` |

4. Read characteristic `0xEE01` to see the result:

   ```
   30 01 01  39 0D 04  01 28 00 01 00 50  34 24 00 01  03 E8
                       │  │  │  │  │  │   │  │  └──┴── filter timer: hours
                       │  │  │  │  │  │   └──┴── seconds, minutes
                       │  │  │  │  │  └── brightness, %
                       │  │  │  │  └── light mode: 0, 1 = colours, 2 = off
                       │  │  │  └── light output enabled
                       │  │  └── attached to an AiXun station
                       │  └── fan speed, %
                       └── power
   ```

## Contents

| File | What it is |
|---|---|
| [PROTOCOL.md](PROTOCOL.md) | Complete reference for controlling an ES-02: advertising, GATT, hello, pairing, status, every command, quirks, differences between firmware 1.01 and 1.06 |
| [STATION-LINK.md](STATION-LINK.md) | How the extractor and an AiXun station find each other and what they exchange. Needed to emulate either of them |
| [FIRMWARE.md](FIRMWARE.md) | Hashes of the analysed images, load addresses, function table, settings layout, open points |
| [aixunbt.py](aixunbt.py) | Reference client, one file |

## The client

Needs Python 3.9 or newer and [bleak](https://github.com/hbldh/bleak).

```
pip install bleak
python aixunbt.py status
python aixunbt.py speed 40
python aixunbt.py off
```

```
> python aixunbt.py status
off, fan 10%, light colour 1 at 20%, filter 1.8/1000 h, not paired
```

The other actions are `on`, `light`, `brightness`, `watch` and `pair`. The functions that build and decode packets do not need Bluetooth, so they can be imported in other programs. `python -m unittest` checks them offline.

It has been run on Windows 11 with bleak 3.1. Linux and macOS should work but have not been tried.

## How far to trust this

| | Evidence |
|---|---|
| Advertising, GATT, hello, status, on, off, toggle, speed, light, brightness | **Tried on a real ES-02** with firmware 1.01 or 1.02 |
| Pairing, stepped brightness, most relative speed steps, firmware 1.03 to 1.06 | Read in the firmware, not tried |
| Link with AiXun stations | Read in the firmware of both ends, which agree. Partly seen live by FumeLink |

Each statement in the documents says which case it falls into.

## Before you use it

- Every command except "off" and the toggle **starts the unit**, even "light off".
- **Always use the same client name.** If you pair, the extractor remembers five names, and a sixth one overwrites other settings.
- There is no access control: anyone within range can operate the extractor.
- "Off" is standby. The red "dormancy" LED blinks and Bluetooth stays on. Up to firmware 1.04 the filter timer keeps counting too. Cut the power to switch the unit off completely.

## Credits

- [FumeLink](https://github.com/Hex4rts/aixun-fumelink) documented the station side first, live on a T420D.
- [AiXun Updates](https://aixun-updates.github.io/) archives AiXun's firmware and changelogs.

This is an independent project for interoperability, not affiliated with or endorsed by AiXun. Product names belong to their owners. No AiXun firmware or code is included. Use it at your own risk.

## License

[MIT](LICENSE). It covers the documents and the client in this repository, not AiXun's firmware.
