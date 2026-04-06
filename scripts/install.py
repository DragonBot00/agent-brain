#!/usr/bin/env python3
"""
Agent Brain Install — One-command setup for any OpenClaw workspace.
Downloads the skill (or uses local copy) and initializes everything.

Usage:
  # From within the skill directory:
  python3 install.py

  # Or from a workspace root with the skill in skills/:
  python3 skills/agent-brain/scripts/install.py
"""

import json, os, sys
from datetime import datetime, timezone
from pathlib import Path


def print_banner():
    print(r"""
    +==========================================+
    |       AGENT BRAIN INSTALLER              |
    |       v0.1.0 -- Cognitive Engine         |
    +==========================================+
    """)


def find_skill_dir():
    """Find the agent-brain skill directory."""
    cwd = Path.cwd()
    candidates = [
        cwd / "skills" / "agent-brain",
        cwd.parent / "skills" / "agent-brain",
        cwd,  # running from within skill dir
    ]
    for c in candidates:
        if (c / "SKILL.md").exists() and (c / "scripts" / "init.py").exists():
            return c
    return None


def find_workspace(skill_dir):
    """Determine the workspace root."""
    if (skill_dir / "skills").exists():
        return skill_dir  # skill_dir IS the workspace
    if (skill_dir.parent / "skills").exists():
        return skill_dir.parent
    if skill_dir.name == "agent-brain" and skill_dir.parent.name == "skills":
        return skill_dir.parent.parent
    return Path.cwd()


def check_agents_md(workspace):
    """Check if AGENTS.md has brain integration."""
    agents_path = workspace / "AGENTS.md"
    if not agents_path.exists():
        return False, "AGENTS.md not found"
    content = agents_path.read_text(encoding="utf-8")
    if "Agent Brain" in content and "brain/" in content:
        return True, "already integrated"
    return False, "AGENTS.md exists but brain not integrated"


def install():
    print_banner()

    skill_dir = find_skill_dir()
    if not skill_dir:
        print("[ERROR] Could not find agent-brain skill directory.")
        print("  Make sure skills/agent-brain/SKILL.md exists.")
        sys.exit(1)

    workspace = find_workspace(skill_dir)
    brain_dir = workspace / "brain"

    print(f"  Skill dir:  {skill_dir}")
    print(f"  Workspace:  {workspace}")
    print(f"  Brain dir:  {brain_dir}")
    print()

    # Step 1: Initialize brain
    print("[1/3] Initializing brain directory...")
    init_script = skill_dir / "scripts" / "init.py"
    if init_script.exists():
        os.system(f'py "{init_script}" --brain-dir "{brain_dir}"')
    print()

    # Step 2: Run doctor
    print("[2/3] Running health check...")
    doctor_script = skill_dir / "scripts" / "doctor.py"
    if doctor_script.exists():
        os.system(f'py "{doctor_script}" --fix --verbose --brain-dir "{brain_dir}"')
    print()

    # Step 3: Check AGENTS.md
    print("[3/3] Checking AGENTS.md integration...")
    has_brain, msg = check_agents_md(workspace)
    if has_brain:
        print(f"  [OK] {msg}")
    else:
        print(f"  [INFO] {msg}")
        template = skill_dir / "templates" / "agents-brain-section.md"
        if template.exists():
            print(f"  To integrate, add the contents of:")
            print(f"    {template}")
            print(f"  to your AGENTS.md file.")
        else:
            print(f"  Add brain activation instructions to your AGENTS.md")

    # Summary
    print()
    print("+==========================================+")
    print("|  INSTALLATION COMPLETE                   |")
    print("+==========================================+")
    print()
    print("Your Agent Brain is ready!")
    print()
    print("Quick commands:")
    print("  brain status   -- see brain snapshot")
    print("  brain health   -- run health check")
    print("  brain log      -- today's activity")
    print()
    print("Scripts available:")
    scripts = [
        ("init.py", "Initialize brain directory"),
        ("maintain.py", "Run maintenance (promote, decay, compact)"),
        ("snapshot.py", "Generate status report"),
        ("memory.py", "Add/query/list memory"),
        ("logger.py", "Daily activity logging"),
        ("think.py", "Task decomposition, evaluation, decisions"),
        ("doctor.py", "Validate and fix brain setup"),
    ]
    for name, desc in scripts:
        print(f"  {name:<20} {desc}")
    print()
    print("Start chatting -- the brain learns automatically!")


if __name__ == "__main__":
    install()
