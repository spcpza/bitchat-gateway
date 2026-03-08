"""Tests for bitchat_gateway.protocol — TLV encode/decode round-trips."""

import pytest
import uuid

from bitchat_gateway.protocol import (
    DVMQueryPacket,
    DVMResultPacket,
    NoisePayloadType,
    _encode_str_tlv,
    _encode_u16_tlv,
    _encode_u64_tlv,
    _read_tlv,
)


# ---------------------------------------------------------------------------
# TLV helper tests
# ---------------------------------------------------------------------------

class TestTLVHelpers:
    def test_str_tlv_roundtrip(self):
        data = _encode_str_tlv(0x01, "hello")
        typ, offset, value = _read_tlv(data, 0)
        assert typ == 0x01
        assert value.decode() == "hello"
        assert offset == len(data)

    def test_str_tlv_unicode(self):
        data = _encode_str_tlv(0x02, "Bonjour le monde 🌍")
        _, _, value = _read_tlv(data, 0)
        assert value.decode() == "Bonjour le monde 🌍"

    def test_u16_tlv(self):
        data = _encode_u16_tlv(0x05, 5100)
        import struct
        typ, offset, value = _read_tlv(data, 0)
        assert typ == 0x05
        assert struct.unpack(">H", value)[0] == 5100

    def test_u64_tlv(self):
        data = _encode_u64_tlv(0x03, 1_000_000)
        import struct
        _, _, value = _read_tlv(data, 0)
        assert struct.unpack(">Q", value)[0] == 1_000_000

    def test_truncated_header_raises(self):
        with pytest.raises(ValueError, match="Truncated"):
            _read_tlv(b"\x01\x00", 0)  # only 2 bytes, need 3

    def test_truncated_value_raises(self):
        data = b"\x01\x00\x05hello"  # claims 5 bytes but only 4 follow
        with pytest.raises(ValueError, match="truncated"):
            _read_tlv(data[:-1], 0)


# ---------------------------------------------------------------------------
# DVMQueryPacket round-trips
# ---------------------------------------------------------------------------

class TestDVMQueryPacket:
    def test_basic_roundtrip(self):
        rid = str(uuid.uuid4())
        pkt = DVMQueryPacket(
            request_id=rid,
            kind=5202,
            input="My cassava leaves are turning yellow. What disease is this?",
            max_satoshi=10,
        )
        encoded = pkt.encode()
        decoded = DVMQueryPacket.decode(encoded)

        assert decoded.request_id == rid
        assert decoded.kind == 5202
        assert decoded.input == pkt.input
        assert decoded.max_satoshi == 10
        assert decoded.preferred_language is None

    def test_with_language(self):
        pkt = DVMQueryPacket(
            request_id=str(uuid.uuid4()),
            kind=5100,
            input="Comment soigner la rouille du maïs?",
            max_satoshi=5,
            preferred_language="fr",
        )
        decoded = DVMQueryPacket.decode(pkt.encode())
        assert decoded.preferred_language == "fr"
        assert decoded.input == pkt.input

    def test_zero_satoshi(self):
        pkt = DVMQueryPacket(
            request_id=str(uuid.uuid4()),
            kind=5250,
            input="Explain Bitcoin",
            max_satoshi=0,
        )
        decoded = DVMQueryPacket.decode(pkt.encode())
        assert decoded.max_satoshi == 0

    def test_unicode_input(self):
        """Kiswahili query."""
        pkt = DVMQueryPacket(
            request_id=str(uuid.uuid4()),
            kind=5202,
            input="Mahindi yangu yana madoa ya kahawia. Ni ugonjwa gani?",
            max_satoshi=1,
        )
        decoded = DVMQueryPacket.decode(pkt.encode())
        assert decoded.input == pkt.input

    def test_large_input(self):
        """Inputs up to UInt16 max should encode/decode."""
        big = "x" * 1000
        pkt = DVMQueryPacket(request_id=str(uuid.uuid4()), kind=5100, input=big, max_satoshi=0)
        decoded = DVMQueryPacket.decode(pkt.encode())
        assert decoded.input == big

    def test_missing_required_field_raises(self):
        """Decoding data without required fields should raise."""
        # Encode only the request_id and kind, omit input
        import struct
        data = (
            b"\x00" + struct.pack(">H", 36) + b"a" * 36   # requestID
            + b"\x01" + struct.pack(">HH", 2, 5100)         # kind
            # no input TLV
        )
        with pytest.raises(KeyError):
            DVMQueryPacket.decode(data)


