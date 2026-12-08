# CLAUDE.md

@AGENTS.md

## Key Reminders

- Read [AGENTS.md](AGENTS.md) for project context, workflow, and code map.
- **Atomic vs. Architectural**: Default to **atomic, scoped** changes (which can include a few small related edits in one go within the existing architecture). **Architectural** changes (structure, routes, data formats, auth, dependencies) are welcome when needed, but call them out explicitly and align with the human first.
- If you spot something surprising or a broader idea outside the current task, add a short entry to [AGENT_NOTES.md](AGENT_NOTES.md) for human review rather than folding it in on the fly.
- Follow the loop: **change → `venv/bin/python3 -m unittest discover -s tests -t . -v` → give the human a short browser checklist** (from `AGENTS.md`) to test locally on `http://127.0.0.1:8080`.
