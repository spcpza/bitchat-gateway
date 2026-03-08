"""
BLE scanner and connection manager for the bitchat gateway.

Scans for bitchat peripheral advertisements, connects, and exposes
an async message stream.  Uses the `bleak` library for cross-platform
BLE access (macOS, Linux, Windows).

bitchat BLE service / characteristic UUIDs
-----------------------------------------
These are the published UUIDs from the bitchat open-source repo:
  Service UUID:    12345678-1234-5678-1234-56789abc0010
  TX Characteristic (write): 12345678-1234-5678-1234-56789abc0011
  RX Characteristic (notify): 12345678-1234-5678-1234-56789abc0012
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncGenerator
from typing import Optional

log = logging.getLogger(__name__)

BITCHAT_SERVICE_UUID  = "12345678-1234-5678-1234-56789abc0010"
BITCHAT_TX_CHAR_UUID  = "12345678-1234-5678-1234-56789abc0011"
BITCHAT_RX_CHAR_UUID  = "12345678-1234-5678-1234-56789abc0012"


class BitchatBLEConnection:
    """
    Manages a BLE connection to a single bitchat node.

    Usage::

        async with BitchatBLEConnection(address) as conn:
            async for payload_type, payload in conn.messages():
                # payload_type is a NoisePayloadType byte
                # payload is the decrypted inner bytes
                ...
            await conn.send(payload_type, payload_bytes)
    """

    def __init__(self, address: str) -> None:
        self._address = address
        self._client = None
        self._queue: asyncio.Queue[tuple[int, bytes]] = asyncio.Queue()

    async def __aenter__(self) -> "BitchatBLEConnection":
        try:
            from bleak import BleakClient
        except ImportError:
            raise ImportError(
                "bleak is required for BLE connectivity: pip install bleak"
            )

        log.info("Connecting to bitchat node: %s", self._address)
        self._client = BleakClient(self._address)
        await self._client.connect()
        log.info("Connected to %s", self._address)

        # Subscribe to RX notifications
        await self._client.start_notify(BITCHAT_RX_CHAR_UUID, self._on_notify)
        return self

    async def __aexit__(self, *args) -> None:
        if self._client and self._client.is_connected:
            await self._client.disconnect()
        self._client = None

    def _on_notify(self, _handle: int, data: bytearray) -> None:
        """Called by bleak on each BLE notification from the bitchat node."""
        raw = bytes(data)
        if len(raw) < 1:
            return
        # First byte is the NoisePayloadType; remainder is the payload
        payload_type = raw[0]
        payload = raw[1:]
        log.debug("Received payload type=0x%02x len=%d", payload_type, len(payload))
        self._queue.put_nowait((payload_type, payload))

    async def messages(self) -> AsyncGenerator[tuple[int, bytes], None]:
        """Yield (payload_type, payload) tuples as they arrive from the mesh."""
        while True:
            msg = await self._queue.get()
            yield msg

    async def send(self, payload_type: int, payload: bytes) -> None:
        """Send a Noise payload to the bitchat node for mesh broadcast."""
        if self._client is None or not self._client.is_connected:
            raise RuntimeError("Not connected to a bitchat node")
        frame = bytes([payload_type]) + payload
        await self._client.write_gatt_char(BITCHAT_TX_CHAR_UUID, frame, response=False)
        log.debug("Sent payload type=0x%02x len=%d", payload_type, len(payload))


# ---------------------------------------------------------------------------
# Discovery helper
# ---------------------------------------------------------------------------


async def scan_for_bitchat(timeout: float = 10.0) -> list[dict]:
    """
    Scan for nearby bitchat BLE peripherals.

    Returns a list of dicts with keys: address, name, rssi.
    """
    try:
        from bleak import BleakScanner
    except ImportError:
        raise ImportError("bleak is required: pip install bleak")

    log.info("Scanning for bitchat nodes (%.0fs)...", timeout)
    devices = await BleakScanner.discover(timeout=timeout, service_uuids=[BITCHAT_SERVICE_UUID])
    found = []
    for d in devices:
        log.info("Found: %s  %s  RSSI=%s", d.address, d.name, d.rssi)
        found.append({"address": d.address, "name": d.name or "", "rssi": d.rssi})
    return found
