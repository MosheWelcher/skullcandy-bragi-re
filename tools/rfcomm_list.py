"""List a paired device's RFCOMM services (uncached SDP query).

usage: python rfcomm_list.py --addr AA:BB:CC:DD:EE:FF
"""
import asyncio
import sys

from winrt.windows.devices.bluetooth import BluetoothCacheMode

from btlink import get_device, pop_addr


async def main(argv):
    addr, _ = pop_addr(argv)
    dev = await get_device(addr)
    print("name:", dev.name)
    r = await dev.get_rfcomm_services_async(BluetoothCacheMode.UNCACHED)
    for s in r.services:
        print(str(s.service_id.uuid))


asyncio.run(main(sys.argv[1:]))
