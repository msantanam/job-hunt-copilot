"""Cover letters that only claim what's in your profile."""
from __future__ import annotations

import os

from .facts import JobFacts
from .profile import Profile

SYSTEM = """You write short cover letters for a job seeker.
Hard rules:
- Use ONLY the facts listed under <facts>. Do not add employers, numbers, tools or achievements that are not there.
- If the job asks for something the candidate lacks, don't claim it; you may show eagerness to learn it.
- Under 180 words, 3 short paragraphs, no em-dashes, no cliches ("passionate", "proven track record", "synergy").
- Open with why this specific role fits, close with a simple ask for a conversation."""


def write_letter(post: str, facts: JobFacts, p: Profile, client=None, model: str | None = None) -> str:
    if client is None:
        import anthropic
        client = anthropic.Anthropic()
    profile_block = "\n".join(f"- {x}" for x in p.facts)
    resp = client.messages.create(
        model=model or os.environ.get("CLAUDE_MODEL", "claude-opus-5-5"),
        max_tokens=2000, system=SYSTEM,
        messages=[{"role": "user", "content": (
            f"Candidate: {p.name}, {p.location}. {p.summary}\n<facts>\n{profile_block}\n</facts>\n\n"
            f"Role: {facts.title} at {facts.company}\n<job_post>\n{post}\n</job_post>\n\nWrite the letter."
        )}],
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError("Claude declined to write this letter")
    return "".join(b.text for b in resp.content if b.type == "text").strip()
