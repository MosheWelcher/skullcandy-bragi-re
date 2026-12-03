# Skullcandy Crusher ANC 2: reverse-engineered control protocol

Notes and small tools for controlling a **Skullcandy Crusher ANC 2** from a PC, without the
Skullcandy phone app: remap buttons, read and adjust ANC gain, query device info.

As far as I know this is the first public write-up of this protocol. It was worked out by
static analysis of the Android **Skullcandy App** (`app.skullcandy`, v5.0.7) and then
**verified against a real headset** (firmware 5.0.3). Anything marked *(unverified)* came from
the app's code but hasn't been tried on hardware.

> Not affiliated with or endorsed by Skullcandy. Use at your own risk. Everything here was
> tested on one unit; a wrong write could misconfigure your headset.

## TL;DR: hold Vol± to skip tracks

Out of the box, holding the volume buttons on the Crusher ANC 2 does nothing; hold isn't
assigned. One AT command each over Bluetooth SPP fixes it:

```
python tools/at.py --addr AA:BB:CC:DD:EE:FF "AT.UI=set,headset,upper.hold_up,media.next" "AT.UI=set,headset,lower.hold_up,media.prev"
```

The setting is stored on the headset and works with any connected device (phone, PC).

## Device facts

| | |
|---|---|
| Retail name | Crusher ANC 2 |
| Model ID | `S6CAW` (DEVINFO `mn: S6CAW-S966`) |
| Internal name | `CHP200` (firmware files are named `skdychp200_<ver>_<hash>_###_fota_full.bin`) |
| SoC | **Airoha AB1568** |
| Software stack | **Bragi** SDK/OS on top of Airoha. The app uses Bragi's "BOS AT" protocol plus Airoha RACE |
| Firmware seen | 5.0.3 on the unit; the app lists 5.0.4 and 5.1.0 (no public release notes; same feature list) |

`AT.DEVINFO?` reply (serial removed):
```
.DEVINFO:
	type: headset
	gender: 0
	man: Skullcandy, Inc.
	model: S6CAW
	swv: 1.0.0
	fwv: 5.0.3
	hwv: 0.0.1
	rev: 2c27b4adbdae2d0928c6dc4cfa44449ba54dad56
	sn: <redacted>
	chip: ab1568
	mn: S6CAW-S966
OK
```

## Transport: RFCOMM services

Services advertised over classic Bluetooth (uncached SDP, `tools/rfcomm_list.py`):

| UUID | Purpose | Status |
|---|---|---|
| `00001101-0000-1000-8000-00805f9b34fb` (SPP, 2 instances) | **Bragi AT text protocol** | ✅ verified |
| `00000000-0000-0000-0099-aabbccddeeff` | **Airoha RACE** (binary) | ✅ verified |
| `9b26d8c0-a8ed-440b-95b0-c4714a518bcc` | referenced by the app; no reply to plain AT | ? |
| `0000ff01-0000-1000-8000-00805f9b34ff` | unknown; no reply to plain AT | ? |
| `00000000-deca-fade-deca-deafdecacaff` | Qualcomm GAIA-style UUID | untested |
| `0000111e` / `00001108` | Hands-free / headset | standard |

Notes:
- The app's Bragi device config for CHP200 names two other SPP UUIDs (`ed0e95a6-8ab5-4642-8654-6c744a37c99b`
  and `351178d6-76dd-4ec3-b939-43f9a11e3617`) that this unit does **not** advertise. On fw 5.0.3, AT works
  on the plain SPP UUID.
- No BLE advertisement was seen while the headset was connected over classic Bluetooth.

## Bragi AT protocol (SPP)

ASCII commands terminated with `\r\n`. Replies are `.<FAMILY>:...` lines followed by `OK`, or `ERROR`.

### Button mapping: `AT.UI`

| Command | Meaning |
|---|---|
| `AT.UI=info` | List config, keys, gestures, events and supported commands |
| `AT.UI=get,headset,<key>.<gesture>` | Current **override** (empty = none) |
| `AT.UI=default,headset,<key>.<gesture>` | Firmware default |
| `AT.UI=set,headset,<key>.<gesture>,<cmd>[,<cmd>...]` | Set override (several commands allowed) |
| `AT.UI=set,headset,<key>.<gesture>` | **Clear** override, back to the firmware default |

