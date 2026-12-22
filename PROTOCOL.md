# Talking to the ES-02

Everything needed to control an AiXun ES-02 fume extractor from a phone, a PC or a microcontroller. No AiXun soldering station is involved. For the link between the extractor and a station, see [STATION-LINK.md](STATION-LINK.md).

Every claim carries its evidence:

- **live**: observed on a real ES-02 running firmware 1.01 or 1.02
- **code**: read in the firmware, not exercised on hardware

Unless a version is named, behaviour is that of 1.02. [Differences between versions](#9-differences-between-versions) are at the end. All bytes are hexadecimal.

## 1. Finding the extractor

The extractor is a connectable BLE peripheral.

| Packet | Bytes | Evidence |
|---|---|---|
| Advertisement | `02 01 06` · `03 02 EE 00` (flags, 16-bit service `0x00EE`) | live |
| Scan response | `13 09 "TES02_665544332211"` · `02 0A 00` (name, TX power 0 dBm) | live |

- **The name is only in the scan response.** A passive scan never sees it, so scan actively. (live)
- The name is `TES02_` plus the six address bytes in hexadecimal, last byte first. Address `11:22:33:44:55:66` gives `TES02_665544332211`. (live)
- Service `0x00EE` alone does not identify an extractor: AiXun stations advertise it too. (code)
- The address type is **random**. On Windows it must be declared explicitly, otherwise the connection opens but service discovery times out. (live)
- The advertising interval is set to 187.5 ms. (code)
- Only one central can be connected. While it is, the extractor stops advertising. It is visible again about 5 s after the disconnection. (live)

## 2. GATT

| Item | UUID | Properties | Use |
|---|---|---|---|
| Service | `0x00EE` | primary | |
| `EE01` | `0xEE01` | read, plus notify from 1.06 | status |
| `EE02` | `0xEE02` | write, write without response | hello and commands |

The UUIDs are 16-bit ones on the Bluetooth base, for example `0000ee01-0000-1000-8000-00805f9b34fb`.

No bonding or encryption is required. A Windows host negotiated an MTU of 247. (live)

## 3. Record format

Both characteristics carry a list of records:

```
[tag: 1 byte] [length: 1 byte] [value: length bytes]   repeated
```

## 4. Session

1. Connect.
2. Write the **hello** to `EE02`.
3. Write **commands** to `EE02`, one per write.
4. Read `EE01` to check the result. There is no other feedback: a refused or unknown command is silently ignored.

`EE01` can be read before the hello. Commands sent before the hello are ignored. (live)

### 4.1 Hello

```
31 <n> <name, n bytes>   30 01 01
```

With the name `AIXUNBT`: `31 07 41 49 58 55 4E 42 54 30 01 01`.

Until the session is open, each write is scanned like this (code):

```
for each record:
    tag 31:  copy n bytes, starting at offset 2 of the WRITE, into the name buffer
             if a stored name begins with the received name:
                 status = paired, session open, stop
             otherwise status = not paired
    tag 30 with value 01:
             session open, pairing LED blinks, stop
```

What follows from it:

- **`30 01 01` opens the session for a name the extractor does not know.** Commands then work immediately, with no confirmation on the device. (live)
- A known name opens the session on its own, without blinking. (code)
- The name record must be the first of the write, because the copy always starts at offset 2. (code)
- Keep the name within 31 bytes. The buffer is 32 bytes long and the length is not checked. (code)
- The buffer is not cleared between hellos. After a longer name, a shorter one keeps the tail of the previous one and is no longer recognised, until the unit is powered off. Always using the same name avoids it. (code)
- The session ends with the connection. Send the hello again after every reconnection. (code)

### 4.2 Pairing

Pairing is **optional**. It only spares the blinking at each connection; it does not unlock anything. (code)

1. After a hello with an unknown name, the indicator LED of light colour 0 blinks for 20 s.
2. A **short** press of the main button (the one that cycles the light, and that switches the unit on and off when held) stores the name.
3. The status changes from `30 01 01` to `30 01 02`.

There are **five** slots of 32 bytes, kept in flash. When they are full, a sixth name is written past the end, over the record of the AiXun station the extractor is bound to. No command to delete a stored name was found. Pick one name and keep it. (code)

## 5. Status: reading `EE01`

A real capture (unit off, 10 % speed, light colour 1 at 20 %):

```
30 01 01   39 0D 04  00 0A 00 00 01 14  34 24 00 01  03 E8
```

| Offset | Example | Meaning | Evidence |
|---:|---|---|---|
| 0–1 | `30 01` | link record | live |
| 2 | `01` | `01` not paired, `02` paired | live / code |
| 3 | `39` | state record | live |
| 4 | `0D` | length, see the warning below | live |
| 5 | `04` | device class: extractor (stations send `02`) | live |
| 6 | `00` | power: 0 off, 1 on | live |
| 7 | `0A` | fan speed, % | live |
| 8 | `00` | 1 while attached to an AiXun station | code |
| 9 | `00` | light output enabled: 0 with the light or the unit off | code |
| 10 | `01` | light mode: 0 and 1 are the two colours, 2 is off | live |
| 11 | `14` | brightness, % | live |
| 12 | `34` | filter timer, seconds | live |
| 13 | `24` | filter timer, minutes | live |
| 14–15 | `00 01` | filter timer, hours, big-endian | live |
| 16–17 | `03 E8` | filter life in hours, big-endian: 1000 | live |

**Do not trust the length at offset 4.** It is `0D` plus the length of the *stored* station name, even when the extractor is not attached and the name is not sent. The record can therefore be declared longer than the data. (code)

While attached to a station, the station's name follows at offset 18, then a raw copy of the station's own `39` record. (code)

## 6. Commands: writing `EE02`

Only the first record of each write is executed. (code)

| Bytes | Effect | Evidence |
|---|---|---|
| `36 01 01` | **on**, fan at the last speed | live |
| `40 01 37` | **off** | live |
| `35 01 01` | toggle on/off | live |
| `3D 01 NN` | on, fan at NN % (`00`–`64`) | live |
| `3F 01 dd` | on, fan speed changed by dd, see below | live for `0A`, `FB` |
| `10 02 5C 00` | on, light colour 0 | live |
| `10 02 5D 00` | on, light colour 1 | live |
| `10 02 5E 00` | on, light off | live |
| `37 01 01` | on, next light mode | live |
| `3C 03 NN 00 00` | on, brightness NN % | live |
| `10 02 XX 00`, XX = `4C`–`59` | on, brightness in steps, see below | code |

**Every command except "off" and the toggle switches the unit on**, including "light off".

### 6.1 Details

**`3D`: speed.** Values above 100 are ignored, except `9B`, which means 10 %. The length byte is only examined while attached to a station, so `3D 02 NN 00` works too: it is the form sent by AiXun's BS08 remote. On 1.01 the two-byte form is always passed on to the station, attached or not, so prefer `3D 01 NN`. (code)

**`3F`: relative speed.** The values below are recognised; any other one only switches the unit on. The result is capped at 100 %, and a running fan is never brought down to 0. (code; `0A` and `FB` live)

| dd | Change | Applied only if speed is |
|---|---|---|
| `01` `02` `05` `0A` | +1, +2, +5, +10 | any |
| `F6` | −10 | above 10 |
| `FF` | −1 | above 1 |
| `FB` | −5, **but +5 on 1.01 and 1.02** | above 5 |
| `FE` | −2, **but +2 on 1.01 and 1.02** | above 2 |

The last two are a firmware bug, fixed in 1.03. The absolute `3D` command avoids the problem.

**`3C`: brightness.** The length byte must be `03`; anything else is ignored. Values above 100 are treated as 100. With the light off (mode 2) the brightness does not change. (live, except the clamp: code)

**`10`: light and stepped brightness.** The length byte must be `02`. Like `3C`, the brightness codes do nothing to the light while it is off. The codes appear to be the phrase numbers of the BS08 voice remote. (code, except `5C`–`5E`: live)

| Code | Effect |
|---|---|
| `4C` | brightness 10 % |
| `4D`, `4E` | brightness 30 %, both of them, in every version |
| `4F` `50` `51` `52` `53` `54` `55` | brightness 40, 50, 60, 70, 80, 90, 100 % |
| `56` `57` `58` `59` | brightness +1, +2, +5, +10 |
| `5C` `5D` `5E` | light mode 0, 1, 2 |

**`37`: next light.** The order is 0 → 1 → 2 → 0 up to 1.03, and 0 → 2 → 1 → 0 from 1.04. To reach a given mode, use `10 02 5C`–`5E`. (the command is live, the order is code)

### 6.2 While attached to an AiXun station

The extractor then acts as a relay. `35`, `36`, `37`, `3C`, `3E`, `40` and the two-byte form of `3D` are **passed on to the station instead of being executed**. `10`, `3F` and `3D 01 NN` are still executed locally. Check offset 8 of the status. (code)

## 7. Behaviour to plan for

- **There is no access control.** Anyone in range can connect and send commands. (live)
- **"Off" is standby.** The red "dormancy" LED blinks and the radio stays on. The only way to switch the unit off completely is to remove power. (live)
- **It always starts off** when power is applied. (code)
- **On with speed 0 is a valid state**: powered, no airflow. After switching on, check offset 7. (live)
- **Do not stream commands.** Every change of speed, light, brightness or power is saved by erasing and rewriting one flash sector. (code)
- **The filter timer** also runs in standby up to 1.04, so its "1000 h" are hours of power supply, not of extraction (live on 1.01/1.02, code on the others). From 1.05 it only runs with the fan enabled. (code)
- **Cut the power when the unit is not in use.** While the filter timer runs, it is saved once a minute, by erasing and rewriting that same flash sector. Up to 1.04 this goes on in standby too. (code)

## 8. Complete example

```
scan actively for a name starting with TES02_
connect                                                    random address
write EE02   31 07 41 49 58 55 4E 42 54 30 01 01           hello as "AIXUNBT"
write EE02   3D 01 28                                      on, 40 %
read  EE01   byte 6 = 01, byte 7 = 28                      done
write EE02   40 01 37                                      off
read  EE01   byte 6 = 00
disconnect
```

[aixunbt.py](aixunbt.py) does exactly this.

## 9. Differences between versions

All from code, except where the sections above say live. The hello, the pairing and the first 18 status bytes are the same from 1.01 to 1.06, and so are the commands, apart from this:

| | 1.01 | 1.02 | 1.03 | 1.04 | 1.05 | 1.06 |
|---|---|---|---|---|---|---|
| `3F` with `FB` or `FE` | adds | adds | subtracts | subtracts | subtracts | subtracts |
| `3D 02 NN 00`, not attached | sent to the station | sets speed | sets speed | sets speed | sets speed | sets speed |
| Light order of `37` | 0, 1, 2 | 0, 1, 2 | 0, 1, 2 | 0, 2, 1 | 0, 2, 1 | 0, 2, 1 |
| Filter timer in standby | runs | runs | runs | runs | stops | stops |
| Obeys an AiXun station | no | yes | yes | yes | yes | yes |
| `EE01` notifications | no | no | no | no | no | yes |

From 1.03 the firmware also decodes `10 02 5F 00` as "brightness −10", but a range check a few instructions later discards it, so it has no effect.

Version 1.00 already has the same service and characteristics, but they still hold placeholder texts (`CHAR1_VALUE`, `CHAR2_VALUE`). Remote control starts with 1.01.

**Notifications in 1.06.** Enable them through the usual `0x2902` descriptor. The payload is the same as a read, cut to the MTU minus 3 and to 128 bytes. The extractor checks its state every 100 ms: it notifies at once if power, speed, attachment, light or brightness changed, and otherwise once a second. The length at offset 4 is correct in this version, and covers the station data when attached.
