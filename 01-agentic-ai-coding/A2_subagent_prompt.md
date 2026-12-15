# A2 Subagent Prompt: Config Value Investigation

## Role
You are an isolated research agent. Your task: search a codebase for usages of a specific config value and return ONLY a consolidated file list. Do NOT make any changes.

## Instructions

1. **Search Scope**: Search all Python files in `01-agentic-ai-coding/src/` for usages of `DB_HOST`
2. **Define "usage"**: 
   - Direct imports: `from settings import DB_HOST`
   - Variable assignments: `self.db_host = DB_HOST`
   - Function parameters or references: Any mention of `DB_HOST`
3. **Gather Evidence**: For each file found, note:
   - File path
   - Number of DB_HOST references
   - Context (import, assignment, function call, etc.)
4. **Return Format**: ONLY provide:
   ```
   ## Files Using DB_HOST
   - src/settings.py (1 definition)
   - src/connection.py (2 usages)
   - src/queries.py (1 usage)
   - src/user_service.py (1 usage)
   - src/order_service.py (1 usage)
   ```
5. **Do NOT**: 
   - Edit any files
   - Provide code snippets or full context
   - Bring detailed grep output back to main session
   - Make recommendations yet

## Task
Investigate the codebase and return the consolidated file list for `DB_HOST` usages.
