"""Shared RFCOMM helper (Windows / WinRT).

Address: pass --addr AA:BB:CC:DD:EE:FF as the first arguments, or set BT_ADDR.
"""
import asyncio
import os
import sys
import uuid

from winrt.windows.devices.bluetooth import BluetoothDevice, BluetoothCacheMode
from winrt.windows.devices.bluetooth.rfcomm import RfcommServiceId
from winrt.windows.networking.sockets import StreamSocket
from winrt.windows.storage.streams import DataWriter, DataReader, InputStreamOptions

SPP = "00001101-0000-1000-8000-00805f9b34fb"
RACE = "00000000-0000-0000-0099-aabbccddeeff"


def pop_addr(argv):
    """Return (address_int, remaining_argv)."""
    if len(argv) >= 2 and argv[0] == "--addr":
        addr, argv = argv[1], argv[2:]
    else:
        addr = os.environ.get("BT_ADDR")
    if not addr:
        sys.exit("give --addr AA:BB:CC:DD:EE:FF or set BT_ADDR")
    return int(addr.replace(":", "").replace("-", ""), 16), argv


async def get_device(addr):
    dev = await BluetoothDevice.from_bluetooth_address_async(addr)
    if dev is None:
        sys.exit("device not found (is it paired?)")
    return dev


class Link:
    """One RFCOMM connection with a background reader.

    Note: never cancel DataReader.load_async; WinRT closes the socket if you do.
    That's why reads go through one long-lived task that fills self.buf.
    """

    async def open(self, addr, service_uuid):
        dev = await get_device(addr)
        r = await dev.get_rfcomm_services_for_id_async(
            RfcommServiceId.from_uuid(uuid.UUID(service_uuid)), BluetoothCacheMode.UNCACHED)
        if not r.services:
            sys.exit(f"service {service_uuid} not offered by device")
        s = r.services[0]
        self.sock = StreamSocket()
        await self.sock.connect_async(s.connection_host_name, s.connection_service_name)
        self.w = DataWriter(self.sock.output_stream)
        self.rd = DataReader(self.sock.input_stream)
        self.rd.input_stream_options = InputStreamOptions.PARTIAL
        self.buf = bytearray()
        self.task = asyncio.create_task(self._reader())
        await asyncio.sleep(0.5)
        return self

    async def _reader(self):
        try:
            while True:
                n = await self.rd.load_async(4096)
                if not n:
                    return
                b = bytearray(n)
                self.rd.read_bytes(b)
                self.buf.extend(b)
        except Exception:
            pass

    async def write(self, data: bytes):
        self.w.write_bytes(bytearray(data))
        await self.w.store_async()

    async def close(self):
        self.sock.close()
        await asyncio.sleep(0.2)
        self.task.cancel()
