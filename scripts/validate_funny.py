#!/usr/bin/env python3
"""Validate a Friday funny post: content/funny/<ISO week>.json.

Checks the shape, the length limits Instagram and Threads impose, and the
freshness rules: the story is at most a year old and has a development from
the last 45 days.

Usage: python scripts/validate_funny.py content/funny/2026-W49.json
"""
import datetime as dt
import json
import re
import sys
from pathlib import Path

path = Path(sys.argv[1] if len(sys.argv) > 1 else "")
errors = []
err = errors.append
try:
    f = json.loads(path.read_text(encoding="utf-8"))
except Exception as e:  # noqa: BLE001
    print(f"FAIL: cannot read {path}: {e}")
    sys.exit(1)


def date(s, where):
    try:
        return dt.date.fromisoformat(s)
    except (TypeError, ValueError):
        err(f"{where} must be an ISO date (YYYY-MM-DD)")
        return None


wk = f.get("week", "")
if not re.fullmatch(r"\d{4}-W\d{2}", wk) or path.stem != wk:
    err("week must look like 2026-W49 and match the file name")
    friday = dt.date.today()
else:
    y, w = wk.split("-W")
    friday = dt.date.fromisocalendar(int(y), int(w), 5)

st, jk = f.get("story", {}), f.get("joke", {})
for k in ("title", "date", "recentDate", "summary", "recentContext", "sources"):
    if not st.get(k):
        err(f"story.{k} is required")
for k in ("hook", "setup", "punchline", "caption", "threads"):
    if not jk.get(k):
        err(f"joke.{k} is required")

d0, d1 = date(st.get("date"), "story.date"), date(st.get("recentDate"), "story.recentDate")
if d0 and (friday - d0).days > 365:
    err(f"story.date {d0} is more than a year before {friday}")
if d1 and not (0 <= (friday - d1).days <= 45):
    err(f"story.recentDate {d1} must be within the 45 days before {friday}")
if d0 and d1 and d1 < d0:
    err("story.recentDate is earlier than story.date")

srcs = st.get("sources", [])
if not 2 <= len(srcs) <= 3:
    err("story.sources needs 2 or 3 entries")
for i, s in enumerate(srcs):
    if not all(s.get(k) for k in ("title", "publisher", "date", "url")) or not str(s.get("url", "")).startswith("http"):
        err(f"story.sources[{i}] needs title, publisher, date and an http(s) url")
    date(s.get("date"), f"story.sources[{i}].date")

limits = {"hook": 90, "setup": 170, "punchline": 230, "caption": 1600}
for k, n in limits.items():
    if len(jk.get(k, "")) > n:
        err(f"joke.{k} is {len(jk.get(k, ''))} characters; keep it under {n}")
if len(jk.get("threads", "").encode("utf-8")) > 400:
    err("joke.threads must be at most 400 bytes (the builder adds a 'Via <publishers>' source credit) (Threads counts UTF-8 bytes; emoji cost up to 4)")
for k in ("summary", "recentContext"):
    if len(st.get(k, "")) > 420:
        err(f"story.{k} is too long for a slide; keep it under 420 characters")
tags = jk.get("hashtags", [])
if not isinstance(tags, list) or len(tags) > 4 or any(not str(t).startswith("#") for t in tags):
    err("joke.hashtags: up to 4 strings starting with #")

# Posts carry no branding, and engagement bait makes content ineligible under Meta's
# Content Monetization Policies (Instagram and Threads). Same patterns as social/build_week.py.
BRANDING = re.compile(r"AI\s*Frontier\s*Quest|ai-?frontier-?quest|frontierquest|link in (the )?bio|Boss Battle|#AIFrontierQuest", re.I)
BAIT = re.compile(
    r"\b(comment|reply|drop|post)\b[^.!?\n]{0,25}\b(answers?|below|your (guess|pick|score|answer))\b"
    r"|\btag (a|the|your|someone|a friend)\b"
    r"|\b(like|share|save|repost|follow)\b (this|it|us|if|for more|so)\b"
    r"|\bsmash\b|\bdouble[- ]tap\b|\bvote (with|by)\b|\bin the comments\b", re.I)
for k in ("hook", "setup", "punchline", "caption", "threads"):
    for rx, why in ((BRANDING, "branding (posts carry no app name, handle or 'link in bio')"),
                    (BAIT, "engagement bait (no asking for comments, tags, likes, shares, saves or follows)")):
        m = rx.search(jk.get(k, ""))
        if m:
            err(f"joke.{k} contains {why}: '{m.group(0)}'")
for t in tags:
    if BRANDING.search(str(t)):
        err(f"joke.hashtags: no brand hashtag ({t})")

if errors:
    print(f"FAIL: {len(errors)} problem(s) in {path}")
    for e in errors:
        print(" -", e)
    sys.exit(1)
print(f"OK: {path} - '{st['title']}' ({d0} -> {d1})")
