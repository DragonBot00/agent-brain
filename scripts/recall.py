#!/usr/bin/env python3
"""
Agent Brain Semantic Recall
Vector-embedded memory search using Ollama.

Usage:
  python3 recall.py embed              -- embed all memory files
  python3 recall.py search "query"     -- semantic search across all memory
  python3 recall.py related <entity>   -- find semantically related memories
  python3 recall.py status             -- show embedding index status
"""

import json, math, os, re, sys, urllib.request
from datetime import datetime, timezone
from pathlib import Path
from collections import defaultdict

DEFAULT_BRAIN_DIR = "brain"
OLLAMA_URL = "http://localhost:11434"
EMBED_MODEL = "qwen3-embedding:0.6b"
INDEX_FILE = "embeddings.json"


def get_brain_dir():
    cwd = Path.cwd()
    for c in [cwd / "brain", cwd.parent / "brain"]:
        if (c / "state.json").exists():
            return c
    return Path(DEFAULT_BRAIN_DIR)


def now_iso():
    return datetime.now(timezone.utc).isoformat()


# ─── Ollama Embedding ───

def get_embedding(text, model=EMBED_MODEL):
    """Get embedding vector from Ollama."""
    url = f"{OLLAMA_URL}/api/embeddings"
    payload = json.dumps({"model": model, "prompt": text}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read())
            return data.get("embedding", [])
    except Exception as e:
        print(f"[!] Embedding error: {e}")
        return []


def cosine_similarity(a, b):
    """Compute cosine similarity between two vectors."""
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


# ─── Index Management ───

def load_index(brain_dir):
    """Load the embedding index."""
    idx_path = brain_dir / INDEX_FILE
    if idx_path.exists():
        return json.loads(idx_path.read_text(encoding="utf-8"))
    return {"version": "1.0", "generated_at": None, "entries": {}}


def save_index(brain_dir, index):
    """Save the embedding index."""
    idx_path = brain_dir / INDEX_FILE
    index["generated_at"] = now_iso()
    idx_path.write_text(json.dumps(index, indent=2), encoding="utf-8")


# ─── Embed All Memory ───

def embed_all(brain_dir, force=False):
    """Embed all memory files and learning entries."""
    index = load_index(brain_dir)
    entries = index.get("entries", {})
    embedded = 0
    skipped = 0

    print(f"Embedding memory files (model: {EMBED_MODEL})...\n")

    # Embed memory files
    memory_dir = brain_dir / "memory"
    if memory_dir.exists():
        for cat_dir in memory_dir.iterdir():
            if not cat_dir.is_dir() or cat_dir.name in ("README.md", "graph.json"):
                continue
            for f in cat_dir.glob("*.md"):
                key = f"memory/{cat_dir.name}/{f.stem}"
                mtime = f.stat().st_mtime

                # Skip if not changed
                existing = entries.get(key, {})
                if not force and existing.get("mtime") == mtime:
                    skipped += 1
                    continue

                content = f.read_text(encoding="utf-8")
                # Truncate for embedding (keep first 1000 chars)
                text = content[:1000]

                print(f"  Embedding {key}...")
                vec = get_embedding(text)
                if vec:
                    entries[key] = {
                        "type": "memory",
                        "category": cat_dir.name,
                        "name": f.stem,
                        "mtime": mtime,
                        "content_preview": content[:200],
                        "embedding": vec,
                        "embedded_at": now_iso(),
                    }
                    embedded += 1
                else:
                    print(f"    [!] Failed to embed {key}")

    # Embed learning entries
    learnings_dir = brain_dir / "learnings"
    if learnings_dir.exists():
        for fname in ["corrections.md", "patterns.md", "preferences.md", "evaluations.md", "reasoning.md"]:
            fp = learnings_dir / fname
            if not fp.exists():
                continue
            content = fp.read_text(encoding="utf-8")
            entries_list = [l.strip() for l in content.split("\n") if l.strip().startswith("- [")]
            if not entries_list:
                continue

            # Embed the whole learning file
            key = f"learnings/{fname}"
            mtime = fp.stat().st_mtime
            existing = entries.get(key, {})
            if not force and existing.get("mtime") == mtime:
                skipped += 1
                continue

            text = "\n".join(entries_list)[:1000]
            print(f"  Embedding {key} ({len(entries_list)} entries)...")
            vec = get_embedding(text)
            if vec:
                entries[key] = {
                    "type": "learning",
                    "category": "learnings",
                    "name": fname,
                    "mtime": mtime,
                    "content_preview": "\n".join(entries_list[:3])[:200],
                    "embedding": vec,
                    "embedded_at": now_iso(),
                }
                embedded += 1

    index["entries"] = entries
    save_index(brain_dir, index)

    print(f"\n[OK] Embedded: {embedded} files")
    print(f"[OK] Skipped (unchanged): {skipped}")
    print(f"[OK] Total in index: {len(entries)}")
    print(f"[OK] Index saved to: {INDEX_FILE}")


