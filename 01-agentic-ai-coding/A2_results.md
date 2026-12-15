# A2: Subagent Context Management — Demo Scenario Complete

## Overview
Demonstrates how to delegate codebase investigation to a subagent, keeping the main session context clean by returning only the compressed result.

## Scenario
**Task**: "Find every place the config value `DB_HOST` is used in an unfamiliar codebase and prepare for update."

**Why subagent?** Investigation would pollute main session with:
- 20+ lines of grep output
- Multiple file paths
- Noise vs. signal

## Deliverables Created

### 1. Sample Codebase (src/)
```
src/
├── settings.py        — Config definition (DB_HOST = "localhost")
├── connection.py      — Imports and uses DB_HOST
├── queries.py         — Imports and uses DB_HOST
├── routes.py          — Uses API_TIMEOUT (not DB_HOST)
├── user_service.py    — Imports and uses DB_HOST
└── order_service.py   — Imports and uses both DB_HOST, API_TIMEOUT
```

**Key Pattern**: DB_HOST appears in settings.py and is imported/used in 4 service files.

### 2. Subagent Prompt (A2_subagent_prompt.md)
```
Instructions for isolated research agent:
- Search for DB_HOST usages
- Return ONLY file list + reference count
- NO code changes, NO detailed output
- NO recommendations yet
```

### 3. Subagent Results (A2_subagent_results.md)
```
Files Using DB_HOST:
- src/settings.py (1 definition)
- src/connection.py (2 usages)
- src/queries.py (1 usage)
- src/user_service.py (1 usage)
- src/order_service.py (1 usage)

Total: 5 files, 6 references
```

## Pattern Demonstrated

**Without Subagent (pollutes main context):**
```
grep -r "DB_HOST" src/ | wc -l
connection.py:5: from settings import DB_HOST
connection.py:7:   self.host = DB_HOST
queries.py:3: from settings import DB_HOST
...
[20+ lines of output in main session]
```

**With Subagent (clean):**
1. Main session: "Find DB_HOST usage"
2. Subagent investigates, returns: "5 files affected"
3. Main session: Ready to plan changes without noise

## Key Learnings
✓ Subagent stays focused on investigation only
✓ Returns compressed result (file list, not raw grep)
✓ Main session stays clean for decision-making
✓ Next step: Main session decides what to do with file list

## How This Would Continue
1. Main session reviews: "5 files, DB_HOST appears in all"
2. Main session decides: "Refactor to environment variable"
3. **New subagent** (or same): Apply changes to those 5 files
4. Main session: Verify tests pass

This separates concerns:
- Investigation agent = read-only, returns facts
- Implementation agent = makes changes, verifies tests
- Main session = orchestrates and decides

---

**Files for Review**:
- Scenario description: `A2_scenario_description.md`
- Subagent prompt: `A2_subagent_prompt.md`
- Subagent results: `A2_subagent_results.md`
- Sample codebase: `src/*.py`
