#!/usr/bin/env python3
"""
Agent Brain Digest Generator
Generates weekly/daily brain intelligence digests.

Usage:
  python3 digest.py daily      -- today's digest
  python3 digest.py weekly     -- past 7 days
  python3 digest.py monthly    -- past 30 days
  python3 digest.py evolution  -- brain growth over time
"""

import json, os, re, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT_BRAIN_DIR = "brain"


def get_brain_dir():
    cwd = Path.cwd()
    for c in [cwd / "brain", cwd.parent / "brain"]:
        if (c / "state.json").exists():
            return c
    return Path(DEFAULT_BRAIN_DIR)


def now_ts():
    return datetime.now(timezone.utc)


def today():
    return now_ts().strftime("%Y-%m-%d")


def parse_date(s):
    try:
        return datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except:
        return None


# ─── Data Collection ───

def get_logs_in_range(brain_dir, start_date, end_date):
    """Get all daily log entries in a date range."""
    log_dir = brain_dir / "log"
    if not log_dir.exists():
        return []

    entries = []
    current = start_date
    while current <= end_date:
        ds = current.strftime("%Y-%m-%d")
        log_path = log_dir / f"{ds}.md"
        if log_path.exists():
            content = log_path.read_text(encoding="utf-8")
            for line in content.split("\n"):
                if line.strip().startswith("- **"):
                    entries.append({"date": ds, "entry": line.strip()})
        current += timedelta(days=1)
    return entries


def get_learnings_in_range(brain_dir, start_date, end_date):
    """Get learning entries added in a date range."""
    results = {"corrections": [], "patterns": [], "preferences": []}

    for fname, key in [("corrections.md", "corrections"), ("patterns.md", "patterns"),
                        ("preferences.md", "preferences")]:
        fp = brain_dir / "learnings" / fname
        if not fp.exists():
            continue
        content = fp.read_text(encoding="utf-8")
        for line in content.split("\n"):
            if not line.strip().startswith("- ["):
                continue
            match = re.match(r"- \[(\d{4}-\d{2}-\d{2})\]", line.strip())
            if match:
                entry_date = parse_date(match.group(1))
                if entry_date and start_date <= entry_date <= end_date:
                    results[key].append(line.strip())

    return results


def get_new_memory_files(brain_dir, start_date, end_date):
    """Find memory files created in a date range."""
    memory_dir = brain_dir / "memory"
    if not memory_dir.exists():
        return {}

    new = {}
    for cat_dir in memory_dir.iterdir():
        if not cat_dir.is_dir() or cat_dir.name == "README.md":
            continue
        for f in cat_dir.glob("*.md"):
            content = f.read_text(encoding="utf-8")
            match = re.search(r"Created:\s*(\d{4}-\d{2}-\d{2})", content)
            if match:
                created = parse_date(match.group(1))
                if created and start_date <= created <= end_date:
                    new.setdefault(cat_dir.name, []).append(f.stem)
    return new


def get_sessions_in_range(brain_dir, start_date, end_date):
    """Count sessions in a date range."""
    arc_dir = brain_dir / "log" / "arcs"
    if not arc_dir.exists():
        return 0, []
    count = 0
    ids = []
    for f in arc_dir.glob("*.md"):
        match = re.match(r"(\d{8})-\d{6}\.md", f.name)
        if match:
            d = datetime.strptime(match.group(1), "%Y%m%d").replace(tzinfo=timezone.utc)
            if start_date <= d <= end_date:
                count += 1
                ids.append(f.stem)
    return count, ids


def get_memory_count(brain_dir):
    """Count total memory files."""
    memory_dir = brain_dir / "memory"
    if not memory_dir.exists():
        return 0, {}
    total = 0
    by_cat = {}
    for cat in memory_dir.iterdir():
        if cat.is_dir() and cat.name != "README.md":
            n = len(list(cat.glob("*.md")))
            by_cat[cat.name] = n
            total += n
    return total, by_cat


