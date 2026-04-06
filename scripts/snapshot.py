#!/usr/bin/env python3
"""
Agent Brain Snapshot - Generates a comprehensive brain status report.
Usage: python3 snapshot.py [--brain-dir PATH] [--format text|json|md]
"""

import json, re, sys
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_BRAIN_DIR = "brain"

class BrainSnapshot:
    def __init__(self, brain_dir):
        self.brain_dir = brain_dir
        self.now = datetime.now(timezone.utc)
        self.today = self.now.strftime("%Y-%m-%d")

    def load_json(self, fn):
        p = self.brain_dir / fn
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    def get_memory_summary(self):
        out = {}
        md = self.brain_dir / "memory"
        if not md.exists():
            return out
        for d in sorted(md.iterdir()):
            if d.is_dir() and d.name != "README.md":
                files = [f.stem for f in sorted(d.glob("*.md"))]
                if files:
                    out[d.name] = files
        return out

    def get_recent_learnings(self, limit=10):
        p = self.brain_dir / "learnings" / "corrections.md"
        if not p.exists():
            return []
        lines = [l.strip() for l in p.read_text(encoding="utf-8").split("\n") if l.strip().startswith("- [")]
        return lines[-limit:]

    def get_high_confidence_patterns(self):
        p = self.brain_dir / "learnings" / "patterns.md"
        if not p.exists():
            return []
        return [l.strip() for l in p.read_text(encoding="utf-8").split("\n") if "confidence: high" in l]

    def generate_text(self):
        state = self.load_json("state.json")
        memory = self.get_memory_summary()
        recent = self.get_recent_learnings(5)
        patterns = self.get_high_confidence_patterns()
        health = state.get("health", {})
        score = health.get("score", "?")
        issues = health.get("issues", [])
        stats = state.get("stats", {})
        session = state.get("session", {})
        tasks = state.get("tasks", {})

        lines = [
            "+==============================================+",
            "|          AGENT BRAIN SNAPSHOT                 |",
            "+==============================================+",
            f"|  Date: {self.today:<37}|",
            f"|  Health Score: {score}/100{' ' * (24 - len(str(score)))}|",
            f"|  Version: {state.get('version', '?'):<33}|",
            "+==============================================+",
            "",
            "MEMORY",
            "-" * 40,
        ]
        if memory:
            for cat, entities in memory.items():
                lines.append(f"  {cat}: {', '.join(entities)}")
        else:
            lines.append("  (empty)")
        lines += [
            "",
            "STATS",
            "-" * 40,
            f"  Sessions:      {stats.get('total_sessions', 0)}",
            f"  Learnings:     {stats.get('total_learnings', 0)}",
            f"  Memory Files:  {stats.get('memory_files', 0)}",
            f"  Last Maint:    {stats.get('last_maintenance', 'never')}",
            "",
        ]
        if recent:
            lines += ["RECENT LEARNINGS", "-" * 40]
            for e in recent[-5:]:
                lines.append(f"  {e}")
            lines.append("")
        if patterns:
            lines += ["CONFIRMED PATTERNS", "-" * 40]
            for p in patterns[:5]:
                lines.append(f"  {p}")
            lines.append("")
        if session.get("current_focus"):
            lines += [f"CURRENT FOCUS: {session['current_focus']}", ""]
        active = tasks.get("active", [])
        if active:
            lines += ["ACTIVE TASKS", "-" * 40]
            for t in active:
                lines.append(f"  [ ] {t}")
            lines.append("")
        if issues:
            lines += ["ISSUES", "-" * 40]
            for i in issues:
                lines.append(f"  ! {i}")
            lines.append("")
        lines.append("+==============================================+")
        return "\n".join(lines)

    def generate_markdown(self):
        state = self.load_json("state.json")
        memory = self.get_memory_summary()
        recent = self.get_recent_learnings(10)
        patterns = self.get_high_confidence_patterns()
        health = state.get("health", {})
        stats = state.get("stats", {})
        lines = [
            f"# Agent Brain Snapshot -- {self.today}",
            "",
            f"**Health:** {health.get('score', '?')}/100 | "
            f"**Sessions:** {stats.get('total_sessions', 0)} | "
            f"**Learnings:** {stats.get('total_learnings', 0)} | "
            f"**Memory:** {stats.get('memory_files', 0)}",
            "",
        ]
        if memory:
            lines.append("## Memory")
            for cat, ents in memory.items():
                lines.append(f"**{cat}:** {', '.join(ents)}")
            lines.append("")
        if recent:
            lines += ["## Recent Learnings", ""]
            lines.extend(recent)
            lines.append("")
        if patterns:
            lines += ["## Confirmed Patterns", ""]
            lines.extend(patterns)
            lines.append("")
        issues = health.get("issues", [])
        if issues:
            lines += ["## Issues", ""]
            for i in issues:
                lines.append(f"- {i}")
            lines.append("")
        return "\n".join(lines)

    def generate_json(self):
        return json.dumps({
            "generated_at": self.now.isoformat(),
            "state": self.load_json("state.json"),
            "memory": self.get_memory_summary(),
            "recent_learnings": self.get_recent_learnings(20),
            "confirmed_patterns": self.get_high_confidence_patterns(),
        }, indent=2)


def main():
    fmt = "text"
    brain_dir = Path(DEFAULT_BRAIN_DIR)
    args = sys.argv[1:]
    for i, a in enumerate(args):
        if a == "--format" and i + 1 < len(args):
            fmt = args[i + 1]
        elif a == "--brain-dir" and i + 1 < len(args):
            brain_dir = Path(args[i + 1])
    cwd = Path.cwd()
    if (cwd / "brain" / "state.json").exists():
        brain_dir = cwd / "brain"
    elif (cwd.parent / "brain" / "state.json").exists():
        brain_dir = cwd.parent / "brain"
    if not brain_dir.exists():
        print("[!] Brain not found. Run init.py first.")
        sys.exit(1)
    snap = BrainSnapshot(brain_dir)
    if fmt == "json":
        print(snap.generate_json())
    elif fmt == "md":
        print(snap.generate_markdown())
    else:
        print(snap.generate_text())


if __name__ == "__main__":
    main()
