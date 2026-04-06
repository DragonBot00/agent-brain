#!/usr/bin/env python3
"""
Agent Brain Maintenance Engine
Handles promotion, decay, compaction, and health checks.

Usage:
  python3 skills/agent-brain/scripts/maintain.py [--brain-dir PATH] [--dry-run] [--verbose]
"""

import json
import os
import re
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT_BRAIN_DIR = "brain"


class BrainMaintenance:
    def __init__(self, brain_dir: Path, dry_run=False, verbose=False):
        self.brain_dir = brain_dir
        self.dry_run = dry_run
        self.verbose = verbose
        self.actions = []
        self.now = datetime.now(timezone.utc)
        self.today = self.now.strftime("%Y-%m-%d")

    def log(self, msg, level="info"):
        prefix = {"info": "[*]", "success": "[OK]", "warn": "[!]", "action": "[>]"}
        print(f"{prefix.get(level, '[*]')} {msg}")
        self.actions.append(msg)

    def vlog(self, msg):
        if self.verbose:
            self.log(msg)

    def load_state(self):
        p = self.brain_dir / "state.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    def save_state(self, state):
        if self.dry_run:
            return
        p = self.brain_dir / "state.json"
        p.write_text(json.dumps(state, indent=2), encoding="utf-8")

    def load_config(self):
        p = self.brain_dir / "config.json"
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
        return {"memory_limits": {"hot_entries": 100, "warm_file_lines": 200,
                                   "corrections_retain": 50, "patterns_promote_threshold": 3,
                                   "decay_warm_days": 30, "decay_cold_days": 90}}

    def promote_patterns(self):
        p = self.brain_dir / "learnings" / "patterns.md"
        if not p.exists():
            return
        content = p.read_text(encoding="utf-8")
        config = self.load_config()
        threshold = config["memory_limits"]["patterns_promote_threshold"]
        lines = content.split("\n")
        promoted = 0
        new_lines = []
        for line in lines:
            m = re.search(r"used:\s*(\d+)\s*times.*confidence:\s*(\w+)", line)
            if m:
                uses = int(m.group(1))
                conf = m.group(2)
                if uses >= threshold * 2 and conf == "medium":
                    line = line.replace("confidence: medium", "confidence: high")
                    promoted += 1
                    self.log(f"Promoted to HIGH: {line[:60]}...", "action")
                elif uses >= threshold and conf == "low":
                    line = line.replace("confidence: low", "confidence: medium")
                    promoted += 1
                    self.log(f"Promoted to MEDIUM: {line[:60]}...", "action")
            new_lines.append(line)
        if promoted and not self.dry_run:
            p.write_text("\n".join(new_lines), encoding="utf-8")
        self.log(f"Patterns: {promoted} promoted", "success")

    def decay_memory(self):
        config = self.load_config()
        cold_days = config["memory_limits"]["decay_cold_days"]
        warm_days = config["memory_limits"]["decay_warm_days"]
        memory_dir = self.brain_dir / "memory"
        archive_dir = self.brain_dir / "archive" / "memory"
        if not memory_dir.exists():
            return
        decayed = 0
        for cat in memory_dir.iterdir():
            if not cat.is_dir() or cat.name == "README.md":
                continue
            for f in cat.glob("*.md"):
                age = (self.now - datetime.fromtimestamp(f.stat().st_mtime, tz=timezone.utc)).days
                if age >= cold_days:
                    dest = archive_dir / cat.name / f.name
                    if not self.dry_run:
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        shutil.move(str(f), str(dest))
                    decayed += 1
                    self.log(f"Archived ({age}d): {cat.name}/{f.name}", "action")
                elif age >= warm_days:
                    self.log(f"Warm ({age}d): {cat.name}/{f.name}", "warn")
        self.log(f"Decay: {decayed} files archived", "success")

    def compact_corrections(self):
        config = self.load_config()
        retain = config["memory_limits"]["corrections_retain"]
        p = self.brain_dir / "learnings" / "corrections.md"
        if not p.exists():
            return
        content = p.read_text(encoding="utf-8")
        lines = content.split("\n")
        entries = [l for l in lines if l.strip().startswith("- [")]
        headers = [l for l in lines if not l.strip().startswith("- [")]
        if len(entries) <= retain:
            self.vlog(f"Corrections: {len(entries)}/{retain}, no compaction needed")
            return
        trimmed = entries[-retain:]
        removed = len(entries) - retain
        if not self.dry_run:
            p.write_text("\n".join(headers) + "\n" + "\n".join(trimmed) + "\n", encoding="utf-8")
        self.log(f"Compacted corrections: removed {removed} old entries", "success")

    def compact_daily_logs(self):
        log_dir = self.brain_dir / "log"
        if not log_dir.exists():
            return
        cutoff = self.now - timedelta(days=30)
        archived = 0
        for f in log_dir.glob("*.md"):
            m = re.match(r"(\d{4}-\d{2}-\d{2})\.md", f.name)
            if not m:
                continue
            try:
                d = datetime.strptime(m.group(1), "%Y-%m-%d").replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            if d < cutoff:
                dest = self.brain_dir / "archive" / "log" / f.name
                if not self.dry_run:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(f), str(dest))
                archived += 1
        if archived:
            self.log(f"Logs: archived {archived} old daily logs", "success")

    def health_check(self):
        issues = []
        score = 100
        state = self.load_state()
        if not state:
            issues.append("Missing state.json")
            score -= 20
        learnings = self.brain_dir / "learnings"
        for f in ["corrections.md", "patterns.md", "preferences.md"]:
            if not (learnings / f).exists():
                issues.append(f"Missing learnings/{f}")
                score -= 10
        memory_dir = self.brain_dir / "memory"
        memory_files = 0
        if memory_dir.exists():
            for c in memory_dir.iterdir():
                if c.is_dir():
                    memory_files += len(list(c.glob("*.md")))
        corrections = 0
        patterns = 0
        prefs = 0
        if (learnings / "corrections.md").exists():
            corrections = len([l for l in (learnings / "corrections.md").read_text(encoding="utf-8").split("\n") if l.strip().startswith("- [")])
        if (learnings / "patterns.md").exists():
            patterns = len([l for l in (learnings / "patterns.md").read_text(encoding="utf-8").split("\n") if l.strip().startswith("- [")])
        if (learnings / "preferences.md").exists():
            prefs = len([l for l in (learnings / "preferences.md").read_text(encoding="utf-8").split("\n") if l.strip().startswith("- [")])
        config = self.load_config()
        warm_limit = config["memory_limits"]["warm_file_lines"]
        oversized = []
        if memory_dir.exists():
            for mf in memory_dir.rglob("*.md"):
                n = len(mf.read_text(encoding="utf-8").split("\n"))
                if n > warm_limit:
                    oversized.append(f"{mf.relative_to(memory_dir)} ({n} lines)")
                    score -= 5
        if oversized:
            issues.append(f"Oversized: {', '.join(oversized)}")
        today_log = self.brain_dir / "log" / f"{self.today}.md"
        if not today_log.exists():
            issues.append(f"No daily log for {self.today}")
            score -= 5
        score = max(0, min(100, score))
        if state:
            state["health"] = {"score": score, "issues": issues, "last_digest": self.now.isoformat()}
            state["stats"]["memory_files"] = memory_files
            state["stats"]["total_learnings"] = corrections + patterns + prefs
            state["stats"]["last_health_check"] = self.now.isoformat()
            self.save_state(state)
        return {"score": score, "issues": issues, "memory_files": memory_files,
                "corrections": corrections, "patterns": patterns, "preferences": prefs,
                "oversized": oversized}

    def print_health_report(self, h):
        s = h["score"]
        bar = "#" * (s // 10) + "." * (10 - s // 10)
        print(f"""
+==========================================+
|        AGENT BRAIN HEALTH                |
+==========================================+
|  Score: {s}/100  [{bar}]          |
+==========================================+
|  Memory Files:    {h['memory_files']:<21}|
|  Corrections:     {h['corrections']:<21}|
|  Patterns:        {h['patterns']:<21}|
|  Preferences:     {h['preferences']:<21}|
+==========================================+""")
        if h["issues"]:
            for i in h["issues"]:
                print(f"|  ! {i[:37]:<37}|")
        else:
            print("|  OK - No issues detected               |")
        if h.get("oversized"):
            print("+==========================================+")
            for f in h["oversized"]:
                print(f"|  LARGE: {f[:32]:<32}|")
        print("+==========================================+")

    def run_all(self):
        self.log(f"Starting maintenance (dry_run={self.dry_run})")
        print()
        self.promote_patterns()
        self.decay_memory()
        self.compact_corrections()
        self.compact_daily_logs()
        print()
        h = self.health_check()
        self.print_health_report(h)
        print()
        self.log(f"Done. {len(self.actions)} actions taken.", "success")
        return h


def main():
    dry_run = "--dry-run" in sys.argv
    verbose = "--verbose" in sys.argv
    brain_dir = Path(DEFAULT_BRAIN_DIR)
    for i, arg in enumerate(sys.argv):
        if arg == "--brain-dir" and i + 1 < len(sys.argv):
            brain_dir = Path(sys.argv[i + 1])
    cwd = Path.cwd()
    if (cwd / "brain" / "state.json").exists():
        brain_dir = cwd / "brain"
    elif (cwd.parent / "brain" / "state.json").exists():
        brain_dir = cwd.parent / "brain"
    if not brain_dir.exists():
        print(f"[!] Brain not found: {brain_dir}")
        print("    Run init.py first.")
        sys.exit(1)
    BrainMaintenance(brain_dir, dry_run, verbose).run_all()


if __name__ == "__main__":
    main()
