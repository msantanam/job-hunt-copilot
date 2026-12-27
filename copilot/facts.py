"""Pull the facts that decide fit out of a job post: with Claude, or with a heuristic fallback."""
from __future__ import annotations

import os
import re
from typing import Literal, Optional

from pydantic import BaseModel, Field


class JobFacts(BaseModel):
    title: str
    company: str
    remote: Literal["remote", "hybrid", "onsite", "unknown"]
    allowed_regions: list[str] = Field(description="Where the hire may live, lowercase, e.g. ['latam'] or ['us']; empty if not stated")
    us_work_authorization_required: bool
    min_years_required: Optional[float] = Field(description="Hard minimum years of experience, null if not stated")
    tools_mentioned: list[str] = Field(description="Lowercase tool / platform names")
    domains: list[str] = Field(description="Lowercase industry words: saas, agency, ecommerce, fintech, ai...")
    salary_min_usd_month: Optional[float] = Field(description="Converted to USD per month if a range is stated")
    salary_max_usd_month: Optional[float]
    spanish_required_or_plus: bool
    red_flags: list[str] = Field(description="Things a candidate should know: unpaid test, commission-only, vague role...")


SYSTEM = ("Extract hiring facts from a job post. Be literal: only what the post says or makes unambiguous. "
          "Annual salaries become monthly (divide by 12); hourly becomes monthly at 160 hours.")


def extract_with_claude(post: str, client=None, model: str | None = None) -> JobFacts:
    if client is None:
        import anthropic
        client = anthropic.Anthropic()
    resp = client.messages.parse(
        model=model or os.environ.get("CLAUDE_MODEL", "claude-opus-5-5"),
        max_tokens=4000, system=SYSTEM,
        messages=[{"role": "user", "content": f"<job_post>\n{post}\n</job_post>"}],
        output_format=JobFacts,
    )
    if resp.parsed_output is None:
        raise RuntimeError(f"No facts returned (stop_reason={resp.stop_reason})")
    return resp.parsed_output


_REGIONS = ["latam", "latin america", "americas", "south america", "north america", "europe", "emea",
            "worldwide", "anywhere", "global", "us", "united states", "canada", "mexico", "colombia",
            "brazil", "argentina", "chile", "peru", "ecuador"]
_DOMAINS = ["saas", "agency", "agencies", "ecommerce", "e-commerce", "fintech", "ai", "marketplace", "healthcare"]


def extract_heuristic(post: str, known_tools: list[str]) -> JobFacts:
    """Offline fallback. Cruder than Claude, but good enough to triage a pile of posts."""
    low = post.lower()
    first = next((l.strip() for l in post.splitlines() if l.strip()), "Unknown role")
    title = re.split(r"\s+(?:at|@|-|\|)\s+", first)[0][:80]
    company_m = re.search(r"(?:\bat|@)\s+([A-Z][\w&.\- ]{1,40})", first)
    remote = ("remote" if "remote" in low else "hybrid" if "hybrid" in low
              else "onsite" if re.search(r"on-?site|in office", low) else "unknown")
    regions = [r for r in _REGIONS if re.search(rf"\b{re.escape(r)}\b", low)]
    years = [float(y) for y in re.findall(r"(\d{1,2})\+?\s*(?:years|yrs)", low)]
    sal = [float(s.replace(",", "")) for s in re.findall(r"\$\s?(\d{1,3}(?:,\d{3})+|\d{4,6})", post)]
    if sal and max(sal) > 20000:  # looks annual
        sal = [s / 12 for s in sal]
    return JobFacts(
        title=title, company=company_m.group(1).strip() if company_m else "Unknown",
        remote=remote, allowed_regions=regions,
        us_work_authorization_required=bool(re.search(r"authori[sz]ed to work in the (us|united states)|us citizens? only|green card", low)),
        min_years_required=min(years) if years else None,
        tools_mentioned=[t for t in known_tools if re.search(rf"\b{re.escape(t)}\b", low)],
        domains=sorted({d.replace("agencies", "agency").replace("e-commerce", "ecommerce") for d in _DOMAINS
                        if re.search(rf"\b{re.escape(d)}\b", low)}),
        salary_min_usd_month=min(sal) if sal else None, salary_max_usd_month=max(sal) if sal else None,
        spanish_required_or_plus="spanish" in low,
        red_flags=[f for f, pat in [("commission-based pay", r"commission[- ]only|100% commission"),
                                     ("unpaid test task", r"unpaid (test|trial)")] if re.search(pat, low)],
    )
