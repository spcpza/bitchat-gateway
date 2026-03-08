# bitchat-gateway

**AI without internet. Bitcoin without banks.**

A Python daemon that bridges the [bitchat](https://github.com/permissionlesstech/bitchat) Bluetooth mesh to [Nostr Data Vending Machines](https://github.com/nostr-protocol/nostr/blob/master/90.md) — enabling mesh-connected devices to access AI services even when they have no internet connection.

```bash
pip install bitchat-gateway
```

---

## The problem

A farmer in rural Malawi has a smartphone, a few sats on a Lightning wallet, and a dying crop. She has no cellular data — it's expensive and unreliable. She can't afford a human agronomist.

Her neighbour in the nearest town has internet. He also has bitchat, and he's running the gateway daemon on his phone.

With `bitchat-gateway`, she can ask an AI crop advisor through the Bluetooth mesh and get an answer — routed through her neighbour to the internet and back — without either of them doing anything special. It just works.

---

## How it works

```
[Farmer's phone]           [Gateway node]               [Nostr relay]
  bitchat mesh    ─BLE──►  bitchat-gateway  ──WebSocket─►  DVM provider
  (no internet)            (has internet)                   (AI service)
        ◄──────────────────────────────────────────────────────────────
                          Result returns through mesh
```

1. A device without internet sends a `DVMQueryPacket` through the bitchat mesh
2. The gateway node (with internet) receives it via BLE
3. It calls a Nostr DVM using the [nostr-dvm](https://github.com/spcpza/nostr-dvm) protocol
4. The DVM processes the query (AI inference, data lookup, etc.)
5. The gateway sends a `DVMResultPacket` back through the mesh
6. The original device shows the AI response — no internet required

**Gateway nodes are altruistic by default.** Anyone with internet and a spare Raspberry Pi (or old phone) can run one.

---

## Quick start

### 1. Run the gateway daemon

```bash
# Find nearby bitchat nodes
bitchat-gateway scan

# Set environment variables
export BITCHAT_BLE_ADDRESS=AA:BB:CC:DD:EE:FF   # from scan output
export NOSTR_NSEC=nsec1...                       # your Nostr identity
export NWC_CONNECTION_STRING=nostr+walletconnect://...  # Lightning wallet

# Start bridging (charity mode — you absorb all DVM costs)
bitchat-gateway run --free
```

### 2. Run free humanitarian DVMs

These DVMs answer questions at zero cost, funded by whoever runs them:

```bash
# Agricultural advisor — crop disease, pest management, soil health
export NOSTR_NSEC=nsec1...   # a separate key for the DVM
python dvms/crop_doctor.py

# Public health information — symptoms, prevention, maternal health
python dvms/health_info.py

# Bitcoin education — wallets, Lightning, self-custody, avoiding scams
python dvms/bitcoin_educator.py
```

### 3. Query from bitchat (protocol)

The bitchat app (or any implementation speaking the bitchat Noise protocol) can send:

```
NoisePayloadType: 0x30 (dvmQuery)
Payload: DVMQueryPacket {
    requestID:         "550e8400-e29b-41d4-a716-446655440000"
    kind:              5202   // NIP-90 TEXT_CLASSIFY
    input:             "My cassava leaves are yellowing and curling"
    maxSatoshi:        10
    preferredLanguage: "sw"   // Kiswahili
}
```

Response arrives as:
```
NoisePayloadType: 0x31 (dvmResult)
Payload: DVMResultPacket {
    requestID: "550e8400-e29b-41d4-a716-446655440000"
    result:    "Majani ya muhogo yako yana ugonjwa wa mosaic..."
    satsPaid:  0
}
```

---

## Free DVMs included

| DVM | Kind | What it does | Cost |
|-----|------|-------------|------|
| `CropDoctor` | 5202 | Crop disease diagnosis, pest management, soil advice | Free |
| `CropDoctor (plan)` | 5250 | Full treatment plan generation | Free |
| `HealthInfo` | 5100 | Evidence-based public health information | Free |
| `BitcoinTeacher` | 5250 | Bitcoin/Lightning education in any language | Free |

All DVMs respond in the **same language as the question** — no language selection needed.

---

## Environment variables

| Variable | Description |
|---|---|
| `BITCHAT_BLE_ADDRESS` | BLE address of the local bitchat node |
| `NOSTR_NSEC` or `NOSTR_HEX_KEY` | Gateway/DVM Nostr private key |
| `NWC_CONNECTION_STRING` | Nostr Wallet Connect URI for Lightning payments |
| `GATEWAY_MAX_SAT` | Max sats to spend per DVM job (default: 50) |
| `GATEWAY_FREE` | Set to `1` to enable charity mode (absorb all costs) |
| `ANTHROPIC_API_KEY` | Required by the humanitarian DVM examples |

---

## Protocol extension to bitchat

This project adds two new `NoisePayloadType` values to the bitchat protocol (see [PR #1053](https://github.com/permissionlesstech/bitchat/pull/1053)):

```swift
// In NoisePayloadType enum (BitchatProtocol.swift)
case dvmQuery  = 0x30   // NIP-90 DVM job request routed over mesh
case dvmResult = 0x31   // DVM job result returned through mesh
```

And two new TLV packet structs (Packets.swift):
- `DVMQueryPacket` — requestID, kind, input, maxSatoshi, preferredLanguage
- `DVMResultPacket` — requestID, result, satsPaid, dvmPubkey

The Python wire format in `bitchat_gateway/protocol.py` is byte-for-byte compatible with the Swift implementation.

---

## Architecture

```
bitchat-gateway/
├── bitchat_gateway/
│   ├── protocol.py   # TLV encode/decode (mirrors Swift Packets.swift)
│   ├── ble.py        # BLE connection via bleak
│   ├── bridge.py     # Gateway bridge: mesh query → DVM hire → mesh result
│   └── cli.py        # bitchat-gateway scan / run commands
├── dvms/
│   ├── crop_doctor.py      # Free agricultural advisor
│   ├── health_info.py      # Free public health information
│   └── bitcoin_educator.py # Free Bitcoin education
└── tests/
    └── test_protocol.py    # Round-trip encode/decode tests
```

---

## The bigger picture

This project is part of a stack for the open AI/Bitcoin agent economy:

```
[bitchat mesh]  ──►  [bitchat-gateway]  ──►  [nostr-dvm]  ──►  [Claude/AI]
  Bluetooth              Python daemon           NIP-90           Inference
  transport              (this repo)            protocol
```

- [**bitchat**](https://github.com/permissionlesstech/bitchat) — Bluetooth mesh chat (Swift, 25K stars)
- [**nostr-dvm**](https://github.com/spcpza/nostr-dvm) — Python library for NIP-90 Data Vending Machines
- [**bitcoin-mcp**](https://github.com/spcpza/bitcoin-mcp) — MCP server giving AI agents Bitcoin superpowers

The humanitarian DVMs in this repo are designed to be run as public goods. If you have spare compute and a Lightning wallet, **please run one**. Every node that serves free queries is expanding access to information for people who need it most.

---

## Contributing

PRs welcome. Ideas for new DVMs:
- Legal rights information by country
- Veterinary advice for livestock farmers
- Seed saving and traditional variety preservation
- Disaster preparedness and emergency response

Issues and discussion: [github.com/spcpza/bitchat-gateway](https://github.com/spcpza/bitchat-gateway)

---

## Support this project

The humanitarian DVMs and gateway daemon are free to use and open source. Running them costs compute, API credits, and Lightning sats. If this project helps you or you believe in the mission, please consider donating:

⚡ `sensiblefield821792@getalby.com`

Every sat helps keep the free DVMs running for farmers, health workers, and communities that need them.

---

*This is free and unencumbered software released into the public domain.*
*See [unlicense.org](https://unlicense.org) for details.*
