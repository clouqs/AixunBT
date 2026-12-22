# Firmware notes

For anyone who wants to check the documents or carry on from here. AiXun's firmware is not included in this repository: it is their copyright. The [AiXun Updates](https://aixun-updates.github.io/) archive collects the images and their changelogs. The hashes below identify the exact files that were analysed; the dates are the build dates stored inside them.

## Images

| Image | Built | Changelog, in short | SHA-256 |
|---|---|---|---|
| ES02 1.00 | 2024-06-18 | first release | `29cfe93e21df9708ed6954e8bb41405c6d9a3a3bbd5c8a97d46f3404a8634c85` |
| ES02 1.01 | 2024-11-14 | BS08 voice control | `27b7ce4b621547c274819ce98bba772440bae5b0f5abcb28b72f69edcd564abf` |
| ES02 1.02 | 2025-01-07 | link with the stations | `60b7a1409fba7dcbc555828478979270f38d9a70b17b31959d8af7419e555bbb` |
| ES02 1.03 | 2026-02-27 | HT series stations | `081181d8cbba77f7f747f4fa3bd9caa4af8f95997a3c13d8e0fd20782112a85b` |
| ES02 1.04 | 2026-04-10 | mute by holding the knob, one brightness per light colour | `00bb8a9234dcc9cbb1a30b374f6cb965d7c12c6fd7fc714da361fb641a454d00` |
| ES02 1.05 | 2026-06-10 | filter reminder and reset | `bff609acf9f5d3a929dc70760af015e491d2baa7919f4a4020528d16ef40ccc7` |
| ES02 1.06 | 2026-10-28 | one-to-one binding with a station | `7fa7d968a65bb4b87d18c7013ed608836139e6d1785408a8bcca19a59689d49c` |
| BS08 1.01 | 2024-11-14 | remote control | `7ae210400f392e37c1e686b6bff29d855e8a771deddcc476110a349cd103ae26` |
| T420DS 1.05 | | soldering station | `78e4308213072db360228db4ee61bdfe198158b915c6598d80b99f9cfd5a34e8` |

## Layout

The images are not encrypted. Each starts with a 0x100-byte header, followed by the code:

| Offset | Content |
|---:|---|
| 0x00 | `AIXUN` |
| 0x20 | product name |
| 0x40 | version, not always updated: ES02 1.01 says `1.00` |
| 0x60 | size and checksum fields, not studied |
| 0x100 | code, starting with the vector table |

| | ES02 and BS08 | T420DS |
|---|---|---|
| Chip | Freqchip FR8000 (Bluetooth SoC, Cortex-M) | Cortex-M microcontroller, with a separate BW16 radio module |
| Load address of offset 0x100 | `0x10000000` | `0x0800B000` |
| RAM | `0x11000000` | `0x20000000` |
| Instruction set | Thumb-2, little-endian | Thumb-2, little-endian |

The `5F` record of the station link is not handled in the T420DS image. It is presumably consumed by the radio module, whose firmware was not analysed.

## Where things are

| ES02 function | 1.01 | 1.02 | 1.03 | 1.04 | 1.05 | 1.06 |
|---|---|---|---|---|---|---|
| Remote commands | `10003934` | `10003a98` | `10003ad8` | `10003ba4` | `10003bdc` | `10003e00` |
| GATT server callback: hello, status | `1001b8f8` | `1001bac0` | `1001bb44` | `1001bf38` | `1001c1ec` | `1001ca10` |
| Power on/off | `10018318` | `100184ac` | `10018530` | `1001888c` | `10018abc` | `100192b0` |
| Set speed | `10018350` | `100184e4` | | | `10018afc` | `100192f0` |
| Set brightness | `100183a4` | `10018538` | `100185bc` | `10018920` | `10018b50` | `10019344` |
| Set light mode | | `1001859c` | | `1001899c` | `10018be0` | `100193d4` |
| Save settings | `1000377c` | `100037b4` | | | `100038f4` | `10003ae0` |
| Requests from the station (`42`) | absent | `10003838` | | | `10003978` | `10003b8c` |

| ES02 1.02 only | Address | | ES02 1.06 only | Address |
|---|---|---|---|---|
| Report to the station | `10002b70` | | Status builder | `1000bd94` |
| Station search | `10002df4` | | Notifications | `10003200` |
| Advertisement filter | `10016cac` | | Advertisement filter | `10017958` |
| Advertising data | `1001be2c` | | Binding mode | `1000ac14` |
| Hello to the station | `10004308` | | Binding timeout | `1000add0` |
| Station's answer | `10003984` | | | |
| Main button, knob button | `1000af70`, `1000b0f0` | | | |
| 100 ms tick: LEDs, saving, filter timer | `1000449c` | | | |

| T420DS 1.05 | Address | | BS08 1.01 | Address |
|---|---|---|---|---|
| Record dispatcher | `0800d374` | | Hello | `10028684` |
| Hello | `08017264` | | Send a command | `100286dc` |
| `EE01` composer | `08031e74` | | Knob | `10002ea8` |
| Record `39`, record `42` | `08031f34`, `08032040` | | Status parser | `10004558` |
| Set a request | `080373c8` | | Advertisement filter | `10004b58` |
| Compare, clear | `08037250`, `08037c04` | | | |
| Report parser | `080382ec` | | | |
| Working or at rest | `0803806c` | | | |

## Stored settings of the ES02

One flash sector at `0x7C000`, 0xDC bytes up to 1.02 and 0xE8 in 1.05. The layout below is that of 1.02. The firmware compares it with the copy in RAM every 100 ms (every second in 1.06) and, when anything differs, erases and rewrites the sector.

The filter timer is copied into this structure once a minute, so the sector is erased once a minute for as long as the timer runs. Flash of this kind typically lasts about 100 000 erase cycles, which would be some 70 days of uninterrupted running. That is an estimate: the flash was not identified.

| Offset | Content |
|---:|---|
| 0x00 | length and checksum |
| 0x08 | speed, 0–400 |
| 0x0A | brightness, 0–400 |
| 0x0C | light mode |
| 0x0E | front panel enabled |
| 0x10, 0x11, 0x12 | filter timer: seconds, minutes, hours (16 bits). At 0x12, 0x13, 0x14 in 1.05 and 1.06 |
| 0x14, 0x15 | fan output, light output |
| 0x16 | power, forced to 0 at start-up |
| 0x17 | number of stored client names |
| 0x18 | five client names of 32 bytes |
| 0xB8 | a station is stored |
| 0xB9 | station name |

This is why a sixth client name does damage: it lands on 0xB8.

## Method

1. Compare the images of all versions, and use the changelog to tell what each difference is for.
2. Decompile with Ghidra, then check every packet format in the disassembly. The decompiler drops some function arguments, and those mattered here.
3. Try the commands on a real extractor, reading the status after each one.
4. For the station link, decode both ends separately and compare them field by field.

## Open points

- Everything marked **code** in the documents, above all the station link, which nobody has yet captured on the air between a real ES-02 and a real station.
- The digital input reported at offset 8 of the extractor's report.
- The voice commands of the BS08: the ES-02 accepts codes `10 02 4C` to `5E`, but the code that sends them was not found in the BS08 image.
- ES03 and ES04 were not analysed. The ES03 firmware contains the names `TES03_` and `ES03_`, so it probably works in the same way.

Corrections and captures are welcome: please open an issue.
