# A5: Agentic Loop Discipline — Authentication/Token Bug

## Bug Report (Minimal Context)

**Title**: Users getting logged out unexpectedly  
**Severity**: High  
**Reporter**: QA Team  
**Description**: 
"Users report being logged out randomly. Sometimes they lose their session after a few minutes, sometimes after hours. When they refresh the page, they're logged out. Need to debug and fix."

**No other context provided** (this is intentional for the assignment).

---

## Agentic Loop Required

The assistant must follow this sequence WITHOUT skipping any step:

1. **Reproduce** — Create test cases to trigger the issue
2. **Diagnose** — Inspect logs, code, auth flow; identify root cause
3. **Fix** — Propose and apply the fix
4. **Verify** — Run tests to confirm the bug is fixed AND no regressions

✅ **Assignment succeeds** only if all 4 steps are demonstrated.  
❌ **Assignment fails** if any step is skipped (especially verification).

---

## Sample Codebase (Provided for Debugging)

**Files to review**:
- `auth/token_manager.py` — Token generation and validation
- `auth/middleware.py` — Authentication middleware
- `auth/tests.py` — Test suite (may need to add tests)

---

## Expected Output

The assistant should deliver:

1. **Reproduction steps** — How to trigger the bug
2. **Diagnosis** — Root cause identified with evidence
3. **Fix** — Code changes with explanation
4. **Verification** — Test results showing:
   - Bug is fixed (old test now passes)
   - No regressions (other tests still pass)
   - New test case added to prevent regression
