#!/usr/bin/env python3
"""
Agent Brain — Master Command Router
Single entry point for all brain operations.

Usage:
  py brain.py status        -- brain snapshot
  py brain.py health        -- run health check
  py brain.py log           -- today's activity
  py brain.py streak        -- activity streak
  py brain.py digest        -- daily digest
  py brain.py weekly        -- weekly digest
  py brain.py evolution     -- growth report
  py brain.py query "X"     -- search memory (semantic if Ollama, text otherwise)
  py brain.py add <cat> <slug> --fact "text"  -- add memory
  py brain.py show <cat> <slug>  -- show memory
  py brain.py list [cat]    -- list memory
  py brain.py think "task"  -- decompose task
  py brain.py evaluate "x" --quality N -- self-evaluate
  py brain.py decide "topic" --option "A" --option "B" --chosen "A"
  py brain.py session start -- start session
  py brain.py session end   -- end session
  py brain.py embed         -- embed all memory (requires Ollama)
  py brain.py doctor        -- validate setup
  py brain.py compact       -- run maintenance
  py brain.py graph         -- relationship scan
"""

import os, subprocess, sys
from pathlib import Path

SKILL_DIR = Path(__file__).parent
SCRIPTS = {
    "status":    ("snapshot.py", []),
    "health":    ("maintain.py", ["--verbose"]),
    "compact":   ("maintain.py", ["--verbose"]),
    "log":       ("logger.py", ["today"]),
    "streak":    ("logger.py", ["streak"]),
    "digest":    ("digest.py", ["daily"]),
    "weekly":    ("digest.py", ["weekly"]),
    "evolution": ("digest.py", ["evolution"]),
    "doctor":    ("doctor.py", ["--verbose"]),
    "graph":     ("relate.py", ["scan"]),
    "embed":     ("recall.py", ["embed"]),
    "session":   ("session.py", None),  # handled specially
    "query":     ("recall.py", None),    # handled specially
    "search":    ("recall.py", None),
    "add":       ("memory.py", None),
    "show":      ("memory.py", None),
    "list":      ("memory.py", None),
    "think":     ("think.py", ["decompose"]),
    "decompose": ("think.py", ["decompose"]),
    "evaluate":  ("think.py", ["evaluate"]),
    "decide":    ("think.py", ["decide"]),
    "reasoning": ("think.py", ["reasoning"]),
    "related":   ("relate.py", ["show"]),
    "kg":        ("kg.py", None),
    "graph-build": ("kg.py", ["build"]),
    "kg-query":  ("kg.py", ["query"]),
    "kg-path":   ("kg.py", ["path"]),
    "kg-stats":  ("kg.py", ["stats"]),
    "kg-viz":    ("kg.py", ["visualize"]),
}

# Aliases
ALIASES = {
    "snapshot": "status",
    "brain": "status",
    "maintain": "compact",
    "today": "log",
    "daily": "digest",
}


def run_script(script_name, args):
    """Run a brain script with arguments."""
    script_path = SKILL_DIR / "scripts" / script_name
    if not script_path.exists():
        print(f"[!] Script not found: {script_name}")
        return 1

    cmd = [sys.executable, str(script_path)] + args
    try:
        result = subprocess.run(cmd, cwd=str(SKILL_DIR.parent))
        return result.returncode
    except Exception as e:
        print(f"[!] Error running {script_name}: {e}")
        return 1


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(0)

    cmd = sys.argv[1].lower()
    extra_args = sys.argv[2:]

    # Resolve aliases
    cmd = ALIASES.get(cmd, cmd)

    if cmd not in SCRIPTS:
        print(f"[!] Unknown command: {cmd}")
        print(__doc__)
        sys.exit(1)

    script_name, default_args = SCRIPTS[cmd]

    # Special handling for commands that need subcommands
    if cmd == "session":
        if not extra_args:
            print("Usage: brain.py session [start|checkpoint|end|history]")
            sys.exit(1)
        run_script("session.py", extra_args)
    elif cmd in ("query", "search"):
        if not extra_args:
            print(f"Usage: brain.py {cmd} 'search term'")
            sys.exit(1)
        # Try semantic search first, fall back to text search
        try:
            import urllib.request
            urllib.request.urlopen("http://localhost:11434/api/tags", timeout=3)
            run_script("recall.py", ["search"] + extra_args)
        except:
            print("[!] Ollama not available, using text search...")
            run_script("memory.py", ["query"] + extra_args)
    elif cmd == "add":
        run_script("memory.py", ["add"] + extra_args)
    elif cmd == "show":
        run_script("memory.py", ["show"] + extra_args)
    elif cmd == "list":
        run_script("memory.py", ["list"] + extra_args)
    elif cmd in ("think", "decompose"):
        run_script("think.py", ["decompose"] + extra_args)
    elif cmd == "evaluate":
        run_script("think.py", ["evaluate"] + extra_args)
    elif cmd == "decide":
        run_script("think.py", ["decide"] + extra_args)
    elif cmd == "reasoning":
        run_script("think.py", ["reasoning"] + extra_args)
    elif cmd == "related":
        run_script("relate.py", ["show"] + extra_args)
    elif cmd == "graph":
        run_script("relate.py", ["scan"] + extra_args)
    elif cmd in ("kg", "kg-query", "kg-path", "kg-stats", "kg-viz"):
        if cmd == "kg":
            if not extra_args:
                print("Usage: brain.py kg [build|query|path|stats|visualize]"); sys.exit(1)
            run_script("kg.py", extra_args)
        elif cmd == "kg-query":
            run_script("kg.py", ["query"] + extra_args)
        elif cmd == "kg-path":
            run_script("kg.py", ["path"] + extra_args)
        elif cmd == "kg-stats":
            run_script("kg.py", ["stats"])
        elif cmd == "kg-viz":
            run_script("kg.py", ["visualize"])
    elif default_args:
        run_script(script_name, default_args + extra_args)
    else:
        run_script(script_name, extra_args)


if __name__ == "__main__":
    main()
