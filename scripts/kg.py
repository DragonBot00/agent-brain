#!/usr/bin/env python3
"""
Agent Brain Knowledge Graph
Self-contained entity-relationship graph with multi-hop reasoning.
Works standalone; optionally enhances with LightRAG when available.

Usage:
  python3 kg.py build          -- build graph from all memory
  python3 kg.py query "query"  -- multi-hop graph query
  python3 kg.py path <A> <B>   -- find path between two entities
  python3 kg.py cluster        -- find entity clusters
  python3 kg.py stats          -- graph statistics
  python3 kg.py visualize      -- text-based graph visualization
"""

import json, os, re, sys, urllib.request
from datetime import datetime, timezone
from pathlib import Path
from collections import defaultdict, deque

DEFAULT_BRAIN_DIR = "brain"
GRAPH_FILE = "knowledge_graph.json"
LIGHTRAG_URL = "http://localhost:9621"


def get_brain_dir():
    cwd = Path.cwd()
    for c in [cwd / "brain", cwd.parent / "brain"]:
        if (c / "state.json").exists():
            return c
    return Path(DEFAULT_BRAIN_DIR)


def now_iso():
    return datetime.now(timezone.utc).isoformat()


# ─── Graph Data Structure ───

class KnowledgeGraph:
    def __init__(self):
        self.entities = {}       # id -> {name, category, facts, ...}
        self.relations = []      # [{source, target, type, weight, evidence}]
        self.clusters = {}       # cluster_id -> [entity_ids]

    def add_entity(self, eid, name, category, facts=None, metadata=None):
        self.entities[eid] = {
            "id": eid,
            "name": name,
            "category": category,
            "facts": facts or [],
            "metadata": metadata or {},
            "updated_at": now_iso(),
        }

    def add_relation(self, source, target, rel_type="related", weight=1.0, evidence=""):
        # Don't add duplicates
        for r in self.relations:
            if r["source"] == source and r["target"] == target and r["type"] == rel_type:
                if weight > r["weight"]:
                    r["weight"] = weight
                    r["evidence"] = evidence
                return
        self.relations.append({
            "source": source,
            "target": target,
            "type": rel_type,
            "weight": weight,
            "evidence": evidence,
        })

    def get_neighbors(self, eid, max_depth=1):
        """Get all neighbors up to max_depth."""
        visited = set()
        queue = deque([(eid, 0)])
        neighbors = []

        while queue:
            current, depth = queue.popleft()
            if current in visited or depth > max_depth:
                continue
            visited.add(current)
            if depth > 0:
                neighbors.append((current, depth))

            for r in self.relations:
                if r["source"] == current and r["target"] not in visited:
                    queue.append((r["target"], depth + 1))
                elif r["target"] == current and r["source"] not in visited:
                    queue.append((r["source"], depth + 1))

        return neighbors

    def find_path(self, start, end, max_depth=5):
        """Find shortest path between two entities using BFS."""
        if start not in self.entities or end not in self.entities:
            return None

        visited = set()
        queue = deque([(start, [start])])

        while queue:
            current, path = queue.popleft()
            if current == end:
                return path
            if current in visited or len(path) > max_depth:
                continue
            visited.add(current)

            for r in self.relations:
                next_node = None
                if r["source"] == current:
                    next_node = r["target"]
                elif r["target"] == current:
                    next_node = r["source"]
                if next_node and next_node not in visited:
                    queue.append((next_node, path + [next_node]))

        return None

    def find_clusters(self):
        """Find connected components (clusters)."""
        visited = set()
        clusters = []
        cluster_id = 0

        for eid in self.entities:
            if eid in visited:
                continue
            cluster = []
            queue = deque([eid])
            while queue:
                current = queue.popleft()
                if current in visited:
                    continue
                visited.add(current)
                cluster.append(current)
                for r in self.relations:
                    if r["source"] == current and r["target"] not in visited:
                        queue.append(r["target"])
                    elif r["target"] == current and r["source"] not in visited:
                        queue.append(r["source"])
            if cluster:
                clusters.append({"id": cluster_id, "entities": cluster, "size": len(cluster)})
                cluster_id += 1

        # Also add isolated entities
        for eid in self.entities:
            if eid not in visited:
                clusters.append({"id": cluster_id, "entities": [eid], "size": 1})
                cluster_id += 1

        self.clusters = clusters
        return clusters

    def to_dict(self):
        return {
            "generated_at": now_iso(),
            "entities": self.entities,
            "relations": self.relations,
            "stats": {
                "entity_count": len(self.entities),
                "relation_count": len(self.relations),
            },
        }

    def save(self, brain_dir):
        path = brain_dir / GRAPH_FILE
        path.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")