`AT.UI=info` on the Crusher ANC 2:

- **Keys:** `power`, `centr` (middle / play-pause), `upper` (Vol+), `lower` (Vol−), `rotor` (Crusher wheel press)
- **Gestures:** `click`, `click2`, `click3`, `hold_up` (hold, fires on release; there's no separate 1 s / 3 s)
- **Commands:**
  `media.play_pause` `media.play` `media.pause` `media.next` `media.prev`
  `volume.up` `volume.down` `volume.repeat_start` `volume.repeat_toggle`
  `ancat.toggle` `ancat.anc_toggle` `ancat.at_toggle`
  `telephony.take` `telephony.reject` `telephony.end` `telephony.reject_end` `telephony.take_end` `telephony.mute_toggle`
  `assistant.toggle` `spotify.onetouch` `bt.pairing` `device.no_action`
  `remote.hid_volume_down` (HID volume key = phone camera shutter)
  `sounds.enter` `sounds.exit` `sounds.accept` `sounds.reject` `sounds.yes` `sounds.no` `sounds.timeout` `sounds.unavailable`
- **Events** (for `AT.UI=inject`, voice keywords): `keyword_accept`, `keyword_reject`, `keyword_play`,
  `keyword_pause`, `keyword_next`, `keyword_prev`, `keyword_vol_up`, `keyword_vol_down`, `keyword_bass_up`,
  `keyword_bass_down`, `keyword_at_on`, `keyword_at_off`, `keyword_anc_on`, `keyword_anc_off`,
  `keyword_assistant`, `keyword_photo`, `keyword_spotify`

**Defaults in the table:** only `upper.click → volume.up` and `lower.click → volume.down`. Every other
key/gesture default is empty. The middle button's play/pause, power on/off and the Crusher wheel
presets are handled by firmware **outside** this table. Mapping those slots works, but can coexist
with the built-in behaviour.

`device.no_action` is an explicit "do nothing", which overrides a default (unlike clearing the slot).

Verified mappings:
```
AT.UI=set,headset,upper.hold_up,media.next            # hold Vol+ = next
AT.UI=set,headset,lower.hold_up,media.prev            # hold Vol- = previous
AT.UI=set,headset,centr.click2,media.next             # double-tap middle = next
AT.UI=set,headset,centr.click3,media.prev             # triple-tap middle = previous
AT.UI=set,headset,power.click2,remote.hid_volume_down # double-tap power = camera shutter
```

Observation: a `hold_up` mapping plays a two-tone sound on activation. No way to silence it was found
(the app's "feedback sounds" toggle isn't offered for this model).

### Other AT families

Verified:
- `AT.DEVINFO?`: device info (above)
- `AT.UIAUDIO?`: `anc: on|off`, `mute`, `transparency`, `spp`, `iap`
- `AT.UIAUDIO=anc` / `AT.UIAUDIO=transparency`: read state
- `AT.UIAUDIO=anc_filter` → `ERROR` on this unit

Present in the app *(unverified)*: `AT.CRUSHER?` / `AT.CRUSHER=level,<n>`, `AT.VOLUME=up|down,<n>`,
`AT.LATENCY?` / `AT.LATENCY=gaming_mode,<x>`, `AT.SYSINFO=battery`, `AT.UIVOICE=...`, `AT.UILANGUAGE?`,
`AT.AUTOMUTE?`, `AT.FEATURE=count|info|enable`, `AT.UI=notify,<state>` (button-press notifications to the host),
`AT.UI=invoke,<cmd>`, `AT.UIGESTURE?`, `AT.UIHOTKEY?`, `AT.BLUETOOTH=pdlreset` (clears pairings),
`AT.FACTORY_RESET=default` (**factory reset**).

## Airoha RACE (binary)

```
request:  05 5A <len LE16 = 2 + payload_len> <cmd id LE16> <payload>
response: 05 5B ...    notification: 05 5D ...    TWS relay: 05 FF (cmd 0x0D01)
```

### NVKey

| Cmd | Payload | Notes |
|---|---|---|
| `0x0A00` read | `<nvkey LE16> <maxlen LE16>` | verified |
| `0x0A01` write | `<nvkey LE16> <data>` | not used here |

NVKey `0xF2E7` / `0xF2EF` (Airoha generic key map / peer key map) read back empty (`00 00 00`). This
model does **not** use them for buttons; use `AT.UI` instead.

### ANC gain: cmd `0x0E06` (verified)

| Payload | Meaning |
|---|---|
| `00 0D` | read gain |
| `00 0E` + 4 × int16 LE | write gain |

The values are int16 little-endian in 0.01 dB, 4 channels. The unit's factory values were:

```
read  -> 00 0d 66 fe 78 00 da fd 64 00   =  -4.10 / +1.20 / -5.50 / +1.00 dB
```

- The app maps its ANC slider to **−90 … +6 dB** on channel 1 only (`GainRange(-90, 6, 100, BIG_ENDIAN)`,
  power-domain mapping), and **writes the same value to all four channels**. That would overwrite
  what look like per-unit / per-mic factory values. Read and save yours before experimenting.
- Testing: +3 dB on all channels sounded like stronger ANC with no feedback. At +6 dB (channels up to +7.2 dB,
  accepted without clamping) ANC started to fight the playback audio. Channels 1/3 vs 2/4 look like two pairs
  (feed-forward vs feedback?) but that isn't confirmed.
- Whether the gain survives a power cycle hasn't been tested yet.

```
python tools/race.py --addr AA:BB:CC:DD:EE:FF raw 0E06 000D                    # read
python tools/race.py --addr AA:BB:CC:DD:EE:FF raw 0E06 000E<v1><v2><v3><v4>    # write (each vN = int16 LE hex)
```

## Firmware update (not attempted)

The app updates CHP200 via Airoha FOTA over RACE (`com.airoha.libfota1562` / `com.airoha.sdk` in the APK).
The product manifest bundled with the app (`assets/flutter_assets/assets/products/product-manifest.json`)
lists full and language-pack images per version. Flashing hasn't been reverse-engineered or tested; a bad flash
can brick the unit.

## How this was found

1. The Android Skullcandy App is Flutter. Product data is in `product-manifest.json` (button defaults, mappable
   actions, firmware list); the Dart code is in `libapp.so`; the Bluetooth stack is Java: the **Bragi SDK**
   (`com.bragi.sdk.android.*`, AT command builders in `api.ui.domain.at`) plus the **Airoha SDK** (`com.airoha.*`).
2. Decompiled with jadx (use `-j 2 -Xmx3g` on a normal desktop; it's large).
3. Found the CHP200 device config (Airoha AB1568, BOS_AT + AIROHA_RACE features).
4. Listed the headset's RFCOMM services from Windows, then probed each channel with read-only commands
   (`AT.DEVINFO?`, `AT.UI=info`, RACE NVKey read) until the AT channel answered.
5. Read all mappings and defaults before writing anything; verified every write by reading it back.

The older **Skull-iQ** app (`com.skullcandy.skulliq`) uses the same Bragi SDK but doesn't list the Crusher ANC 2.

## Tools (Windows)

Python 3.10+ with WinRT bindings: `pip install -r tools/requirements.txt`.
The headset must be paired in Windows. Pass `--addr AA:BB:CC:DD:EE:FF` or set `BT_ADDR`.

| Script | Purpose |
|---|---|
| `tools/rfcomm_list.py` | List RFCOMM service UUIDs |
| `tools/at.py` | Send AT commands (default: SPP channel; `--svc <uuid>` for another) |
| `tools/race.py` | RACE NVKey read (`read F2E7`) or a raw command (`raw 0E06 000D`) |

Gotcha: in WinRT, cancelling a pending `DataReader.load_async` closes the socket. The tools keep one
background reader instead of using read timeouts.

## Other Skullcandy models

The same app drives other Bragi/Airoha Skullcandy products (Grind, Grind Fuel, Push Active, Rail, Rail ANC,
Method 360/540 ANC, Crusher 1080 ANC, …), so the AT and RACE protocols here likely apply there too, with
different key names. Run `AT.UI=info` first. PRs with findings for other models are welcome.

## License

MIT, for the docs and tools in this repo. No Skullcandy code or firmware is included.
