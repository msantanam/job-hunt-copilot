"""MCP server: use the copilot from Claude Desktop, Claude Code or any MCP client.

Claude (the host) reads the job post and fills `JobFacts`; this server does the
deterministic scoring and keeps the tracker. No extra API calls, no extra cost.

    python -m copilot.mcp_server            # stdio transport
"""
from __future__ import annotations

import os
from pathlib import Path

try:  # mcp >= 2
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP

from . import tracker
from .facts import JobFacts, extract_heuristic
from .profile import load_profile
from .scoring import score

PROFILE = Path(os.environ.get("JHC_PROFILE", "profile.toml"))
TRACKER = Path(os.environ.get("JHC_TRACKER", "applications.csv"))

mcp = FastMCP("job-hunt-copilot")


def _verdict(facts: JobFacts) -> dict:
    v = score(facts, load_profile(PROFILE))
    return {"title": facts.title, "company": facts.company, "score": v.score,
            "label": v.label, "blockers": v.blockers, "reasons": v.reasons}


@mcp.tool()
def score_job_facts(facts: JobFacts) -> dict:
    """Score a job against the user's profile. Read the job post yourself and fill every field
    literally from the post (lowercase regions/tools; monthly USD salary; null when unstated)."""
    return _verdict(facts)


@mcp.tool()
def score_job_post_quick(post: str) -> dict:
    """Quick heuristic score from raw job post text. Less accurate than score_job_facts."""
    return _verdict(extract_heuristic(post, load_profile(PROFILE).tools))


@mcp.tool()
def track_application(company: str, role: str, fit: float, status: str = "applied",
                      link: str = "", notes: str = "") -> dict:
    """Add an application to the tracker. Fails if the same company + role is already tracked."""
    return tracker.add(TRACKER, company, role, fit, status, link, notes)


@mcp.tool()
def update_application_status(company: str, status: str) -> str:
    """Set status (saved, applied, interview, offer, rejected, withdrawn) for a company's applications."""
    return f"updated {tracker.update_status(TRACKER, company, status)} row(s)"


@mcp.tool()
def list_applications(status: str | None = None, company: str | None = None) -> list[dict]:
    """List tracked applications, optionally filtered by status or company name."""
    return tracker.list_rows(TRACKER, status, company)


@mcp.tool()
def pipeline_stats() -> dict:
    """Counts by status and interview rate."""
    return tracker.stats(TRACKER)


if __name__ == "__main__":
    mcp.run()
