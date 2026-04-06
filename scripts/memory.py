#!/usr/bin/env python3
"""
Agent Brain Memory Manager - CRUD for brain memory files.
Usage:
  python3 memory.py add <category> <slug> --fact "text" [--context "why"]
  python3 memory.py query <search_term>
  python3 memory.py show <category> <slug>
  python3 memory.py list [category]
  python3 memory.py score <category> <slug> --confidence high|medium|low
"""

import json, re, sys
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_BRAIN_DIR = "brain"
VALID_CATEGORIES = ["people", "projects", "decisions", "preferences", "facts"]


def get_brain_dir():
    cwd = Path.cwd()
    for c in [cwd / "brain", cwd.parent / "brain"]:
        if (c / "state.json").exists():
            return c
    return Path(DEFAULT_BRAIN_DIR)


def today():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def get_next_id(fp):
    if not fp.exists():
        return 1
    ids = re.findall(r"^\d+\.", fp.read_text(encoding="utf-8"), re.MULTILINE)
    return max(int(i.rstrip(".")) for i in ids) + 1 if ids else 1


def add_memory(brain_dir, category, slug, fact, context=""):
    if category not in VALID_CATEGORIES:
        print(f"[!] Invalid category: {category}. Use: {', '.join(VALID_CATEGORIES)}")
        return False
    fp = brain_dir / "memory" / category / f"{slug}.md"
    fp.parent.mkdir(parents=True, exist_ok=True)
    d = today()

    if fp.exists():
        content = fp.read_text(encoding="utf-8")
        fid = get_next_id(fp)
        if "## Key Facts" in content:
            parts = content.split("## Key Facts")
            before = parts[0] + "## Key Facts"
            after = parts[1]
            end = re.search(r"\n---\s*\n|\n## ", after)
            entry = f"\n{fid}. {fact} *({d})*"
            if end:
                after = after[:end.start()] + entry + after[end.start():]
            else:
                after += entry
            content = before + after
        else:
            content += f"\n\n## Key Facts\n\n{fid}. {fact} *({d})*\n"
        content = re.sub(r"\*Updated:.*?\*", f"*Updated: {d}*", content)
        fp.write_text(content, encoding="utf-8")
        print(f"[OK] Added fact #{fid} to {category}/{slug}.md")
    else:
        name = slug.replace("-", " ").replace("_", " ").title()
        tpl = (
            f"# {name}\n"
            f"*Created: {d} | Updated: {d}*\n\n"
            f"## Context\n"
            f"{context if context else 'Learned from conversation on ' + d + '.'}\n\n"
            f"## Key Facts\n\n"
            f"1. {fact} *({d})*\n\n"
            f"## Related\n\n"
            f"---\n\n"
            f"*Confidence: medium | Last verified: {d}*\n"
        )
        fp.write_text(tpl, encoding="utf-8")
        print(f"[OK] Created {category}/{slug}.md")
    return True


def query_memory(brain_dir, term):
    md = brain_dir / "memory"
    if not md.exists():
        print("[!] No memory directory found.")
        return
    results = []
    t = term.lower()
    for f in md.rglob("*.md"):
        if f.name == "README.md":
            continue
        c = f.read_text(encoding="utf-8")
        if t in c.lower():
            matches = [(i+1, l.strip()) for i, l in enumerate(c.split("\n")) if t in l.lower()]
            results.append({"file": str(f.relative_to(md)), "matches": matches[:5]})
    if not results:
        print(f"[ ] No memory found for: '{term}'")
        return
    print(f"[Found] {len(results)} file(s) matching '{term}':\n")
    for r in results:
        print(f"  FILE: {r['file']}")
        for ln, line in r["matches"]:
            d = line[:80] + "..." if len(line) > 80 else line
            print(f"    L{ln}: {d}")
        print()


def show_memory(brain_dir, category, slug):
    fp = brain_dir / "memory" / category / f"{slug}.md"
    if not fp.exists():
        print(f"[!] Not found: {category}/{slug}.md")
        return
    print(fp.read_text(encoding="utf-8"))


def list_memory(brain_dir, category=None):
    md = brain_dir / "memory"
    if not md.exists():
        print("[!] No memory directory found.")
        return
    cats = [category] if category else VALID_CATEGORIES
    total = 0
    for cat in cats:
        cd = md / cat
        if not cd.exists():
            continue
        files = sorted(cd.glob("*.md"))
        if files:
            print(f"\nDIR: {cat}/")
            for f in files:
                c = f.read_text(encoding="utf-8")
                um = re.search(r"Updated:\s*(\S+)", c)
                u = um.group(1) if um else "?"
                facts = len(re.findall(r"^\d+\.", c, re.MULTILINE))
                print(f"   {f.stem:<30} {facts} facts  (updated: {u})")
                total += 1
    if total == 0:
        print("[ ] No memory files yet.")
    else:
        print(f"\n  Total: {total} memory files")


def update_confidence(brain_dir, category, slug, confidence):
    fp = brain_dir / "memory" / category / f"{slug}.md"
    if not fp.exists():
        print(f"[!] Not found: {category}/{slug}.md")
        return
    if confidence not in ["low", "medium", "high"]:
        print(f"[!] Invalid confidence: {confidence}")
        return
    c = fp.read_text(encoding="utf-8")
    d = today()
    c = re.sub(r"\*Confidence: \w+", f"*Confidence: {confidence}", c)
    c = re.sub(r"\*Last verified:.*?\*", f"*Last verified: {d}*", c)
    fp.write_text(c, encoding="utf-8")
    print(f"[OK] {category}/{slug}.md => confidence: {confidence}")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    brain_dir = get_brain_dir()
    cmd = sys.argv[1]

    if cmd == "add":
        if len(sys.argv) < 4:
            print("Usage: memory.py add <category> <slug> --fact 'text'")
            sys.exit(1)
        cat, slug = sys.argv[2], sys.argv[3]
        fact, ctx = "", ""
        args = sys.argv[4:]
        for i, a in enumerate(args):
            if a == "--fact" and i+1 < len(args): fact = args[i+1]
            elif a == "--context" and i+1 < len(args): ctx = args[i+1]
        if not fact:
            print("[!] --fact required"); sys.exit(1)
        add_memory(brain_dir, cat, slug, fact, ctx)

    elif cmd == "query":
        if len(sys.argv) < 3:
            print("Usage: memory.py query <term>"); sys.exit(1)
        query_memory(brain_dir, sys.argv[2])

    elif cmd == "show":
        if len(sys.argv) < 4:
            print("Usage: memory.py show <category> <slug>"); sys.exit(1)
        show_memory(brain_dir, sys.argv[2], sys.argv[3])

    elif cmd == "list":
        cat = sys.argv[2] if len(sys.argv) > 2 else None
        list_memory(brain_dir, cat)

    elif cmd == "score":
        if len(sys.argv) < 5:
            print("Usage: memory.py score <category> <slug> --confidence high|medium|low")
            sys.exit(1)
        conf = sys.argv[5] if len(sys.argv) > 5 else "medium"
        update_confidence(brain_dir, sys.argv[2], sys.argv[3], conf)

    else:
        print(f"[!] Unknown: {cmd}")
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