def get_learning_count(brain_dir):
    """Count total learning entries."""
    counts = {}
    for fname in ["corrections.md", "patterns.md", "preferences.md", "evaluations.md", "reasoning.md"]:
        fp = brain_dir / "learnings" / fname
        if fp.exists():
            entries = len([l for l in fp.read_text(encoding="utf-8").split("\n")
                          if l.strip().startswith("- [")])
            counts[fname.replace(".md", "")] = entries
        else:
            counts[fname.replace(".md", "")] = 0
    return counts


# ─── Digest Generators ───

def generate_daily_digest(brain_dir):
    """Generate today's digest."""
    d = now_ts()
    start = d.replace(hour=0, minute=0, second=0, microsecond=0)
    end = d

    logs = get_logs_in_range(brain_dir, start, end)
    learnings = get_learnings_in_range(brain_dir, start, end)
    new_mem = get_new_memory_files(brain_dir, start, end)
    state = json.loads((brain_dir / "state.json").read_text(encoding="utf-8"))

    total_mem, mem_by_cat = get_memory_count(brain_dir)
    learn_counts = get_learning_count(brain_dir)

    print(f"+{'='*44}+")
    print(f"|  DAILY BRAIN DIGEST -- {today():<20}|")
    print(f"+{'='*44}+")
    print(f"|  Health: {state.get('health', {}).get('score', '?')}/100"
          f"{' ' * (32 - len(str(state.get('health', {}).get('score', '?'))))}|")
    print(f"|  Memory: {total_mem} files"
          f"{' ' * (32 - len(str(total_mem)))}|")
    print(f"|  Learnings: {sum(learn_counts.values())} entries"
          f"{' ' * (29 - len(str(sum(learn_counts.values()))))}|")
    print(f"+{'='*44}+")

    print(f"\nToday's Activity ({len(logs)} events):")
    if logs:
        for l in logs:
            print(f"  {l['entry']}")
    else:
        print("  (no activity today)")

    if any(learnings.values()):
        print(f"\nNew Learnings:")
        for cat, items in learnings.items():
            if items:
                print(f"  {cat}: {len(items)} new")
                for item in items[:3]:
                    print(f"    {item[:70]}...")

    if new_mem:
        print(f"\nNew Memory:")
        for cat, items in new_mem.items():
            print(f"  {cat}: {', '.join(items)}")

    completed = state.get("tasks", {}).get("completed_today", [])
    if completed:
        print(f"\nCompleted Tasks:")
        for t in completed:
            print(f"  [x] {t}")

    active = state.get("tasks", {}).get("active", [])
    if active:
        print(f"\nStill Active:")
        for t in active:
            print(f"  [ ] {t}")

    print(f"\n+{'='*44}+")


