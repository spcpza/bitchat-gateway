"""
Gateway bridge: bitchat Bluetooth mesh ↔ Nostr Data Vending Machines.

Flow
----
1. Gateway connects to a nearby bitchat node via BLE.
2. It receives `DVMQueryPacket` payloads from the mesh (mesh-nodes
   without internet route their AI queries through the gateway).
3. For each query it calls `nostr_dvm.hire()` to find and pay a
   Nostr DVM on the internet.
4. It wraps the result in a `DVMResultPacket` and sends it back
   through the mesh.

The gateway is transparent to both sides:
  - The requester sees a normal DVM response.
  - The Nostr DVM sees a normal NIP-90 job request.

The gateway pays the Nostr DVM from its own Lightning wallet (NWC),
optionally recouping the cost from the requester via a Cashu token
included in the DVM result (future extension).

Configuration
-------------
Set environment variables before running:

    NOSTR_NSEC=nsec1...           # gateway's Nostr identity
    NWC_CONNECTION_STRING=...     # Lightning wallet for paying DVMs
    BITCHAT_BLE_ADDRESS=...       # BLE address of the local bitchat node
                                  # (run `bitchat-gateway scan` to find it)
    GATEWAY_MAX_SAT=50            # max sats to pay per job (default 50)
    GATEWAY_FREE=1                # set to 1 to absorb all costs (charity mode)
"""

from __future__ import annotations

import asyncio
import logging
import os
from typing import Optional

from .ble import BitchatBLEConnection, scan_for_bitchat
from .protocol import DVMQueryPacket, DVMResultPacket, NoisePayloadType

log = logging.getLogger(__name__)


class GatewayBridge:
    """
    Bridges the bitchat Bluetooth mesh to Nostr Data Vending Machines.

    Parameters
    ----------
    ble_address : str
        BLE address of the bitchat node to connect to.
        Run `bitchat-gateway scan` to discover nearby nodes.
    max_sat : int
        Maximum sats to pay a Nostr DVM per job.
    free_mode : bool
        If True, the gateway absorbs all DVM costs (charity mode).
        Costs are borne by whoever runs this daemon.
    relays : list[str]
        Nostr relay URLs for DVM discovery.
    """

    def __init__(
        self,
        ble_address: str,
        max_sat: int = 50,
        free_mode: bool = False,
        relays: Optional[list[str]] = None,
    ) -> None:
        self._ble_address = ble_address
        self._max_sat = max_sat
        self._free_mode = free_mode
        self._relays = relays or [
            "wss://relay.damus.io",
            "wss://nos.lol",
            "wss://relay.nostr.band",
        ]
        self._jobs_served = 0
        self._sats_spent = 0

    async def run(self) -> None:
        """Connect to the bitchat node and start bridging indefinitely."""
        log.info("Gateway starting (free_mode=%s, max_sat=%d)", self._free_mode, self._max_sat)
        async with BitchatBLEConnection(self._ble_address) as conn:
            log.info("Connected. Listening for DVM queries on the mesh...")
            async for payload_type, payload in conn.messages():
                if payload_type == NoisePayloadType.DVM_QUERY:
                    asyncio.create_task(self._handle_query(conn, payload))
                # Other payload types pass through unmodified

    async def _handle_query(self, conn: BitchatBLEConnection, payload: bytes) -> None:
        """Process one DVM query: call Nostr, return result through mesh."""
        try:
            query = DVMQueryPacket.decode(payload)
        except Exception as exc:
            log.warning("Failed to decode DVMQueryPacket: %s", exc)
            return

        log.info(
            "DVM query: kind=%d request=%s input=%r (max %d sat)",
            query.kind, query.request_id[:8], query.input[:60], query.max_satoshi,
        )

        max_sat = self._max_sat if self._free_mode else min(query.max_satoshi, self._max_sat)

        try:
            from nostr_dvm import hire
        except ImportError:
            log.error("nostr-dvm not installed: pip install nostr-dvm")
            await self._send_error(conn, query.request_id, "Gateway: nostr-dvm not installed")
            return

        # Build params for language preference
        params = {}
        if query.preferred_language:
            params["language"] = query.preferred_language

        try:
            result_text = await hire(
                query.kind,
                query.input,
                max_sat=max_sat,
                timeout=60.0,
                relays=self._relays,
                params=params or None,
            )
            sats_paid = max_sat  # approximation; hire() doesn't return actual paid amount yet
        except Exception as exc:
            log.warning("DVM hire failed for request %s: %s", query.request_id[:8], exc)
            await self._send_error(conn, query.request_id, f"Gateway: {exc!s:.200}")
            return

        result_pkt = DVMResultPacket(
            request_id=query.request_id,
            result=result_text,
            sats_paid=sats_paid,
        )

        try:
            await conn.send(NoisePayloadType.DVM_RESULT, result_pkt.encode())
            self._jobs_served += 1
            self._sats_spent += sats_paid
            log.info(
                "Result sent: request=%s len=%d chars sats=%d | total: %d jobs / %d sats",
                query.request_id[:8], len(result_text), sats_paid,
                self._jobs_served, self._sats_spent,
            )
        except Exception as exc:
            log.error("Failed to send DVM result: %s", exc)

    async def _send_error(self, conn: BitchatBLEConnection, request_id: str, msg: str) -> None:
        """Return an error result packet so the requester isn't left waiting."""
        pkt = DVMResultPacket(request_id=request_id, result=f"[Error] {msg}", sats_paid=0)
        try:
            await conn.send(NoisePayloadType.DVM_RESULT, pkt.encode())
        except Exception as exc:
            log.error("Failed to send error result: %s", exc)

    def stats(self) -> dict:
        return {"jobs_served": self._jobs_served, "sats_spent": self._sats_spent}