# ─── Graph Builder ───

def build_graph(brain_dir):
    """Build knowledge graph from all memory files."""
    graph = KnowledgeGraph()
    memory_dir = brain_dir / "memory"

    if not memory_dir.exists():
        print("[!] No memory directory found.")
        return graph

    print("Building knowledge graph...\n")

    # Parse all memory files into entities
    all_content = {}  # eid -> full content
    for cat_dir in memory_dir.iterdir():
        if not cat_dir.is_dir() or cat_dir.name in ("README.md", "graph.json"):
            continue
        for f in cat_dir.glob("*.md"):
            eid = f"{cat_dir.name}/{f.stem}"
            content = f.read_text(encoding="utf-8")

            # Extract title
            title_match = re.match(r"^#\s+(.+)", content)
            name = title_match.group(1) if title_match else f.stem.replace("-", " ").title()

            # Extract facts
            facts = re.findall(r"^\d+\.\s+(.+)", content, re.MULTILINE)

            # Extract related links
            related = re.findall(r"(?:memory|brain)/(\w+)/(\w+)", content)

            graph.add_entity(eid, name, cat_dir.name, facts)
            all_content[eid] = content.lower()

            # Add relations from Related section
            for rel_cat, rel_slug in related:
                target = f"{rel_cat}/{rel_slug}"
                graph.add_relation(eid, target, "references", 0.8,
                                   f"Linked in {eid} Related section")

    # Detect implicit relations from content overlap
    entity_list = list(all_content.items())
    for i, (eid_a, content_a) in enumerate(entity_list):
        for eid_b, content_b in entity_list[i+1:]:
            # Check if entity B's name appears in entity A's content
            name_b = graph.entities[eid_b]["name"].lower()
            name_a = graph.entities[eid_a]["name"].lower()

            if name_b in content_a:
                graph.add_relation(eid_a, eid_b, "mentions", 0.7,
                                   f"{eid_a} mentions {name_b}")
            if name_a in content_b:
                graph.add_relation(eid_b, eid_a, "mentions", 0.7,
                                   f"{eid_b} mentions {name_a}")

            # Check fact overlap
            facts_a = set(graph.entities[eid_a].get("facts", []))
            facts_b = set(graph.entities[eid_b].get("facts", []))
            if facts_a and facts_b:
                words_a = set()
                for f in facts_a:
                    words_a.update(w.lower() for w in f.split() if len(w) > 4)
                words_b = set()
                for f in facts_b:
                    words_b.update(w.lower() for w in f.split() if len(w) > 4)
                overlap = words_a & words_b
                if len(overlap) >= 3:
                    graph.add_relation(eid_a, eid_b, "co-occur", 0.5,
                                       f"Shared terms: {', '.join(list(overlap)[:5])}")

    # Try to enhance with LightRAG
    lightrag_entities = _query_lightrag(brain_dir)
    if lightrag_entities:
        print(f"  [+] LightRAG: {len(lightrag_entities)} additional entities")

    # Save
    graph.save(brain_dir)
    print(f"\n[OK] Knowledge graph built:")
    print(f"     Entities: {len(graph.entities)}")
    print(f"     Relations: {len(graph.relations)}")
    print(f"     Saved to: {GRAPH_FILE}")

    return graph


