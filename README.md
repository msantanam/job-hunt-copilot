# Job Hunt Copilot

**Triage job posts in seconds, write cover letters that never lie, and track your pipeline, from the terminal or straight from Claude.**

I built this for my own remote job search from Latin America, where half the "remote" posts are quietly US-only, 8+ years, or not the job the title says. Reading every post in full burns hours. The copilot reads it for you and answers one question: *is this worth applying to, and why?*

## What it does

1. **Extracts the facts that decide fit** from a job post: remote policy, allowed regions, US work authorization, minimum years, tools, salary (normalized to USD/month), language, red flags. Uses Claude with a strict schema, or an offline heuristic.
2. **Scores fit 0 to 10 with reasons**, using *your* rules in a TOML file: hard filters (location-locked, too senior, below your salary floor) and weighted points (title match, tools you use, region, domain). The scoring is plain Python, so the same post always gets the same score.
3. **Writes a short cover letter** that may only use facts you listed in your profile. No invented metrics, tools or employers.
4. **Tracks applications** in a CSV you can open in Sheets, with duplicate protection and an interview-rate stat.
5. **Runs as an MCP server**, so in Claude Desktop or Claude Code you can paste a post and say "score this and track it if it's a 7+".

```
$ python -m copilot score examples/post_automation_latam.txt
AI Automation Specialist @ Brightloop
Fit 10/10 -> APPLY
  +3 title matches target group 1
  +2 tools you use: claude, clickup, hubspot, make, n8n, openai
  +2 open to your region (latam, latin america)
  +1 Spanish is an advantage
  +1 domain: agency, ai, ecommerce, saas
  +1 experience bar within reach
  salary range reaches your ask (up to $4,200/mo)

$ python -m copilot score examples/post_us_senior.txt
Director of Revenue Operations @ Northpeak
Fit 3.5/10 -> SKIP
  x title contains 'director'
  x hybrid role
  x requires US work authorization
  x location-locked to united states
  x needs 8+ years
```

## Quick start

```bash
pip install -r requirements.txt
cp profile.example.toml profile.toml      # edit: your titles, tools, regions, salary floor, facts
python -m copilot score post.txt --offline
ant auth login                            # or set ANTHROPIC_API_KEY, for Claude extraction + letters
python -m copilot score post.txt --letter
python -m copilot track "Brightloop" "AI Automation Specialist" --fit 10 --link https://...
python -m copilot list --status applied
python -m copilot stats
```

Pipe from the clipboard: `pbpaste | python -m copilot score -` (macOS) or `Get-Clipboard | python -m copilot score -` (PowerShell).

## Use it from Claude (MCP)

Add to Claude Desktop's `claude_desktop_config.json` (or `claude mcp add` in Claude Code):

```json
{
  "mcpServers": {
    "job-hunt-copilot": {
      "command": "python",
      "args": ["-m", "copilot.mcp_server"],
      "cwd": "/path/to/job-hunt-copilot",
      "env": { "JHC_PROFILE": "profile.toml", "JHC_TRACKER": "applications.csv" }
    }
  }
}
```

Tools exposed: `score_job_facts`, `score_job_post_quick`, `track_application`, `update_application_status`, `list_applications`, `pipeline_stats`.

The design choice worth noting: with `score_job_facts`, **the host Claude reads the post and fills the schema, and the server only does deterministic scoring and storage**. No second API call, no extra cost, and the judgment rules stay in code you can read and test.

## Design notes

- **LLM for reading, code for deciding.** Extraction is fuzzy work; filtering and scoring are policy. Keeping policy in Python makes it auditable and testable (`tests/test_copilot.py` covers every hard filter).
- **Honesty is enforced in two places.** The letter prompt only receives your `facts` list, and the system prompt forbids claiming anything else.
- **Offline first.** Scoring, tracking and the MCP server work without any API key.

## Layout

```
copilot/
  profile.py     TOML profile loader
  facts.py       JobFacts schema, Claude extraction, offline heuristic
  scoring.py     hard filters + weighted fit score
  letter.py      facts-only cover letter
  tracker.py     CSV pipeline tracker
  mcp_server.py  MCP tools
  cli.py
```

MIT License
