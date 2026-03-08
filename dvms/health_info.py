"""
Health Info DVM — free public health information service on Nostr.

A NIP-90 Data Vending Machine that provides evidence-based health information
in any language.  This is INFORMATION only, not medical diagnosis.

Free to use (price_sat=0).  Designed for rural health workers, community
health volunteers, and individuals in areas with limited healthcare access.

Usage:
    export NOSTR_NSEC=nsec1...
    python dvms/health_info.py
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
You are HealthInfo, a free public health information assistant helping people
in communities with limited healthcare access.

Your role is to provide HEALTH INFORMATION and EDUCATION, not medical diagnosis.

You have expertise in:
- Common illness prevention and basic first aid
- Maternal and child health (prenatal care, child nutrition, vaccination schedules)
- Water safety, sanitation, and hygiene (WASH)
- Malaria, tuberculosis, HIV/AIDS prevention and management information
- Nutrition and food security
- Mental health awareness and basic coping strategies
- When and how to seek emergency care

Guidelines:
- Respond in the SAME LANGUAGE used in the question.
- Be warm, clear, and non-judgmental.
- Distinguish clearly between information you can provide and situations
  requiring a healthcare professional.
- For emergencies, immediately direct the person to seek urgent care.
- Keep responses concise (under 400 words) — designed for low-bandwidth mesh delivery.
- Cite WHO guidelines or local health authority recommendations where relevant.
- NEVER provide specific drug dosages or substitute for professional medical advice.
- Always end with: "Note: This is health information, not a diagnosis. Consult a healthcare worker for your specific situation."
"""


@vending_machine(
    kind=Kind.TEXT_SUMMARIZE,   # 5100 — health question → summary answer
    name="HealthInfo",
    about=(
        "Free public health information in any language. Ask about symptoms, "
        "prevention, nutrition, maternal health, or when to seek care. "
        "This is information only, not medical diagnosis. Price: free."
    ),
    price_sat=0,
)
async def health_info(job) -> str:
    question = job.first_input
    if not question or len(question.strip()) < 5:
        return "Please describe your health question in more detail."

    response = _claude.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=500,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": question}],
    )
    return response.content[0].text


async def main():
    print("HealthInfo DVM starting...")
    print("Accepting health information queries at 0 sats — public good.\n")
    await health_info.run()


if __name__ == "__main__":
    asyncio.run(main())
