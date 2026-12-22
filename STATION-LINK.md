# How the ES-02 and an AiXun station talk to each other

This is what happens when an AiXun soldering station starts the extractor by itself. You do not need any of it to control an ES-02: see [PROTOCOL.md](PROTOCOL.md) for that.

**Evidence.** None of this was observed on the air for this document, because no AiXun station was available. It was read in the firmware of *both* ends, extractor 1.02 and station T420DS 1.05, and the two agree byte by byte. The items marked **(F)** were also seen live on a T420D by the [FumeLink](https://github.com/Hex4rts/aixun-fumelink) project. All bytes are hexadecimal.

## 1. Roles

The roles are reversed compared with a phone or a PC: here the **extractor is the central** and the **station is the peripheral**.

| | Station | Extractor |
|---|---|---|
| Role | GATT server | GATT client |
| Name | `T420D_` plus one byte, for example **(F)** | `ES02_` + 12 hex digits, inside the hello |
| Service | `0x00EE`: `EE01` status, `EE02` commands **(F)** | none in this role |

The extractor plays both roles at once. It can be attached to a station and still accept one remote control as a peripheral.

## 2. Finding the station

While it is not attached, the extractor keeps scanning. It considers an advertisement only if:

- the RSSI is between −79 and −11 dBm;
- the payload is 15 to 127 bytes long;
- the name starts at offset 9, that is after the flags (3 bytes) and one 16-bit UUID (4 bytes);
- the name begins with `T`, or from 1.03 also contains `HT`;
- the name contains an underscore;
- the station did not refuse this extractor earlier. The list of refusals lives in RAM, and because of a bug only the last entry is compared.

Then, in 1.02:

1. If a station is stored, it waits 4 s for that name and connects as soon as it appears.
2. Otherwise it collects up to four candidates for 4 s, and repeats until there is at least one.
3. It connects to the last station used, if present, or to the strongest signal. Because of a bug, with two or more candidates the first one found is never chosen on signal strength.

It asks for a connection interval of 37.5 ms, no latency and a 3 s supervision timeout.

**In 1.06** this changes to one-to-one binding. The extractor only looks for the stored station, and does not search at all if there is none. To bind a new one, hold the knob while applying power until the two light LEDs alternate. That mode lasts at most 3 minutes.

## 3. Joining

The extractor writes to the station's `EE02`:

```
31 11 "ES02_665544332211"   30 01 01
```

It then polls `EE01` and looks at the first record **(F)**:

| Record | Meaning | Extractor's reaction |
|---|---|---|
| `30 01 01` | the station is asking its user | keep polling, give up after 50 reads |
| `30 01 02` | accepted | subscribe, and store the station's name |
| `30 01 03` | refused | disconnect and search for another station |

A name the station already knows is accepted at once. The T420DS accepts names beginning with `ES02`, `BS08` or `LOCK`.

To subscribe, the extractor writes `5F 01 42`, which means "send me record `42`" **(F)**.

## 4. What the station publishes

Once the extractor has joined, the station's `EE01` holds two records. The station refreshes them when record `42` changes, and in any case about every 200 ms. The extractor reads them every 400 ms. According to AiXun's changelog, the radio module firmware BW16 1.08 adds notifications to this characteristic for the new ES-02.

### 4.1 Record `39`: the irons **(F)**

```
39 0E 02 <ch>   <flag> <temp lo> <temp hi> <set lo> <set hi> <power>   (once per channel, 2 channels)
```

| Field | Meaning |
|---|---|
| `02` | device class: soldering station (the extractor uses `04`) |
| `ch` | channel information, not identified further |
| `flag` | `01` standby, `02` working, `00` no handle (all six bytes are then 0) |
| `temp`, `set` | actual and set temperature, little-endian |
| `power` | output power, % |

The extractor does not act on it. It keeps a copy and republishes it in its own `EE01`, for the benefit of a remote connected to the extractor.

### 4.2 Record `42`: requests for the extractor

```
42 17 04 <mask> 00 <v0> <v1> … <v19>
```

Each bit set in `mask` asks the extractor to apply the value of the same index. The extractor goes through bits 0 to 6 in this order:

| Bit | Value | Effect on the extractor |
|---:|---|---|
| 0 | 0 / 1 | front panel: with 0 the LEDs go dark and the buttons lose part of their functions |
| 1 | 0 / 1 | fan output |
| 2 | 0–100 | fan speed, % |
| 3 | 0 / 1 | light output |
| 4 | 0 / 1 / 2 | light mode |
| 5 | 0–100 | brightness, % |
| 6 | 0 / 1 | **power** |

With the extractor off, bits 2, 4 and 5 only switch it on. The value is applied the next time the request is read.

## 5. What the extractor reports back

Every 400 ms the extractor writes its own state to the station's `EE02`. From 1.06 it writes only when something changed, or after 2 s.

```
42 15  45 53 30 32 00  <panel> <in> <speed> <fan> <light> <mode> <bright>  <sec> <min> <hh hl>  03 E8  <knob> <power> <key>
```

| Offset | Field | Compared by the station with |
|---:|---|---|
| 2–5 | `ES02` in ASCII | |
| 6 | 0 | |
| 7 | front panel enabled | bit 0 |
| 8 | a debounced digital input, not identified (1.06 only counts filter time while it is 1) | |
| 9 | fan speed, % | bit 2 |
| 10 | fan output | bit 1 |
| 11 | light output | bit 3 |
| 12 | light mode | bit 4 |
| 13 | brightness, % | bit 5 |
| 14, 15 | filter timer, seconds and minutes | |
| 16–17 | filter timer, hours, big-endian | |
| 18–19 | filter life, hours, big-endian: 1000 | |
| 20 | 1 if the knob was turned, or pressed to switch between fan and brightness, since the last report | |
| 21 | power | bit 6 |
| 22 | 1 if any control was used while the input at offset 8 was 0 (the T420DS 1.05 does not read it) | |

## 6. A request stays up until it is confirmed

This is the part that is easy to misread. The mask does **not** describe the state the extractor should be in. It lists the requests **still waiting for confirmation**.

```mermaid
sequenceDiagram
    participant S as Station
    participant E as ES-02
    Note over S: iron lifted
    S->>S: v6 = 1, set mask bit 6
    E->>S: read EE01
    S-->>E: record 42 with mask 40, v6 = 1
    E->>E: power on
    E->>S: write EE02: report with power = 1
    S->>S: reported = requested, clear bit 6
    Note over S: iron back in the stand
    S->>S: v6 = 0, set mask bit 6
    E->>S: read EE01
    S-->>E: record 42 with mask 40, v6 = 0
    E->>E: power off
    E->>S: write EE02: report with power = 0
    S->>S: clear bit 6
```

Roughly every 200 ms the station compares each requested value with the reported one, and clears the bits that match.

**If you emulate an extractor and never write the report of section 5**, the station believes it is always off. Bit 6 then stays set for as long as an iron is out of its stand, and disappears when it is put back, because "off" is confirmed at once. Bit 0 stays set forever. This is exactly the `41` / `01` pattern that FumeLink observed. It is a handy on/off signal, but only for an emulator that does not report. An emulator that does report must read `v6` whenever bit 6 is set, and otherwise keep its state.

The T420DS requests power on when any iron is working and power off when all of them are at rest, as long as the matching option is enabled in its settings.

Using a control on the extractor counts as well: a short press, or turning the knob, switches it on at the next report. Holding the main button switches it off.

## 7. The extractor as a relay

A remote connected to an attached extractor sees the station's data and can command it:

- `EE01` of the extractor also carries the station's name and its `39` record.
- Writes beginning with `35`, `36`, `37`, `3C`, `3E`, `40`, or `3D` with length `02`, are forwarded unchanged to the station.

That is why the same tag has two meanings, depending on who executes it:

| Bytes | Extractor | Station (T420DS 1.05) |
|---|---|---|
| `3C` | `3C 03 NN …`: brightness | `3C 02 LL HH`: set temperature of channel 1 |
| `3D` | `3D 01 NN`: fan speed | `3D 02 LL HH`: set temperature of channel 2 |
| `40 01 ID` | only `37`: off | numbered actions from `00` to `4B` |

## 8. The BS08 remote

AiXun's BS08 is a central too. What follows comes from its firmware 1.01.

- It looks for names that begin with `T`, `H` or `P` and contain an underscore. That covers stations and extractors; `TES02` at the beginning marks an extractor.
- It says hello as `BS08_` + 12 hex digits.
- It decodes the extractor's status at the same offsets given in [PROTOCOL.md](PROTOCOL.md#5-status-reading-ee01): power, speed, attached, light mode, brightness.
- If the extractor is not attached to a station, turning the knob sends:

```
3C 03 NN 00      brightness NN %, in steps of 10
3D 02 NN 00      fan speed NN %, in steps of 10
```

The first one declares three bytes of value and carries two. The extractor does not mind, because it only reads the first.
