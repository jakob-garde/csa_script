# Marcello's Farm CSA

Context for work in this repo. Marcello's Farm ([marcellosfarm.se](https://marcellosfarm.se/)) is a biodynamic, KRAV-certified farm at Ugerupsdal, outside Kristianstad, started by Marcel van Sitteren and Inge Schwagermann. Members share the harvest through a weekly (sometimes bi-weekly) order list, picked up at drop-off points around Skåne.

Volunteers maintain this system; agents are treated as community collaborators for coding and systems design. Maintenance time is scarce, so keep the codebase small, inspectable, and dependency-light (Python stdlib + `openpyxl`, plain HTML/CSS/minimal JS, no build step).

## Weekly Flow

1. **Order list (Google Sheet & App)**: Each pickup point is a tab; each family has an amount + note column pair. Column A holds items, split by literal empty-data signalling header rows agreed with Inge: `Grönsaker`, `Mejeri`, `Nötkött`, `Små Plantor`. Copying items across tabs and formatting stay in Apps Script (`current_gscode/`).
2. **App Lifecycle (`waiting | open | locked`)**: Controlled from `/farm/` (stored in `data/state.json` alongside editable Waiting and Open messages):
   - **`waiting`**: Members see the waiting message and cannot browse (farm users preview the waiting message plus the member picker below it).
   - **`open`**: Transitioning `waiting → open` offers a 3-button popup to sync a fresh Google Sheet (archiving previous `week.json`, `member_edits.json`, `edits.json` to `data/archive/`) or open without syncing. While `open`, members edit quantities and notes on `/` (saved to `data/member_edits.json`, keeping `week.json` constant).
   - **`locked`**: Transitioning `open → locked` offers a 3-button popup to merge-sync the latest Google Sheet (updating `week.json` while preserving `member_edits.json`) or lock without syncing. Members see read-only ordered + edited items with a `"Visa alla"` toggle.
3. **Picking (paper)**: Farm prints the **Picking List** (`/farm/print/all-totals`) to take into the fields.
4. **Post-lock adjustments (screen)**: Back from the field, Farm edits individual family amounts and notes in `/farm/` (By Item, By Group, or All Items). Edits live separately in `data/edits.json`; locked member/sheet values are never overwritten, and `GroupTotal` / `Total` recompute live.
5. **Packing (paper)**: Farm prints **Group Totals** (`/farm/print/group-totals`, one page per pickup group) and **Meat Breakdown** (`/farm/print/meat-breakdown`, per-group `Nötkött` list). All three printouts display all items always.
6. **Pickup (phones)**: Members log in to `/` (`Group → Family` dropdowns cached in `csa_pref` cookie, plus a `Grupptotaler` link) to see their family's page, including farm edits (base struck through + actual value) and farm notes.

## Users & Language

- **Users**: Devs (full access), Farm Admins (`/farm/`, server-side password via `CSA_FARM_PASSFILE` / `CSA_REFRESH_PASSFILE`), Members (server-side password via `CSA_MEMBER_PASSFILE`, dev default `tomat`).
- **Language**: User-facing category/week labels are Swedish (`Grönsaker`, `Mejeri`, `Kött`, `Små Plantor`, `Denna Vecka`); app chrome, `/farm/` dashboard, and printouts stay English for non-Swedish-speaking farm workers.

## Working Rules for Agents

Treat changes as either **atomic** or **architectural**:

- **Atomic changes (default)**: Scoped fixes, UI/copy tweaks, or localized features (can bundle a few small related edits in one go, as long as they stay within the existing architecture). Proceed directly through the loop:
  1. Make the atomic change.
  2. Run automated tests: `venv/bin/python3 -m unittest discover -s tests -t . -v`
  3. Help the human verify in a local browser (`venv/bin/python3 serve.py`) by listing the 2–4 concrete things to click and check.
- **Architectural changes**: Changes to app structure, routes, data files/formats, auth, or dependencies. Welcome when the situation calls for it — just call it out explicitly and align with the human before making the change. If an architectural idea or surprising issue comes up incidentally during an atomic task, log it in `AGENT_NOTES.md` for later review instead of folding it in on the fly.