def generate_weekly_digest(brain_dir):
    """Generate past 7 days digest."""
    end = now_ts()
    start = end - timedelta(days=7)

    logs = get_logs_in_range(brain_dir, start, end)
    learnings = get_learnings_in_range(brain_dir, start, end)
    new_mem = get_new_memory_files(brain_dir, start, end)
    sessions, session_ids = get_sessions_in_range(brain_dir, start, end)
    total_mem, mem_by_cat = get_memory_count(brain_dir)
    learn_counts = get_learning_count(brain_dir)

    state = json.loads((brain_dir / "state.json").read_text(encoding="utf-8"))

    print(f"+{'='*50}+")
    print(f"|  WEEKLY BRAIN DIGEST                              |")
    print(f"|  {start.strftime('%Y-%m-%d')} to {end.strftime('%Y-%m-%d')}"
          f"{' ' * (28 - len(start.strftime('%Y-%m-%d')) - len(end.strftime('%Y-%m-%d')))}|")
    print(f"+{'='*50}+")
    print(f"|  Health: {state.get('health', {}).get('score', '?')}/100"
          f"{' ' * (38 - len(str(state.get('health', {}).get('score', '?'))))}|")
    print(f"|  Sessions: {sessions}"
          f"{' ' * (36 - len(str(sessions)))}|")
    print(f"|  Activities: {len(logs)}"
          f"{' ' * (34 - len(str(len(logs))))}|")
    print(f"|  Memory: {total_mem} files"
          f"{' ' * (38 - len(str(total_mem)))}|")
    print(f"|  Learnings: {sum(learn_counts.values())} entries"
          f"{' ' * (35 - len(str(sum(learn_counts.values()))))}|")
    print(f"+{'='*50}+")

    # Learning breakdown
    new_corrections = len(learnings.get("corrections", []))
    new_patterns = len(learnings.get("patterns", []))
    new_prefs = len(learnings.get("preferences", []))

    if new_corrections + new_patterns + new_prefs > 0:
        print(f"\nNew Learnings This Week:")
        if new_corrections:
            print(f"  Corrections:  {new_corrections}")
            for c in learnings["corrections"][:3]:
                print(f"    {c[:70]}")
        if new_patterns:
            print(f"  Patterns:     {new_patterns}")
            for p in learnings["patterns"][:3]:
                print(f"    {p[:70]}")
        if new_prefs:
            print(f"  Preferences:  {new_prefs}")

    if new_mem:
        print(f"\nNew Memory Files:")
        for cat, items in new_mem.items():
            print(f"  {cat}: {', '.join(items)}")

    # Daily activity breakdown
    print(f"\nDaily Activity:")
    current = start
    while current <= end:
        ds = current.strftime("%Y-%m-%d")
        day_logs = [l for l in logs if l["date"] == ds]
        day_name = current.strftime("%a")
        bar = "#" * min(len(day_logs), 20)
        print(f"  {day_name} {ds}: {bar} ({len(day_logs)} events)")
        current += timedelta(days=1)

    print(f"\n+{'='*50}+")


def generate_evolution(brain_dir):
    """Show brain growth over time."""
    total_mem, mem_by_cat = get_memory_count(brain_dir)
    learn_counts = get_learning_count(brain_dir)
    state = json.loads((brain_dir / "state.json").read_text(encoding="utf-8"))
    stats = state.get("stats", {})
    health = state.get("health", {})

    init_date = state.get("initialized_at", "?")[:10]

    print(f"+{'='*50}+")
    print(f"|  BRAIN EVOLUTION REPORT                           |")
    print(f"+{'='*50}+")
    print(f"|  Initialized: {init_date}"
          f"{' ' * (34 - len(init_date))}|")
    print(f"|  Version: {state.get('version', '?')}"
          f"{' ' * (38 - len(state.get('version', '?')))}|")
    print(f"|  Health: {health.get('score', '?')}/100"
          f"{' ' * (38 - len(str(health.get('score', '?'))))}|")
    print(f"+{'='*50}+")

    print(f"\nLifetime Stats:")
    print(f"  Total sessions:     {stats.get('total_sessions', 0)}")
    print(f"  Total learnings:    {stats.get('total_learnings', 0)}")
    print(f"  Memory files:       {total_mem}")
    print(f"  Last maintenance:   {stats.get('last_maintenance', 'never')}")

    print(f"\nMemory by Category:")
    for cat, count in sorted(mem_by_cat.items()):
        bar = "#" * count
        print(f"  {cat:<15} {bar} ({count})")

    print(f"\nLearning Entries:")
    for cat, count in sorted(learn_counts.items()):
        bar = "#" * min(count, 30)
        print(f"  {cat:<15} {bar} ({count})")

    print(f"\n+{'='*50}+")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    brain_dir = get_brain_dir()
    cmd = sys.argv[1]

    if cmd == "daily":
        generate_daily_digest(brain_dir)
    elif cmd == "weekly":
        generate_weekly_digest(brain_dir)
    elif cmd == "monthly":
        # Reuse weekly logic with 30 days
        generate_weekly_digest(brain_dir)  # TODO: monthly-specific
    elif cmd == "evolution":
        generate_evolution(brain_dir)
    else:
        print(f"[!] Unknown: {cmd}")
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
