# Agent Brain — Activation Template
# Add this section to your AGENTS.md file.

## 🧠 Agent Brain (Cognitive Engine)
The brain auto-activates every message. Follow these protocols:

### On Session Start (first message only)
1. Read `brain/state.json` — get current focus, active tasks, session count
2. If `state.json` doesn't exist, run `python3 skills/agent-brain/scripts/init.py`
3. Increment `total_sessions` and set `started_at` to now

### On EVERY Message (silent, <50 tokens)
1. Glance at `brain/state.json` — what's the current focus?
2. If message mentions a known project/person → load relevant `brain/memory/{category}/{slug}.md`
3. If message matches a known pattern → apply the learning
4. Update `messages_this_session` in state

### After EVERY Response (silent, <100 tokens)
1. **Did user correct me?** → Append to `brain/learnings/corrections.md`:
   ```
   - [YYYY-MM-DD] {what went wrong} → {what to do instead}
   ```
2. **Did I discover something new?** → Log to `brain/learnings/patterns.md`:
   ```
   - [YYYY-MM-DD] {discovery} | used: 1 times | confidence: low
   ```
3. **New entity (person/project/fact)?** → Run:
   ```bash
   python3 skills/agent-brain/scripts/memory.py add {category} {slug} --fact "fact" --context "why"
   ```
4. **Update state** — adjust `current_focus`, add to `completed_today` if task done
5. **Log significant activity** to daily log:
   ```bash
   python3 skills/agent-brain/scripts/logger.py log "did X"
   ```

### On Task Completion
1. Move task from `active` → `completed_today` in state.json
2. Log to daily: `python3 skills/agent-brain/scripts/logger.py log "completed: task name"`
3. If new thing learned → update learnings

### On Session End (last message or timeout)
1. Run cleanup: if `completed_today` has items, note them in daily log
2. Reset `messages_this_session` = 0 in state.json
3. If session was significant (>10 messages), consider running maintenance

### Brain Commands (when user asks)
| User says | Command |
|-----------|---------|
| "brain status" / "brain snapshot" | `python3 skills/agent-brain/scripts/snapshot.py` |
| "brain health" | `python3 skills/agent-brain/scripts/maintain.py` |
| "brain log" / "what happened today" | `python3 skills/agent-brain/scripts/logger.py today` |
| "brain streak" | `python3 skills/agent-brain/scripts/logger.py streak` |
| "what do you know about X?" | `python3 skills/agent-brain/scripts/memory.py query "X"` |
| "brain compact" / "maintain brain" | `python3 skills/agent-brain/scripts/maintain.py --verbose` |
| "forget X" | Remove X from memory (confirm first) |
| "brain export" | `python3 skills/agent-brain/scripts/snapshot.py --format md` |

### State File Quick Reference (`brain/state.json`)
```jsonc
{
  "session": {
    "current_focus": "what we're working on right now"  // update this
  },
  "tasks": {
    "active": ["task 1"],          // add here when starting
    "completed_today": ["task 2"], // move here when done
    "blocked": ["task 3"]          // add here if blocked
  }
}
```

### Rules
1. Never store secrets/tokens/passwords in brain files
2. Never invent memory — if not stored, say "I don't have that stored yet"
3. Cite sources when using memory: "Based on brain/memory/projects/x.md..."
4. Ask before storing private third-party information
5. Brain files are plain markdown — human-readable and editable
