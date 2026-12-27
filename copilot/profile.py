from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Profile:
    name: str
    location: str
    years_experience: float
    languages: list[str]
    summary: str
    salary_floor: float
    salary_ask: float
    facts: list[str]
    title_groups: list[list[str]]
    tools: list[str]
    bonus_domains: list[str]
    blocked_title_words: list[str]
    max_years_required: float
    remote_only: bool
    eligible_regions: list[str]


def load_profile(path: Path) -> Profile:
    d = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    c, t, f = d["candidate"], d["targets"], d["filters"]
    return Profile(
        name=c["name"], location=c["location"], years_experience=c["years_experience"],
        languages=c.get("languages", []), summary=c.get("summary", ""),
        salary_floor=c.get("salary_floor_usd_month", 0), salary_ask=c.get("salary_ask_usd_month", 0),
        facts=c.get("facts", []),
        title_groups=[[w.lower() for w in g] for g in t["titles"]],
        tools=[x.lower() for x in t.get("tools", [])],
        bonus_domains=[x.lower() for x in t.get("bonus_domains", [])],
        blocked_title_words=[x.lower() for x in f.get("blocked_title_words", [])],
        max_years_required=f.get("max_years_required", 99),
        remote_only=f.get("remote_only", True),
        eligible_regions=[x.lower() for x in f.get("eligible_regions", [])],
    )
