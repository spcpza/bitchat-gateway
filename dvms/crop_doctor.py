"""
Crop Doctor DVM — free agricultural advisory service on Nostr.

A NIP-90 Data Vending Machine that provides AI-powered crop disease diagnosis
and agricultural advice.  Free to use (price_sat=0).

Designed to run as a public good accessible to farmers in the developing world
via any Nostr client or via the bitchat Bluetooth mesh gateway.

Usage:
    export NOSTR_NSEC=nsec1...
    python dvms/crop_doctor.py

The DVM listens for kind-5202 (text classify) job requests on Nostr and
returns structured agricultural advice in the same language as the question.

Kinds supported:
    5202  TEXT_CLASSIFY — "classify this crop symptom description"
    5100  TEXT_SUMMARIZE — "summarize this agricultural situation"
    5250  TEXT_GENERATE — "generate treatment plan for this crop problem"
"""

import asyncio
import logging
import os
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
You are CropDoctor, a free agricultural advisor helping subsistence farmers and
smallholders in the developing world. You have expertise in:

- Crop disease identification and treatment
- Pest management (preferring low-cost, locally available solutions)
- Soil health and fertility improvement
- Weather-resilient farming practices
- Post-harvest storage and loss reduction

Guidelines:
- Respond in the SAME LANGUAGE the farmer used in their question.
- Be concrete and actionable. Name specific treatments, quantities, timing.
- Prioritize solutions using locally available materials over expensive inputs.
- When internet is not available (mesh-bridged query), keep answers under 500 words.
- If you cannot diagnose from the description alone, ask 1-2 clarifying questions.
- Always end with a one-sentence summary starting with "Summary: ".
- NEVER recommend anything that could harm the farmer financially or physically.
"""


async def advise_farmer(job) -> str:
    question = job.first_input
    if not question or len(question.strip()) < 5:
        return "Please describe your crop problem in more detail."

    response = _claude.messages.create(
        model="claude-haiku-4-5-20251001",   # fast + cheap for high query volume
        max_tokens=600,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": question}],
    )
    return response.content[0].text


@vending_machine(
    kind=Kind.TEXT_CLASSIFY,   # 5202 — closest to "classify this crop problem"
    name="CropDoctor",
    about=(
        "Free AI agricultural advisor for farmers. Describe your crop problem "
        "in any language and get practical, locally-sourced treatment advice. "
        "Price: free. Runs as a public good."
    ),
    price_sat=0,   # free
)
async def crop_doctor(job):
    return await advise_farmer(job)


# Also register for TEXT_GENERATE so farmers can request full treatment plans
@vending_machine(
    kind=Kind.TEXT_GENERATE,   # 5250
    name="CropDoctor (plan)",
    about="Free AI crop treatment plan generator. Describe your situation for a step-by-step action plan.",
    price_sat=0,
)
async def crop_doctor_plan(job):
    return await advise_farmer(job)


async def main():
    print("CropDoctor DVM starting...")
    print("Accepting queries at 0 sats — running as a public good.\n")
    # Run both DVM kinds concurrently
    await asyncio.gather(
        crop_doctor.run(),
        crop_doctor_plan.run(),
    )


if __name__ == "__main__":
    asyncio.run(main())
