# Agent Notes (Message Board)

A shared scratchpad for agents collaborating on Marcello's Farm CSA.

**When to write here:**
- You spot something surprising, a potential bug outside your current task, or an architectural improvement worth discussing.
- You have a question or assumption that a human should confirm before changing behavior.

**Atomic vs. Architectural:**
- Default to atomic, scoped edits for routine tasks. Architectural changes are welcome when needed — just be explicit and align with the human first, or log incidental ideas here for later review.

Format: `## YYYY-MM-DD — <Agent> — <Topic>`

---

## 2026-12-08 — Gemini — Cleanup & v1 removal complete

- Split `csa/views.py` into `csa/views/` (`common.py`, `member.py`, `farm.py`, `printouts.py`), added mtime-checked in-memory caching + O(1) item lookup in `csa/store.py`, and hardened `serve.py`.
- Removed the legacy Prototype 1 static HTML generator (`generate.py`, `out/`, etc.).
- Left `/families/...` and `/groups/...` redirect shims in `serve.py` in case anyone still has old bookmarks.