def _query_lightrag(brain_dir):
    """Try to query LightRAG for additional context."""
    try:
        req = urllib.request.Request(f"{LIGHTRAG_URL}/health")
        urllib.request.urlopen(req, timeout=3)
        # LightRAG is available - could query it here
        return []
    except:
        return None


# ─── Query Engine ───

def query_graph(brain_dir, query):
    """Multi-hop reasoning query on the knowledge graph."""
    graph_path = brain_dir / GRAPH_FILE
    if not graph_path.exists():
        print("[!] No graph found. Run 'kg.py build' first.")
        return

    data = json.loads(graph_path.read_text(encoding="utf-8"))
    graph = KnowledgeGraph()
    graph.entities = data.get("entities", {})
    for r in data.get("relations", []):
        graph.relations.append(r)

    query_lower = query.lower()

    # Find entities matching the query
    matching = []
    for eid, entity in graph.entities.items():
        score = 0
        name = entity["name"].lower()
        if query_lower in name or name in query_lower:
            score += 10
        for fact in entity.get("facts", []):
            if query_lower in fact.lower():
                score += 5
        if score > 0:
            matching.append((score, eid, entity))

    matching.sort(reverse=True)

    if not matching:
        print(f"[ ] No entities found matching: '{query}'")
        return

    print(f"Knowledge Graph Query: '{query}'\n")

    for score, eid, entity in matching[:5]:
        print(f"  [{score}] {eid}: {entity['name']}")
        if entity.get("facts"):
            print(f"       Facts: {len(entity['facts'])}")

        # Show 1-hop neighbors
        neighbors = graph.get_neighbors(eid, max_depth=1)
        if neighbors:
            neighbor_names = []
            for nid, depth in neighbors[:5]:
                n = graph.entities.get(nid, {})
                neighbor_names.append(f"{n.get('name', nid)}")
            print(f"       Connected to: {', '.join(neighbor_names)}")
        print()


def find_path(brain_dir, entity_a, entity_b):
    """Find path between two entities."""
    graph_path = brain_dir / GRAPH_FILE
    if not graph_path.exists():
        print("[!] No graph found. Run 'kg.py build' first.")
        return

    data = json.loads(graph_path.read_text(encoding="utf-8"))
    graph = KnowledgeGraph()
    graph.entities = data.get("entities", {})
    for r in data.get("relations", []):
        graph.relations.append(r)

    # Find matching entity IDs
    def find_entity(slug):
        slug_lower = slug.lower()
        for eid, entity in graph.entities.items():
            if slug_lower in eid.lower() or slug_lower in entity["name"].lower():
                return eid
        return None

    start = find_entity(entity_a)
    end = find_entity(entity_b)

    if not start:
        print(f"[!] Entity not found: '{entity_a}'")
        return
    if not end:
        print(f"[!] Entity not found: '{entity_b}'")
        return

    path = graph.find_path(start, end)
    if path:
        print(f"Path from {start} to {end}:\n")
        for i, eid in enumerate(path):
            entity = graph.entities.get(eid, {})
            arrow = " -> " if i < len(path) - 1 else ""
            print(f"  {entity.get('name', eid)} ({eid}){arrow}")
    else:
        print(f"[ ] No path found between '{entity_a}' and '{entity_b}'")


def show_clusters(brain_dir):
    """Show entity clusters."""
    graph_path = brain_dir / GRAPH_FILE
    if not graph_path.exists():
        print("[!] No graph found. Run 'kg.py build' first.")
        return

    data = json.loads(graph_path.read_text(encoding="utf-8"))
    graph = KnowledgeGraph()
    graph.entities = data.get("entities", {})
    for r in data.get("relations", []):
        graph.relations.append(r)

    clusters = graph.find_clusters()
    print(f"Entity Clusters ({len(clusters)}):\n")
    for c in sorted(clusters, key=lambda x: -x["size"]):
        entities = [graph.entities.get(eid, {}).get("name", eid) for eid in c["entities"]]
        print(f"  Cluster {c['id']} ({c['size']} entities):")
        for e in entities:
            print(f"    - {e}")
        print()


