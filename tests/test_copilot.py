from pathlib import Path
from types import SimpleNamespace

import pytest

from copilot import tracker
from copilot.facts import JobFacts, extract_heuristic
from copilot.letter import write_letter
from copilot.profile import load_profile
from copilot.scoring import score

ROOT = Path(__file__).parent.parent
PROFILE = load_profile(ROOT / "profile.example.toml")


def facts(**kw):
    base = dict(title="Automation Specialist", company="X", remote="remote", allowed_regions=["latam"],
                us_work_authorization_required=False, min_years_required=3, tools_mentioned=["n8n", "zapier"],
                domains=["saas"], salary_min_usd_month=3000, salary_max_usd_month=4000,
                spanish_required_or_plus=True, red_flags=[])
    base.update(kw)
    return JobFacts(**base)


def test_strong_fit_scores_high():
    v = score(facts(), PROFILE)
    assert not v.skip and v.score == 10 and v.label == "APPLY"


@pytest.mark.parametrize("kw,blocker", [
    ({"allowed_regions": ["us"]}, "location-locked"),
    ({"us_work_authorization_required": True}, "US work authorization"),
    ({"title": "Director of Operations"}, "director"),
    ({"remote": "hybrid"}, "hybrid"),
    ({"min_years_required": 10}, "10+ years"),
    ({"salary_max_usd_month": 1500}, "below your floor"),
])
def test_hard_filters(kw, blocker):
    v = score(facts(**kw), PROFILE)
    assert v.skip and v.label == "SKIP"
    assert any(blocker in b for b in v.blockers)


def test_worldwide_always_eligible():
    assert not score(facts(allowed_regions=["worldwide"]), PROFILE).skip


def test_heuristic_on_examples():
    good = extract_heuristic((ROOT / "examples/post_automation_latam.txt").read_text(), PROFILE.tools)
    assert good.remote == "remote" and "latam" in good.allowed_regions
    assert {"n8n", "make", "hubspot", "clickup", "claude"} <= set(good.tools_mentioned)
    assert good.salary_max_usd_month == 4200 and good.min_years_required == 3
    assert score(good, PROFILE).label == "APPLY"

    bad = extract_heuristic((ROOT / "examples/post_us_senior.txt").read_text(), PROFILE.tools)
    v = score(bad, PROFILE)
    assert v.skip and len(v.blockers) >= 3


def test_letter_prompt_contains_only_profile_facts():
    seen = {}

    def create(**kw):
        seen.update(kw)
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text="Hi there")])

    fake = SimpleNamespace(messages=SimpleNamespace(create=create))
    out = write_letter("post", facts(), PROFILE, client=fake, model="m")
    assert out == "Hi there"
    assert "ONLY the facts" in seen["system"]
    assert PROFILE.facts[0] in seen["messages"][0]["content"]


def test_tracker_roundtrip_and_dedupe(tmp_path):
    p = tmp_path / "apps.csv"
    tracker.add(p, "Acme", "Ops Manager", 8)
    tracker.add(p, "Beta", "PM", 7, status="saved")
    with pytest.raises(ValueError, match="already tracked"):
        tracker.add(p, "acme", "ops manager", 8)
    assert tracker.update_status(p, "Acme", "interview") == 1
    s = tracker.stats(p)
    assert s["total"] == 2 and s["by_status"]["interview"] == 1 and s["interview_rate_pct"] == 100.0


def test_mcp_server_registers_tools():
    import asyncio
    from copilot import mcp_server
    names = {t.name for t in asyncio.run(mcp_server.mcp.list_tools())}
    assert {"score_job_facts", "track_application", "pipeline_stats"} <= names
