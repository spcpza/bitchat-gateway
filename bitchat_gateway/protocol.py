"""
bitchat wire protocol — packet encode/decode.

Mirrors the Swift structs in Packets.swift so the Python gateway can
speak the same binary format as the iOS/macOS bitchat app.

All multi-byte integers are big-endian.  TLV length fields are UInt16
(same as LightningPaymentRequestPacket, CashuTokenPacket, DVMQueryPacket).
"""

from __future__ import annotations

import struct
import uuid
from dataclasses import dataclass, field
from typing import Optional


# ---------------------------------------------------------------------------
# Noise payload type bytes (NoisePayloadType enum in BitchatProtocol.swift)
# ---------------------------------------------------------------------------

class NoisePayloadType:
    PRIVATE_MESSAGE        = 0x01
    READ_RECEIPT           = 0x02
    DELIVERED              = 0x03
    VERIFY_CHALLENGE       = 0x10
    VERIFY_RESPONSE        = 0x11
    LIGHTNING_PAYMENT_REQ  = 0x20
    CASHU_TOKEN            = 0x21
    DVM_QUERY              = 0x30
    DVM_RESULT             = 0x31


# ---------------------------------------------------------------------------
# TLV helpers
# ---------------------------------------------------------------------------

def _read_tlv(data: bytes, offset: int) -> tuple[int, int, bytes]:
    """Read one TLV record.  Returns (type, new_offset, value_bytes)."""
    if offset + 3 > len(data):
        raise ValueError("Truncated TLV header")
    typ = data[offset]
    length = struct.unpack_from(">H", data, offset + 1)[0]
    offset += 3
    if offset + length > len(data):
        raise ValueError(f"TLV value truncated: need {length}, have {len(data) - offset}")
    value = data[offset : offset + length]
    return typ, offset + length, value


def _encode_str_tlv(typ: int, s: str) -> bytes:
    encoded = s.encode()
    if len(encoded) > 0xFFFF:
        raise ValueError(f"String too long for TLV: {len(encoded)} bytes")
    return bytes([typ]) + struct.pack(">H", len(encoded)) + encoded


def _encode_u16_tlv(typ: int, value: int) -> bytes:
    return bytes([typ]) + struct.pack(">HH", 2, value)


def _encode_u64_tlv(typ: int, value: int) -> bytes:
    return bytes([typ]) + struct.pack(">HQ", 8, value)


# ---------------------------------------------------------------------------
# DVMQueryPacket
# ---------------------------------------------------------------------------

@dataclass
class DVMQueryPacket:
    """
    NIP-90 DVM job request routed over the bitchat Bluetooth mesh.

    Wire TLV types match the Swift DVMQueryPacket in Packets.swift:
      0x00 requestID (str)
      0x01 kind      (uint16)
      0x02 input     (str)
      0x03 maxSatoshi(uint64)
      0x04 preferredLanguage (str, optional)
    """
    request_id: str
    kind: int          # NIP-90 job kind (5000-5999)
    input: str
    max_satoshi: int = 0
    preferred_language: Optional[str] = None

    _TLV_REQUEST_ID   = 0x00
    _TLV_KIND         = 0x01
    _TLV_INPUT        = 0x02
    _TLV_MAX_SATOSHI  = 0x03
    _TLV_PREF_LANG    = 0x04

    def encode(self) -> bytes:
        out = b""
        out += _encode_str_tlv(self._TLV_REQUEST_ID, self.request_id)
        out += _encode_u16_tlv(self._TLV_KIND, self.kind)
        out += _encode_str_tlv(self._TLV_INPUT, self.input)
        out += _encode_u64_tlv(self._TLV_MAX_SATOSHI, self.max_satoshi)
        if self.preferred_language:
            out += _encode_str_tlv(self._TLV_PREF_LANG, self.preferred_language)
        return out

    @classmethod
    def decode(cls, data: bytes) -> "DVMQueryPacket":
        offset = 0
        fields: dict = {}
        while offset < len(data):
            typ, offset, value = _read_tlv(data, offset)
            fields[typ] = value

        request_id = fields[cls._TLV_REQUEST_ID].decode()
        kind = struct.unpack(">H", fields[cls._TLV_KIND])[0]
        inp = fields[cls._TLV_INPUT].decode()
        max_satoshi = struct.unpack(">Q", fields.get(cls._TLV_MAX_SATOSHI, b"\x00" * 8))[0]
        pref_lang = fields[cls._TLV_PREF_LANG].decode() if cls._TLV_PREF_LANG in fields else None

        return cls(
            request_id=request_id,
            kind=kind,
            input=inp,
            max_satoshi=max_satoshi,
            preferred_language=pref_lang,
        )


# ---------------------------------------------------------------------------
# DVMResultPacket
# ---------------------------------------------------------------------------

@dataclass
class DVMResultPacket:
    """
    NIP-90 DVM job result returned through the bitchat Bluetooth mesh.

    Wire TLV types match the Swift DVMResultPacket in Packets.swift:
      0x00 requestID  (str)
      0x01 result     (str)
      0x02 satsPaid   (uint64)
      0x03 dvmPubkey  (str, optional)
    """
    request_id: str
    result: str
    sats_paid: int = 0
    dvm_pubkey: Optional[str] = None

    _TLV_REQUEST_ID = 0x00
    _TLV_RESULT     = 0x01
    _TLV_SATS_PAID  = 0x02
    _TLV_DVM_PUBKEY = 0x03

    def encode(self) -> bytes:
        out = b""
        out += _encode_str_tlv(self._TLV_REQUEST_ID, self.request_id)
        out += _encode_str_tlv(self._TLV_RESULT, self.result)
        out += _encode_u64_tlv(self._TLV_SATS_PAID, self.sats_paid)
        if self.dvm_pubkey:
            out += _encode_str_tlv(self._TLV_DVM_PUBKEY, self.dvm_pubkey)
        return out

    @classmethod
    def decode(cls, data: bytes) -> "DVMResultPacket":
        offset = 0
        fields: dict = {}
        while offset < len(data):
            typ, offset, value = _read_tlv(data, offset)
            fields[typ] = value

        request_id = fields[cls._TLV_REQUEST_ID].decode()
        result = fields[cls._TLV_RESULT].decode()
        sats_paid = struct.unpack(">Q", fields.get(cls._TLV_SATS_PAID, b"\x00" * 8))[0]
        dvm_pubkey = fields[cls._TLV_DVM_PUBKEY].decode() if cls._TLV_DVM_PUBKEY in fields else None

        return cls(
            request_id=request_id,
            result=result,
            sats_paid=sats_paid,
            dvm_pubkey=dvm_pubkey,
        )