def show_stats(brain_dir):
    """Show graph statistics."""
    graph_path = brain_dir / GRAPH_FILE
    if not graph_path.exists():
        print("[!] No graph found. Run 'kg.py build' first.")
        return

    data = json.loads(graph_path.read_text(encoding="utf-8"))
    entities = data.get("entities", {})
    relations = data.get("relations", {})

    # Count by category
    by_cat = defaultdict(int)
    for eid, e in entities.items():
        by_cat[e.get("category", "?")] += 1

    # Count by relation type
    by_type = defaultdict(int)
    for r in relations:
        by_type[r.get("type", "?")] += 1

    # Most connected entities
    connections = defaultdict(int)
    for r in relations:
        connections[r["source"]] += 1
        connections[r["target"]] += 1

    print(f"Knowledge Graph Statistics")
    print(f"{'='*40}")
    print(f"Generated:  {data.get('generated_at', '?')}")
    print(f"Entities:   {len(entities)}")
    print(f"Relations:  {len(relations)}")
    print()

    print("Entities by Category:")
    for cat, count in sorted(by_cat.items(), key=lambda x: -x[1]):
        print(f"  {cat}: {count}")
    print()

    print("Relations by Type:")
    for rtype, count in sorted(by_type.items(), key=lambda x: -x[1]):
        print(f"  {rtype}: {count}")
    print()

    if connections:
        print("Most Connected:")
        for eid, count in sorted(connections.items(), key=lambda x: -x[1])[:5]:
            name = entities.get(eid, {}).get("name", eid)
            print(f"  {name}: {count} connections")


def visualize(brain_dir):
    """Text-based graph visualization."""
    graph_path = brain_dir / GRAPH_FILE
    if not graph_path.exists():
        print("[!] No graph found. Run 'kg.py build' first.")
        return

    data = json.loads(graph_path.read_text(encoding="utf-8"))
    entities = data.get("entities", {})
    relations = data.get("relations", [])

    if not entities:
        print("[ ] No entities in graph.")
        return

    print(f"Knowledge Graph Visualization")
    print(f"{'='*50}\n")

    # Group by category
    by_cat = defaultdict(list)
    for eid, e in entities.items():
        by_cat[e["category"]].append(eid)

    # Build adjacency for display
    adj = defaultdict(list)
    for r in relations:
        adj[r["source"]].append((r["target"], r["type"]))
        adj[r["target"]].append((r["source"], r["type"]))

    for cat, eids in sorted(by_cat.items()):
        print(f"[{cat}]")
        for eid in sorted(eids):
            e = entities[eid]
            connections = adj.get(eid, [])
            conn_str = ""
            if connections:
                targets = [entities.get(t, {}).get("name", t) for t, _ in connections[:3]]
                conn_str = f" --[{connections[0][1]}]--> {', '.join(targets)}"
                if len(connections) > 3:
                    conn_str += f" (+{len(connections)-3} more)"
            print(f"  {e['name']}{conn_str}")
        print()


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    brain_dir = get_brain_dir()
    cmd = sys.argv[1]

    if cmd == "build":
        build_graph(brain_dir)
    elif cmd == "query":
        if len(sys.argv) < 3:
            print("Usage: kg.py query 'query text'"); sys.exit(1)
        query_graph(brain_dir, sys.argv[2])
    elif cmd == "path":
        if len(sys.argv) < 4:
            print("Usage: kg.py path <entity_a> <entity_b>"); sys.exit(1)
        find_path(brain_dir, sys.argv[2], sys.argv[3])
    elif cmd == "cluster":
        show_clusters(brain_dir)
    elif cmd == "stats":
        show_stats(brain_dir)
    elif cmd == "visualize":
        visualize(brain_dir)
    else:
        print(f"[!] Unknown: {cmd}")
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
