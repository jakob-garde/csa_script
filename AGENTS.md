# Marcello's Farm CSA

Context for work in this repo. Marcello's Farm ([marcellosfarm.se](https://marcellosfarm.se/)) is a biodynamic, KRAV-certified farm at Ugerupsdal, outside Kristianstad, started by Marcel van Sitteren and Inge Schwagermann. Members share the harvest through a weekly (sometimes bi-weekly) order list, picked up at drop-off points around Skåne.

Volunteers maintain this system; agents are treated as community collaborators for coding and systems design. Maintenance time is scarce, so keep the codebase small, inspectable, and dependency-light (Python stdlib + `openpyxl`, plain HTML/CSS/minimal JS, no build step).

## Weekly Flow

1. **Order list (Google Sheet)**: Each pickup point is a tab; each family has an amount + note column pair. Column A holds items, split by literal empty-data signalling header rows agreed with Inge: `Grönsaker`, `Mejeri`, `Nötkött`, `Små Plantor`. Copying items across tabs and formatting stay in Apps Script (`current_gscode/`).
2. **Lock & Pull**: Inge locks the sheet; Farm pulls it via `/farm/` into an immutable base snapshot (`data/week.json`), archiving any previous week + edits to `data/archive/`.
3. **Picking (paper)**: Farm prints the **Picking List** (`/farm/print/all-totals`) to take into the fields.
4. **Post-lock adjustments (screen)**: Back from the field, Farm edits individual family amounts and notes in `/farm/` (By Item, By Group, or All Items). Edits live separately in `data/edits.json`; base values are never overwritten, and `GroupTotal` / `Total` recompute live.
5. **Packing (paper)**: Farm prints **Group Totals** (`/farm/print/group-totals`, one page per pickup group for crates & delivery drivers) and **Meat Breakdown** (`/farm/print/meat-breakdown`, compact per-family `Nötkött` list).
6. **Pickup (phones)**: Members log in to see their family's page, including farm edits (base struck through + actual value) and farm notes.

## Users & Language

- **Users**: Devs (full access), Farm Admins (`/farm/`, server-side password via `CSA_FARM_PASSFILE` / `CSA_REFRESH_PASSFILE`), Members (server-side password via `CSA_MEMBER_PASSFILE`, dev default `tomat`).
- **Language**: User-facing category/week labels are Swedish (`Grönsaker`, `Mejeri`, `Kött`, `Små Plantor`, `Denna Vecka`); app chrome, `/farm/` dashboard, and printouts stay English for non-Swedish-speaking farm workers.

## Code Map

- `csa/read.py`, `csa/model.py`, `csa/bands.py` — Parse `.xlsx` exports and split the 4 signalling-header sections.
- `csa/store.py` — Two-layer `data/week.json` + `data/edits.json` store, archiving, `GroupTotal`/`Total`, and printout data.
- `csa/views.py` — Responsive HTML views (Member pages, `/farm/` dashboard & live editors, 3 `@media print` sheets).
- `serve.py` — Dynamic `ThreadingHTTPServer`, `HttpOnly` signed cookie auth, `/farm/api/edit`, `/farm/refresh`.
- `tools/` — `pull.py` (reads `CSA_SHEET_URL` / `CSA_SHEET_FILE` / `DEFAULT_SHEET`), `csa.service`, `check.py`, `refresh.py`.
- `generate.py`, `csa/html.py`, `csa/pages.py`, `csa/picking.py` — Legacy static PoC generator (kept for reference/tests).
- `tests/` — Unit tests (`test_store.py`, `test_serve.py`, `test_structure.py`, `test_refresh.py`).

## Open Questions

- **Pi mounting & cold room**: How should we physically mount the Pi, and can it reliably run if the room drops below 0 °C (condensation, SD card/power supply ratings)?
- **Throughput & capacity**: How many concurrent requests can the current `ThreadingHTTPServer` setup on a Pi handle comfortably?
- **In-memory caching**: Does the server currently cache `week.json` / `edits.json` in memory, or re-read from disk on every request?
- **Porting / efficiency**: If needed later, how cleanly can this setup be ported to a more efficient runtime/server (e.g., WSGI/ASGI, reverse proxy, or static/cached reads)?
- **Future polish**: Tightening member visibility (hiding group totals / other families if desired), HTTPS + `marcellosfarm.se` subdomain via Loopia DNS.