## Commands

- **Run tests**: `venv/bin/python3 -m unittest discover -s tests -t . -v`
- **Run locally**: `venv/bin/python3 serve.py` (member pw: `tomat`, farm pw: `farm`, port `8080`)
- **Pull Google Sheet**: `venv/bin/python3 tools/pull.py` (reads `CSA_SHEET_URL` / `CSA_SHEET_FILE`)

## Quick Human Browser Checklist

Useful flows to test locally at `http://127.0.0.1:8080` after a change (pick the ones relevant to your edit):

1. **Member login & picker (`/`)**: Log in (`tomat`), pick a Group → Family, reload `/` to confirm the selection is remembered, and check **Grupptotaler**.
2. **Lifecycle states (`/farm/`)**: Log in (`farm`), switch **Waiting → Open → Locked** (choose "without syncing" locally if no sheet URL is configured) and verify `/` shows the waiting message, editable inputs when Open, and read-only + `"Visa alla"` toggle when Locked.
3. **Member ordering (while Open)**: Edit a quantity and note on `/`, reload the page, and confirm the values persisted.
4. **Farm post-lock edits (`/farm/`)**: Open an item via **By Item**, **By Group**, or **All Items**, change a family's amount/note, confirm `GroupTotal` and `Total` update live, then check `/` to see the struck-through base value + new value.
5. **Printouts (`/farm/`)**: Open **Picking List**, **Group Totals**, and **Meat Breakdown** and check print preview.

## Code Map

- `csa/read.py`, `csa/model.py`, `csa/bands.py` — Parse `.xlsx` exports and split the 4 signalling-header sections.
- `csa/store.py` — Three-layer `data/week.json` + `data/member_edits.json` + `data/edits.json` store (with mtime-checked in-memory caching and O(1) item lookup), `data/state.json` lifecycle/messages, `data/events.jsonl` anonymized analytics, archiving, `GroupTotal`/`Total`, and printout data.
- `csa/views/` — Responsive HTML views split into `common.py` (CSS/shells/nav/helpers), `member.py` (unified `/` member page), `farm.py` (`/farm/` dashboard & live editors), and `printouts.py` (3 `@media print` sheets).
- `serve.py` — Dynamic `ThreadingHTTPServer`, `HttpOnly` signed cookie auth, `csa_pref` / `csa_vid` cookies, `/api/order`, `/farm/api/edit`, `/farm/state`, `/farm/messages`, `/farm/refresh`.
- `tools/` — `pull.py` (reads `CSA_SHEET_URL` / `CSA_SHEET_FILE` / `DEFAULT_SHEET`), `csa.service`, `check.py`.
- `tests/` — Unit tests (`test_store.py`, `test_serve.py`, `test_structure.py`).

## Open Questions

- **Pi mounting & cold room**: How should we physically mount the Pi, and can it reliably run if the room drops below 0 °C (condensation, SD card/power supply ratings)?
- **Throughput & capacity**: How many concurrent requests can the current `ThreadingHTTPServer` setup on a Pi handle comfortably?
- **Porting / efficiency**: If needed later, how cleanly can this setup be ported to a more efficient runtime/server (e.g., WSGI/ASGI, reverse proxy, or static/cached reads)?
- **Future polish**: Tightening member visibility (hiding group totals / other families if desired), HTTPS + `marcellosfarm.se` subdomain via Loopia DNS.

## Deferred & Maintenance Watchlist

- **Deferred — Archive restore & delete**: Restoring a previous `data/archive/<timestamp>/` state (and deleting old archives from the dashboard).
- **Deferred — Meat Breakdown testing**: Validate the Meat Breakdown printout against a dev version of the source sheet with richer meat order data.
- **Pending feedback**: Additional minor UX tweaks to be collected after testing the new state machine and `/` member navigation on the Pi.
- **Complexity watch**:
  - `csa/store.py` (~900 lines): Split `events.jsonl` analytics into its own module if filtering/charts grow.