# ---------------------------------------------------------------------------
# DVMResultPacket round-trips
# ---------------------------------------------------------------------------

class TestDVMResultPacket:
    def test_basic_roundtrip(self):
        rid = str(uuid.uuid4())
        pkt = DVMResultPacket(
            request_id=rid,
            result="Your cassava has cassava mosaic disease. Remove and destroy infected plants immediately.",
            sats_paid=5,
        )
        decoded = DVMResultPacket.decode(pkt.encode())
        assert decoded.request_id == rid
        assert decoded.result == pkt.result
        assert decoded.sats_paid == 5
        assert decoded.dvm_pubkey is None

    def test_with_dvm_pubkey(self):
        pkt = DVMResultPacket(
            request_id=str(uuid.uuid4()),
            result="Plant immune varieties next season.",
            sats_paid=10,
            dvm_pubkey="abc123def456" * 4,  # fake hex pubkey
        )
        decoded = DVMResultPacket.decode(pkt.encode())
        assert decoded.dvm_pubkey == pkt.dvm_pubkey

    def test_free_result(self):
        pkt = DVMResultPacket(
            request_id=str(uuid.uuid4()),
            result="Bitcoin is a decentralized digital currency.",
            sats_paid=0,
        )
        decoded = DVMResultPacket.decode(pkt.encode())
        assert decoded.sats_paid == 0

    def test_long_result(self):
        """Long AI responses (up to 65 KB) should encode correctly."""
        long_result = "Treatment: " + "Apply copper fungicide every 10 days. " * 50
        pkt = DVMResultPacket(
            request_id=str(uuid.uuid4()),
            result=long_result,
            sats_paid=1,
        )
        decoded = DVMResultPacket.decode(pkt.encode())
        assert decoded.result == long_result


# ---------------------------------------------------------------------------
# NoisePayloadType constants
# ---------------------------------------------------------------------------

class TestNoisePayloadType:
    def test_dvm_constants_dont_collide_with_existing(self):
        existing = {0x01, 0x02, 0x03, 0x10, 0x11, 0x20, 0x21}
        assert NoisePayloadType.DVM_QUERY not in existing
        assert NoisePayloadType.DVM_RESULT not in existing

    def test_values(self):
        assert NoisePayloadType.DVM_QUERY  == 0x30
        assert NoisePayloadType.DVM_RESULT == 0x31


# ---------------------------------------------------------------------------
# Cross-check: Python ↔ Swift wire format compatibility
# ---------------------------------------------------------------------------

class TestWireCompatibility:
    """
    Verify that our Python encoding produces the same bytes the Swift
    decoder expects (and vice versa) for a canonical example.

    Canonical example (request_id deliberately short for readability):
      requestID  = "test-rid-001"          → TLV 0x00, len=12
      kind       = 5202 (0x1452)           → TLV 0x01, len=2
      input      = "Yellow leaves"         → TLV 0x02, len=13
      maxSatoshi = 0                        → TLV 0x03, len=8
    """

    def test_canonical_encoding(self):
        import struct

        pkt = DVMQueryPacket(
            request_id="test-rid-001",
            kind=5202,
            input="Yellow leaves",
            max_satoshi=0,
        )
        data = pkt.encode()

        # Verify TLV 0x00 (requestID)
        assert data[0] == 0x00
        rid_len = struct.unpack_from(">H", data, 1)[0]
        assert rid_len == len("test-rid-001")
        assert data[3 : 3 + rid_len] == b"test-rid-001"

        # Verify TLV 0x01 (kind = 5202)
        offset = 3 + rid_len
        assert data[offset] == 0x01
        kind_len = struct.unpack_from(">H", data, offset + 1)[0]
        assert kind_len == 2
        kind_val = struct.unpack_from(">H", data, offset + 3)[0]
        assert kind_val == 5202