# ─── Semantic Search ───

def search(brain_dir, query, top_k=5, min_score=0.3):
    """Semantic search across all embedded memory."""
    index = load_index(brain_dir)
    entries = index.get("entries", {})

    if not entries:
        print("[!] No embeddings found. Run 'recall.py embed' first.")
        return []

    print(f"Searching for: '{query}'\n")
    query_vec = get_embedding(query)
    if not query_vec:
        print("[!] Failed to embed query.")
        return []

    # Score all entries
    scores = []
    for key, entry in entries.items():
        vec = entry.get("embedding", [])
        if not vec:
            continue
        score = cosine_similarity(query_vec, vec)
        if score >= min_score:
            scores.append((score, key, entry))

    # Sort by score
    scores.sort(reverse=True)

    if not scores:
        print(f"[ ] No results found (min score: {min_score})")
        return []

    print(f"Found {len(scores)} results (showing top {min(top_k, len(scores))}):\n")
    results = []
    for i, (score, key, entry) in enumerate(scores[:top_k], 1):
        preview = entry.get("content_preview", "")[:100].replace("\n", " ")
        print(f"  {i}. [{score:.3f}] {key}")
        print(f"     {preview}...")
        results.append({"score": score, "key": key, "entry": entry})
        print()

    return results


def find_related(brain_dir, entity_slug, top_k=5):
    """Find memories semantically related to a specific entity."""
    index = load_index(brain_dir)
    entries = index.get("entries", {})

    # Find the entity's embedding
    entity_key = None
    entity_vec = None
    for key, entry in entries.items():
        if entity_slug.lower() in key.lower():
            entity_key = key
            entity_vec = entry.get("embedding", [])
            break

    if not entity_vec:
        print(f"[!] No embedding found for: '{entity_slug}'")
        print("    Run 'recall.py embed' to ensure all memory is embedded.")
        return []

    print(f"Related to: {entity_key}\n")

    # Score against all other entries
    scores = []
    for key, entry in entries.items():
        if key == entity_key:
            continue
        vec = entry.get("embedding", [])
        if not vec:
            continue
        score = cosine_similarity(entity_vec, vec)
        scores.append((score, key, entry))

    scores.sort(reverse=True)

    if not scores:
        print("[ ] No related memories found.")
        return []

    print(f"Top {min(top_k, len(scores))} related:\n")
    for i, (score, key, entry) in enumerate(scores[:top_k], 1):
        preview = entry.get("content_preview", "")[:80].replace("\n", " ")
        print(f"  {i}. [{score:.3f}] {key}")
        print(f"     {preview}...")
    print()

    return scores[:top_k]


# ─── Status ───

def show_status(brain_dir):
    """Show embedding index status."""
    index = load_index(brain_dir)
    entries = index.get("entries", {})

    print(f"Semantic Recall Status")
    print(f"{'='*40}")
    print(f"Model:      {EMBED_MODEL}")
    print(f"Ollama:     {OLLAMA_URL}")
    print(f"Index file: {INDEX_FILE}")
    print(f"Generated:  {index.get('generated_at', 'never')}")
    print(f"Entries:    {len(entries)}")
    print()

    by_type = defaultdict(int)
    by_cat = defaultdict(int)
    for key, entry in entries.items():
        by_type[entry.get("type", "?")] += 1
        by_cat[entry.get("category", "?")] += 1

    if by_type:
        print("By Type:")
        for t, c in sorted(by_type.items()):
            print(f"  {t}: {c}")
        print()

    if by_cat:
        print("By Category:")
        for cat, c in sorted(by_cat.items()):
            print(f"  {cat}: {c}")
        print()

    # Check Ollama connectivity
    try:
        req = urllib.request.Request(f"{OLLAMA_URL}/api/tags")
        urllib.request.urlopen(req, timeout=5)
        print("Ollama:     CONNECTED")
    except:
        print("Ollama:     DISCONNECTED")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    brain_dir = get_brain_dir()
    cmd = sys.argv[1]

    if cmd == "embed":
        force = "--force" in sys.argv
        embed_all(brain_dir, force)
    elif cmd == "search":
        if len(sys.argv) < 3:
            print("Usage: recall.py search 'query' [--top N] [--min-score 0.3]"); sys.exit(1)
        query = sys.argv[2]
        top_k = 5
        min_score = 0.3
        args = sys.argv[3:]
        for i, a in enumerate(args):
            if a == "--top" and i+1 < len(args): top_k = int(args[i+1])
            elif a == "--min-score" and i+1 < len(args): min_score = float(args[i+1])
        search(brain_dir, query, top_k, min_score)
    elif cmd == "related":
        if len(sys.argv) < 3:
            print("Usage: recall.py related <entity>"); sys.exit(1)
        find_related(brain_dir, sys.argv[2])
    elif cmd == "status":
        show_status(brain_dir)
    else:
        print(f"[!] Unknown: {cmd}")
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
