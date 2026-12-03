"""Send Bragi AT commands over the headset's SPP channel and print the replies.

usage: python at.py --addr AA:BB:CC:DD:EE:FF "AT.DEVINFO?" "AT.UI=info" ...
       python at.py --addr ... --svc <rfcomm-uuid> "AT..."   (other channel)
"""
import asyncio
import sys

from btlink import Link, SPP, pop_addr


async def main(argv):
    addr, argv = pop_addr(argv)
    svc = SPP
    if len(argv) >= 2 and argv[0] == "--svc":
        svc, argv = argv[1], argv[2:]
    link = await Link().open(addr, svc)
    if link.buf:
        print("unsolicited:", bytes(link.buf))
        link.buf.clear()
    for cmd in argv:
        await link.write((cmd + "\r\n").encode())
        await asyncio.sleep(2.0)
        out = bytes(link.buf).decode(errors="replace").strip()
        link.buf.clear()
        print(">>", cmd)
        print("<<", out or "(no reply)")
    await link.close()


asyncio.run(main(sys.argv[1:]))
