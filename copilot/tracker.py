"""A plain CSV pipeline tracker you can open in Excel or Google Sheets."""
from __future__ import annotations

import csv
from collections import Counter
from datetime import date
from pathlib import Path

FIELDS = ["date", "company", "role", "fit", "status", "link", "notes"]
STATUSES = ["saved", "applied", "interview", "offer", "rejected", "withdrawn"]


def _read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def add(path: Path, company: str, role: str, fit: float, status: str = "applied",
        link: str = "", notes: str = "", day: date | None = None) -> dict:
    if status not in STATUSES:
        raise ValueError(f"status must be one of {STATUSES}")
    rows = _read(path)
    dup = next((r for r in rows if r["company"].lower() == company.lower() and r["role"].lower() == role.lower()), None)
    if dup:
        raise ValueError(f"already tracked on {dup['date']} with status '{dup['status']}'")
    row = {"date": (day or date.today()).isoformat(), "company": company, "role": role,
           "fit": f"{fit:g}", "status": status, "link": link, "notes": notes}
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)
    return row


def update_status(path: Path, company: str, status: str) -> int:
    if status not in STATUSES:
        raise ValueError(f"status must be one of {STATUSES}")
    rows = _read(path)
    n = 0
    for r in rows:
        if r["company"].lower() == company.lower():
            r["status"], n = status, n + 1
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    return n


def list_rows(path: Path, status: str | None = None, company: str | None = None) -> list[dict]:
    rows = _read(path)
    if status:
        rows = [r for r in rows if r["status"] == status]
    if company:
        rows = [r for r in rows if company.lower() in r["company"].lower()]
    return rows


def stats(path: Path) -> dict:
    rows = _read(path)
    by = Counter(r["status"] for r in rows)
    applied = sum(by[s] for s in ["applied", "interview", "offer", "rejected"])
    return {
        "total": len(rows), "by_status": dict(by),
        "interview_rate_pct": round(100 * (by["interview"] + by["offer"]) / applied, 1) if applied else 0.0,
    }
