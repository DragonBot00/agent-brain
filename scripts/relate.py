#!/usr/bin/env python3
"""
Agent Brain Relationship Mapper
Detects connections between memory files and builds a lightweight graph.

Usage:
  python3 relate.py scan           -- scan all memory for relationships
  python3 relate.py show <entity>  -- show connections for an entity
  python3 relate.py graph          -- show full relationship graph
  python3 relate.py orphaned       -- find disconnected memory files
"""

import json, re, sys
from datetime import datetime, timezone
from pathlib import Path
from collections import defaultdict

DEFAULT_BRAIN_DIR = "brain"


def get_brain_dir():
    cwd = Path.cwd()
    for c in [cwd / "brain", cwd.parent / "brain"]:
        if (c / "state.json").exists():
            return c
    return Path(DEFAULT_BRAIN_DIR)


def today():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def scan_relationships(brain_dir):
    """Scan all memory files and detect relationships."""
    memory_dir = brain_dir / "memory"
    if not memory_dir.exists():
        print("[!] No memory directory found.")
        return {}

    # Collect all entities and their content
    entities = {}
    for cat_dir in memory_dir.iterdir():
        if not cat_dir.is_dir() or cat_dir.name == "README.md":
            continue
        for f in cat_dir.glob("*.md"):
            key = f"{cat_dir.name}/{f.stem}"
            content = f.read_text(encoding="utf-8")
            entities[key] = {
                "category": cat_dir.name,
                "name": f.stem,
                "content": content.lower(),
                "path": str(f.relative_to(memory_dir)),
            }

    # Detect relationships by shared terms
    relationships = defaultdict(list)
    entity_names = {k: e["name"].lower().replace("-", " ").replace("_", " ")
                    for k, e in entities.items()}

    for key_a, ent_a in entities.items():
        for key_b, ent_b in entities.items():
            if key_a >= key_b:
                continue

            # Check if entity B's name appears in entity A's content
            name_b_clean = ent_b["name"].lower().replace("-", " ").replace("_", " ")
            name_a_clean = ent_a["name"].lower().replace("-", " ").replace("_", " ")

            if name_b_clean in ent_a["content"] or name_a_clean in ent_b["content"]:
                relationships[key_a].append(key_b)
                relationships[key_b].append(key_a)

            # Check for shared terms (factual overlap)
            facts_a = set(re.findall(r"\d+\.\s+(.+)", ent_a["content"]))
            facts_b = set(re.findall(r"\d+\.\s+(.+)", ent_b["content"]))
            if facts_a and facts_b:
                # Simple word overlap check
                words_a = set()
                for f in facts_a:
                    words_a.update(w for w in f.split() if len(w) > 4)
                words_b = set()
                for f in facts_b:
                    words_b.update(w for w in f.split() if len(w) > 4)
                overlap = words_a & words_b
                if len(overlap) >= 3:
                    relationships[key_a].append(f"{key_b} [shared terms: {len(overlap)}]")
                    relationships[key_b].append(f"{key_a} [shared terms: {len(overlap)}]")

    # Save relationships graph
    graph_path = brain_dir / "memory" / "graph.json"
    graph_data = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "entities": {k: {"category": e["category"], "name": e["name"]}
                     for k, e in entities.items()},
        "relationships": dict(relationships),
    }
    graph_path.write_text(json.dumps(graph_data, indent=2), encoding="utf-8")

    print(f"[OK] Scanned {len(entities)} entities")
    print(f"[OK] Found {sum(len(v) for v in relationships.values())} connections")
    print(f"[OK] Graph saved to: memory/graph.json")

    return relationships


def show_entity(brain_dir, entity_slug):
    """Show connections for a specific entity."""
    graph_path = brain_dir / "memory" / "graph.json"
    if not graph_path.exists():
        print("[!] No graph found. Run 'relate.py scan' first.")
        return

    graph = json.loads(graph_path.read_text(encoding="utf-8"))
    relationships = graph.get("relationships", {})

    # Find matching entity
    matches = [k for k in relationships if entity_slug.lower() in k.lower()]
    if not matches:
        # Also check entity names
        entities = graph.get("entities", {})
        for k, e in entities.items():
            if entity_slug.lower() in e.get("name", "").lower():
                matches.append(k)

    if not matches:
        print(f"[ ] No entity found matching: '{entity_slug}'")
        return

    for key in matches:
        conns = relationships.get(key, [])
        entity = graph.get("entities", {}).get(key, {})
        print(f"\n{key} ({entity.get('category', '?')})")
        if conns:
            print(f"  Connected to ({len(conns)}):")
            for c in conns:
                print(f"    -> {c}")
        else:
            print("  (no connections)")


def show_graph(brain_dir):
    """Show the full relationship graph."""
    graph_path = brain_dir / "memory" / "graph.json"
    if not graph_path.exists():
        print("[!] No graph found. Run 'relate.py scan' first.")
        return

    graph = json.loads(graph_path.read_text(encoding="utf-8"))
    relationships = graph.get("relationships", {})
    entities = graph.get("entities", {})

    if not entities:
        print("[ ] No entities in memory yet.")
        return

    print(f"Memory Relationship Graph")
    print(f"Generated: {graph.get('generated_at', '?')}")
    print(f"Entities: {len(entities)}")
    print(f"Connections: {sum(len(v) for v in relationships.values())}")
    print()

    # Group by category
    by_cat = defaultdict(list)
    for k, e in entities.items():
        by_cat[e["category"]].append(k)

    for cat, keys in sorted(by_cat.items()):
        print(f"[{cat}]")
        for k in sorted(keys):
            conns = relationships.get(k, [])
            conn_str = f" -> {len(conns)} connections" if conns else " (isolated)"
            print(f"  {e['name'] if (e := entities.get(k)) else k}{conn_str}")
        print()


def find_orphaned(brain_dir):
    """Find memory files with no connections."""
    graph_path = brain_dir / "memory" / "graph.json"
    if not graph_path.exists():
        print("[!] No graph found. Run 'relate.py scan' first.")
        return

    graph = json.loads(graph_path.read_text(encoding="utf-8"))
    relationships = graph.get("relationships", {})
    entities = graph.get("entities", {})

    orphaned = [k for k in entities if k not in relationships or not relationships[k]]

    if orphaned:
        print(f"Orphaned entities ({len(orphaned)}/{len(entities)}):")
        for k in sorted(orphaned):
            e = entities[k]
            print(f"  {k} ({e['category']})")
    else:
        print("[OK] All entities have connections!")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    brain_dir = get_brain_dir()
    cmd = sys.argv[1]

    if cmd == "scan":
        scan_relationships(brain_dir)
    elif cmd == "show":
        if len(sys.argv) < 3:
            print("Usage: relate.py show <entity>"); sys.exit(1)
        show_entity(brain_dir, sys.argv[2])
    elif cmd == "graph":
        show_graph(brain_dir)
    elif cmd == "orphaned":
        find_orphaned(brain_dir)
    else:
        print(f"[!] Unknown: {cmd}")
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
