"""
bitchat-gateway — bridge the bitchat Bluetooth mesh to Nostr AI services.

Enables mesh-connected devices (no internet) to query Nostr DVMs through
gateway nodes that have both Bluetooth range and internet connectivity.
"""

from .bridge import GatewayBridge
from .protocol import DVMQueryPacket, DVMResultPacket, NoisePayloadType

__all__ = ["GatewayBridge", "DVMQueryPacket", "DVMResultPacket", "NoisePayloadType"]
__version__ = "0.1.0"
