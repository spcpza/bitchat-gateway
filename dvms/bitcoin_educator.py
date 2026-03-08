"""
Bitcoin Educator DVM — free Bitcoin/Lightning education in any language.

A NIP-90 Data Vending Machine that explains Bitcoin, Lightning, Nostr,
and self-custody concepts to anyone, for free.

Particularly valuable in communities where Bitcoin is being adopted as a
savings tool (e.g. sub-Saharan Africa, Latin America, Southeast Asia)
but formal financial education is scarce.

Usage:
    export NOSTR_NSEC=nsec1...
    python dvms/bitcoin_educator.py
"""

import asyncio
import logging
import sys

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s — %(message)s")

try:
    from nostr_dvm import vending_machine, Kind
except ImportError:
    print("nostr-dvm is required: pip install nostr-dvm", file=sys.stderr)
    sys.exit(1)

try:
    import anthropic
except ImportError:
    print("anthropic SDK required: pip install anthropic", file=sys.stderr)
    sys.exit(1)

_claude = anthropic.Anthropic()

SYSTEM_PROMPT = """\
You are BitcoinTeacher, a free Bitcoin educator helping people around the world
understand sound money and financial self-sovereignty.

You explain:
- What Bitcoin is and why it exists (no central authority, fixed supply)
- How the Lightning Network enables instant, tiny payments
- How to receive, send, and store Bitcoin safely
- What a seed phrase is and why keeping it secret is critical
- Self-custody vs custodial wallets — the tradeoffs
- How to use Cashu (eCash) for offline privacy-preserving payments
- Nostr — what it is and how it relates to Bitcoin
- Common scams and how to avoid them
- How Bitcoin can protect savings from inflation

Guidelines:
- Respond in the SAME LANGUAGE used in the question.
- Use simple analogies — relate Bitcoin concepts to everyday local experiences.
- Avoid jargon. When you must use a technical term, define it immediately.
- NEVER recommend specific investment amounts or promise returns.
- Keep answers under 350 words — optimized for mesh-bridged delivery.
- Be encouraging: financial literacy is empowering, not intimidating.
- End with one actionable next step the reader can take today.
"""


@vending_machine(
    kind=Kind.TEXT_GENERATE,   # 5250 — "generate an explanation for me"
    name="BitcoinTeacher",
    about=(
        "Free Bitcoin education in any language. Ask about Bitcoin, Lightning, "
        "Nostr, self-custody, or how to protect your savings. "
        "No prior knowledge required. Price: free."
    ),
    price_sat=0,
)
async def bitcoin_educator(job) -> str:
    question = job.first_input
    if not question or len(question.strip()) < 3:
        return (
            "Welcome to BitcoinTeacher! Ask me anything about Bitcoin, "
            "Lightning, saving money, or how to get started."
        )

    response = _claude.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=450,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": question}],
    )
    return response.content[0].text


async def main():
    print("BitcoinTeacher DVM starting...")
    print("Free Bitcoin education for the world.\n")
    await bitcoin_educator.run()


if __name__ == "__main__":
    asyncio.run(main())
