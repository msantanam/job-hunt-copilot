"""Deterministic fit score (0-10) with reasons. Same input, same answer, every time."""
from __future__ import annotations

from dataclasses import dataclass, field

from .facts import JobFacts
from .profile import Profile

OPEN_REGIONS = {"worldwide", "anywhere", "global"}


@dataclass
class Verdict:
    score: float
    skip: bool
    reasons: list[str] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)

    @property
    def label(self) -> str:
        if self.skip:
            return "SKIP"
        return "APPLY" if self.score >= 7 else "MAYBE" if self.score >= 5 else "PASS"


def score(f: JobFacts, p: Profile) -> Verdict:
    v = Verdict(0.0, False)
    title = f.title.lower()

    # Hard filters
    hit = next((w for w in p.blocked_title_words if w in title), None)
    if hit:
        v.blockers.append(f"title contains '{hit}'")
    if p.remote_only and f.remote in {"onsite", "hybrid"}:
        v.blockers.append(f"{f.remote} role")
    if f.us_work_authorization_required:
        v.blockers.append("requires US work authorization")
    regions = {r.lower() for r in f.allowed_regions}
    eligible = regions & (set(p.eligible_regions) | OPEN_REGIONS)
    if regions and not eligible:
        v.blockers.append(f"location-locked to {', '.join(sorted(regions))}")
    if f.min_years_required and f.min_years_required > p.max_years_required:
        v.blockers.append(f"needs {f.min_years_required:g}+ years")
    if f.salary_max_usd_month and p.salary_floor and f.salary_max_usd_month < p.salary_floor:
        v.blockers.append(f"pays at most ${f.salary_max_usd_month:,.0f}/mo, below your floor")
    v.skip = bool(v.blockers)

    # Points
    for i, group in enumerate(p.title_groups):
        if any(w in title for w in group):
            pts = max(3 - 0.5 * i, 1.5)
            v.score += pts
            v.reasons.append(f"+{pts:g} title matches target group {i + 1}")
            break
    tools = sorted(set(f.tools_mentioned) & set(p.tools))
    if tools:
        pts = 2 if len(tools) >= 2 else 1
        v.score += pts
        v.reasons.append(f"+{pts} tools you use: {', '.join(tools)}")
    if eligible:
        v.score += 2
        v.reasons.append(f"+2 open to your region ({', '.join(sorted(eligible))})")
    elif f.remote == "remote" and not regions:
        v.score += 1
        v.reasons.append("+1 remote, region not stated")
    if f.spanish_required_or_plus and any(l.lower() == "spanish" for l in p.languages):
        v.score += 1
        v.reasons.append("+1 Spanish is an advantage")
    doms = sorted(set(f.domains) & set(p.bonus_domains))
    if doms:
        v.score += 1
        v.reasons.append(f"+1 domain: {', '.join(doms)}")
    if f.min_years_required is None or f.min_years_required <= p.years_experience:
        v.score += 1
        v.reasons.append("+1 experience bar within reach")
    if f.salary_max_usd_month and p.salary_ask and f.salary_max_usd_month >= p.salary_ask:
        v.reasons.append(f"salary range reaches your ask (up to ${f.salary_max_usd_month:,.0f}/mo)")
    for flag in f.red_flags:
        v.reasons.append(f"watch out: {flag}")
    v.score = min(v.score, 10.0)
    return v
