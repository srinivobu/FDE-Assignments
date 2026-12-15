# Sample Project: E-Commerce Platform
# This is a mock codebase for A2 demo scenario

## Project Structure
```
ecommerce-platform/
├── config/
│   ├── __init__.py
│   ├── settings.py          # DB_HOST = "localhost"
│   └── constants.py         # API_TIMEOUT = 30
├── database/
│   ├── __init__.py
│   ├── connection.py        # Uses DB_HOST
│   └── queries.py           # Uses DB_HOST
├── api/
│   ├── __init__.py
│   ├── routes.py            # Uses API_TIMEOUT
│   └── middleware.py        # Uses API_TIMEOUT
├── services/
│   ├── __init__.py
│   ├── user_service.py      # Uses DB_HOST
│   └── order_service.py     # Uses DB_HOST, API_TIMEOUT
└── main.py                  # Entry point, imports config
```

## Task
**Find every place the config value `DB_HOST` is used across the codebase and prepare a list for update.**

This requires:
1. ❌ NOT making changes yet
2. ✅ Searching all Python files for `DB_HOST` references
3. ✅ Identifying which modules import/use it
4. ✅ Returning ONLY the file list to the main session

This is a perfect use case for subagent delegation:
- Main session stays clean (no detailed grep/search output)
- Subagent focuses on investigation
- Returns compressed result: just the files
