---
name: agent-brain
slug: agent-brain
version: 0.1.0
description: "Universal cognitive engine for OpenClaw agents. Auto-activating memory, learning, reasoning, and self-improvement. Zero external deps."
metadata:
  clawdbot:
    emoji: "🧠"
    category: cognition
    requires:
      bins: []
    os: [linux, darwin, win32]
---

# Agent Brain 🧠

The cognitive engine that makes any OpenClaw agent genuinely intelligent.
Auto-activating on every message. Compounds over time. Zero config required.

## What This Does

Transforms a reactive chatbot into a cognitive agent with:

- **Structured Memory** — People, projects, preferences, facts. Organized, searchable, auto-pruned.
- **Active Learning** — Captures corrections, patterns, and discoveries. Promotes what works, decays what doesn't.
- **Live State** — Tracks what you're working on, what's been done today, current focus.
- **Reasoning Engine** — Task decomposition, self-evaluation, decision logging with reasoning chains.
- **Daily Logging** — Activity tracking with streak counting.
- **Self-Healing** — Auto-validates setup, fixes issues, maintains brain health.

## Quick Start (30 seconds)

```bash
# 1. Copy skills/agent-brain/ to your OpenClaw workspace skills/ directory
# 2. Run the installer:
py skills/agent-brain/scripts/install.py

# 3. Add to AGENTS.md (or copy from templates/agents-brain-section.md)
```

That's it. Your agent is now cognitive.

## Scripts

### Master Router
| Script | Purpose | Example |
|--------|---------|---------|
| `brain.py` | Master command router | `py brain.py status` |

### Core
| Script | Purpose | Example |
|--------|---------|---------|
| `init.py` | Initialize brain directory | `py init.py` |
| `install.py` | Full one-command setup | `py install.py` |
| `doctor.py` | Validate and auto-fix setup | `py doctor.py --fix --verbose` |
| `maintain.py` | Run maintenance cycle | `py maintain.py --verbose` |
| `snapshot.py` | Generate status report | `py snapshot.py --format md` |

### Memory & Learning
| Script | Purpose | Example |
|--------|---------|---------|
| `memory.py` | Memory CRUD operations | `py memory.py add people alice --fact "Dev"` |
| `logger.py` | Daily activity logging | `py logger.py log "did X"` |
| `learn.py` | Learning management | (auto via AGENTS.md) |

### Reasoning
| Script | Purpose | Example |
|--------|---------|---------|
| `think.py` | Reasoning engine | `py think.py decompose "complex task"` |
| `session.py` | Session lifecycle | `py session.py start / checkpoint / end` |

### Intelligence
| Script | Purpose | Example |
|--------|---------|---------|
| `digest.py` | Intelligence digests | `py digest.py daily / weekly / evolution` |
| `relate.py` | Relationship mapping | `py relate.py scan / show / graph` |
| `recall.py` | Semantic vector search | `py recall.py search "query"` |
| `kg.py` | Knowledge graph engine | `py kg.py build / query / stats` |

## Architecture

```
brain/
├── state.json                    # LIVE: current session state
├── config.json                   # Brain configuration
├── memory/
│   ├── people/{name}.md          # Who's who, relationships
│   ├── projects/{name}.md        # Active projects, status
│   ├── decisions/{topic}.md      # Key decisions and reasoning
│   ├── preferences/{domain}.md   # User preferences by domain
│   └── facts/{topic}.md          # General knowledge
├── learnings/
│   ├── corrections.md            # User corrections (last 50)
│   ├── patterns.md               # Recurring patterns (confidence-scored)
│   ├── preferences.md            # Confirmed preferences
│   ├── evaluations.md            # Self-evaluation scores
│   └── reasoning.md              # Reasoning chains
├── log/
│   └── {YYYY-MM-DD}.md          # Daily activity log
└── archive/                      # Cold storage (auto-managed)
```

## How It Works

### Every Message (Auto — <50 tokens)
1. Glance `brain/state.json` for current focus
2. If relevant entity mentioned → load memory file
3. Apply known patterns

### After Every Response (Auto — <100 tokens)
1. Corrected? → `learnings/corrections.md`
2. Discovered? → `learnings/patterns.md`
3. New entity? → `memory/{category}/{slug}.md`
4. Activity? → `log/{today}.md`

### Periodic (Cron or manual)
1. **Promote** — patterns used 3+ → confidence increases
2. **Decay** — memory unused 30d → warm; 90d → archive
3. **Compact** — corrections over 50 → trim oldest
4. **Health** — score 0-100 with issue detection

## Memory Format

```markdown
# {Title}
*Created: {date} | Updated: {date}*

## Context
{why this exists}

## Key Facts
1. {fact} *(date)*

## Related
{links to other memory files}

---
*Confidence: high|medium|low | Last verified: {date}*
```

## Commands (for AGENTS.md)

All commands can be run via the master router: `py skills/agent-brain/brain.py <command>`

| User says | Action |
|-----------|--------|
| "brain status" | `brain.py status` |
| "brain health" | `brain.py health` |
| "brain log" | `brain.py log` |
| "brain streak" | `brain.py streak` |
| "brain digest" | `brain.py digest` |
| "weekly digest" | `brain.py weekly` |
| "brain evolution" | `brain.py evolution` |
| "what do you know about X?" | `brain.py query "X"` (semantic if Ollama, text otherwise) |
| "how is X related to Y?" | `brain.py related X` |
| "brain graph" | `brain.py graph` |
| "brain compact" | `brain.py compact` |
| "brain embed" | `brain.py embed` |
| "decompose task X" | `brain.py think "X"` |
| "brain export" | `brain.py status --format md` |

## Rules

1. **Never invent memory** — if not stored, say so
2. **Cite sources** — "Based on brain/memory/projects/x.md..."
3. **No secrets** — never store passwords/tokens
4. **Ask first** — before storing third-party private info
5. **Graceful degradation** — reinitialize if corrupt, never fail silently

## Tier Roadmap

### Tier 1: Core Cognition ✅
- Structured memory files with templates
- Learning capture (corrections, patterns, preferences)
- Live state tracking
- Daily activity logs with streaks
- Auto-maintenance (promote, decay, compact)
- Health monitoring with doctor
- One-command install

### Tier 2: Enhanced Reasoning ✅
- Task decomposition with tracking
- Self-evaluation scoring
- Decision logging with reasoning chains
- Reasoning chain capture
- Session lifecycle (start/checkpoint/end)
- Session arc capture and history
- Daily/weekly/evolution digests
- Cross-memory relationship detection
- Relationship graph

### Tier 3: Semantic Recall ✅
- Ollama qwen3-embedding:0.6b vector embeddings
- Semantic search across all memory ("you mentioned X")
- Find related entities by semantic similarity
- Auto-embed on memory changes (incremental)
- Graceful fallback to text search if Ollama unavailable

### Tier 4: Knowledge Graph ✅
- Self-contained entity-relationship graph from memory
- Multi-hop graph queries ("if X mentions Y and Y references Z")
- Path finding between entities
- Entity cluster detection
- Text-based graph visualization
- Auto-detects implicit relations from content
- LightRAG integration when available (optional)
- Weekly auto-rebuild via cron

## License

MIT
