#!/usr/bin/env python3
"""
Agent Brain Bootstrap / Doctor
Validates brain setup, auto-fixes issues, ensures everything is ready.

Usage:
  python3 skills/agent-brain/scripts/doctor.py [--fix] [--verbose]
  python3 skills/agent-brain/scripts/doctor.py setup  (one-command full setup)
"""

import json, os, sys
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_BRAIN_DIR = "brain"
REQUIRED_DIRS = [
    "memory/people", "memory/projects", "memory/decisions",
    "memory/preferences", "memory/facts", "learnings", "log",
    "archive/memory", "archive/learnings",
]
REQUIRED_FILES = {
    "state.json": {"version": "0.1.0"},
    "config.json": {"version": "0.1.0"},
    "learnings/corrections.md": "# Corrections Log",
    "learnings/patterns.md": "# Learned Patterns",
    "learnings/preferences.md": "# Confirmed Preferences",
    "memory/README.md": "# Memory Directory",
}


class BrainDoctor:
    def __init__(self, brain_dir, fix=False, verbose=False):
        self.brain_dir = brain_dir
        self.fix = fix
        self.verbose = verbose
        self.issues = []
        self.fixes = []

    def check(self, desc, condition, fix_fn=None):
        if condition:
            if self.verbose:
                print(f"  [OK] {desc}")
            return True
        self.issues.append(desc)
        if self.fix and fix_fn:
            fix_fn()
            self.fixes.append(desc)
            print(f"  [FIXED] {desc}")
        else:
            print(f"  [FAIL] {desc}")
        return False

    def run(self):
        print(f"\nAgent Brain Doctor")
        print(f"Brain directory: {self.brain_dir.absolute()}")
        print(f"Auto-fix: {self.fix}")
        print("=" * 40)

        # 1. Brain directory exists
        self.check(
            "Brain directory exists",
            self.brain_dir.exists(),
            lambda: self.brain_dir.mkdir(parents=True, exist_ok=True)
        )

        if not self.brain_dir.exists():
            print("\n[FATAL] Brain directory does not exist and could not be created.")
            print("Run: py skills/agent-brain/scripts/init.py")
            return False

        # 2. Required directories
        print("\nDirectories:")
        for d in REQUIRED_DIRS:
            p = self.brain_dir / d
            self.check(
                f"  {d}/",
                p.exists(),
                lambda d=d: (self.brain_dir / d).mkdir(parents=True, exist_ok=True)
            )

        # 3. Required files
        print("\nCore Files:")
        for fn, checks in REQUIRED_FILES.items():
            p = self.brain_dir / fn
            exists = p.exists()
            if exists and isinstance(checks, dict) and "version" in checks:
                try:
                    content = json.loads(p.read_text(encoding="utf-8")) if fn.endswith(".json") else {}
                    valid = checks.get("version") in str(content)
                except:
                    valid = False
            else:
                valid = exists
            self.check(f"  {fn}", valid)

        # 4. State integrity
        print("\nState Integrity:")
        state_path = self.brain_dir / "state.json"
        if state_path.exists():
            try:
                state = json.loads(state_path.read_text(encoding="utf-8"))
                self.check("  state.json is valid JSON", True)
                self.check("  state has session key", "session" in state)
                self.check("  state has tasks key", "tasks" in state)
                self.check("  state has stats key", "stats" in state)
                self.check("  state has health key", "health" in state)
            except:
                self.check("  state.json is valid JSON", False)
        else:
            self.check("  state.json exists", False)

        # 5. Memory files
        print("\nMemory:")
        mem_dir = self.brain_dir / "memory"
        if mem_dir.exists():
            total = 0
            for cat in ["people", "projects", "decisions", "preferences", "facts"]:
                cd = mem_dir / cat
                if cd.exists():
                    n = len(list(cd.glob("*.md")))
                    total += n
                    if n > 0:
                        print(f"  {cat}/: {n} files")
            if total == 0:
                print("  (no memory files yet -- this is normal for new brains)")
            else:
                print(f"  Total: {total} memory files")

        # 6. Learnings
        print("\nLearnings:")
        for fn in ["corrections.md", "patterns.md", "preferences.md"]:
            p = self.brain_dir / "learnings" / fn
            if p.exists():
                entries = len([l for l in p.read_text(encoding="utf-8").split("\n")
                              if l.strip().startswith("- [")])
                print(f"  {fn}: {entries} entries")

        # 7. Today's log
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        log_path = self.brain_dir / "log" / f"{today}.md"
        self.check(f"Daily log for {today}", log_path.exists())

        # 8. AGENTS.md integration check
        print("\nIntegration:")
        agents_path = Path("AGENTS.md")
        if agents_path.exists():
            agents_content = agents_path.read_text(encoding="utf-8")
            has_brain = "Agent Brain" in agents_content or "brain/" in agents_content
            self.check("  AGENTS.md has brain integration", has_brain)
        else:
            print("  [SKIP] AGENTS.md not found (custom integration may be used)")

        # Summary
        print("\n" + "=" * 40)
        if not self.issues:
            print("[ALL CLEAR] Brain is healthy and ready!")
            print(f"  Score: 100/100")
            return True
        elif self.fix:
            print(f"[FIXED] {len(self.fixes)}/{len(self.issues)} issues auto-fixed")
            remaining = len(self.issues) - len(self.fixes)
            if remaining > 0:
                print(f"[WARNING] {remaining} issues need manual attention")
            return remaining == 0
        else:
            print(f"[ISSUES] {len(self.issues)} issues found")
            print("  Run with --fix to auto-repair")
            return False


def main():
    fix = "--fix" in sys.argv
    verbose = "--verbose" in sys.argv
    is_setup = "setup" in sys.argv

    brain_dir = Path(DEFAULT_BRAIN_DIR)
    cwd = Path.cwd()
    if (cwd / "skills" / "agent-brain").exists():
        brain_dir = cwd / "brain"
    elif (cwd.parent / "skills" / "agent-brain").exists():
        brain_dir = cwd.parent / "brain"

    if is_setup:
        # Full setup: init + check + fix
        print("[*] Running full Agent Brain setup...\n")
        init_script = Path(__file__).parent / "init.py"
        if init_script.exists():
            os.system(f'py "{init_script}" --brain-dir "{brain_dir}"')
        print()
        doctor = BrainDoctor(brain_dir, fix=True, verbose=True)
        doctor.run()
    else:
        doctor = BrainDoctor(brain_dir, fix=fix, verbose=verbose)
        result = doctor.run()
        sys.exit(0 if result else 1)


if __name__ == "__main__":
    main()
