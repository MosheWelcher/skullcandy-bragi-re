"""Airoha RACE client over the headset's RACE RFCOMM channel.

usage: python race.py --addr AA:BB:CC:DD:EE:FF read F2E7[,F2EF] [maxlen]   # NVKey read (0x0A00)
       python race.py --addr ... raw <cmd-id-hex> [payload-hex]            # any RACE command

Framing: 05 5A <len LE16 = 2 + payload> <cmd id LE16> <payload>
Replies: 05 5B (response), 05 5D (notification).
"""
import asyncio
import struct
import sys

from btlink import Link, RACE, pop_addr


def packet(cmd_id, payload=b""):
    return bytes([0x05, 0x5A]) + struct.pack("<HH", 2 + len(payload), cmd_id) + payload


def frames(buf):
    out = []
    while len(buf) >= 6:
        if buf[0] != 0x05:
            del buf[0]
            continue
        ln = struct.unpack_from("<H", buf, 2)[0]
        if len(buf) < 4 + ln:
            break
        fr = bytes(buf[:4 + ln])
        del buf[:4 + ln]
        out.append((fr[1], struct.unpack_from("<H", fr, 4)[0], fr[6:]))
    return out


async def cmd(link, cmd_id, payload=b"", wait=2.0):
    link.buf.clear()
    await link.write(packet(cmd_id, payload))
    got, t = [], 0.0
    while t < wait:
        await asyncio.sleep(0.1)
        t += 0.1
        for typ, cid, pl in frames(link.buf):
            got.append((typ, cid, pl))
            if cid == cmd_id and typ == 0x5B:
                return got
    return got


async def main(argv):
    addr, argv = pop_addr(argv)
    link = await Link().open(addr, RACE)
    try:
        if argv[0] == "read":
            ln = int(argv[2]) if len(argv) > 2 else 100
            for key in argv[1].split(","):
                k = int(key, 16)
                res = await cmd(link, 0x0A00, struct.pack("<HH", k, ln))
                for typ, cid, pl in res:
                    print(f"NVKEY {k:04X}: type={typ:02X} id={cid:04X} data={pl.hex(' ')}")
                if not res:
                    print(f"NVKEY {k:04X}: (no response)")
        elif argv[0] == "raw":
            payload = bytes.fromhex(argv[2]) if len(argv) > 2 else b""
            res = await cmd(link, int(argv[1], 16), payload)
            for typ, cid, pl in res:
                print(f"type={typ:02X} id={cid:04X} data={pl.hex(' ')}")
            if not res:
                print("(no response)")
    finally:
        await link.close()


asyncio.run(main(sys.argv[1:]))
