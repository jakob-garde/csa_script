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

## Code Map

- `csa/read.py`, `csa/model.py`, `csa/bands.py` — Parse `.xlsx` exports and split the 4 signalling-header sections.
- `csa/store.py` — Three-layer `data/week.json` + `data/member_edits.json` + `data/edits.json` store, `data/state.json` lifecycle/messages, `data/events.jsonl` anonymized analytics, archiving, `GroupTotal`/`Total`, and printout data.
- `csa/views.py` — Responsive HTML views (unified `/` member page, `/farm/` dashboard & live editors, 3 `@media print` sheets).
- `serve.py` — Dynamic `ThreadingHTTPServer`, `HttpOnly` signed cookie auth, `csa_pref` / `csa_vid` cookies, `/api/order`, `/farm/api/edit`, `/farm/state`, `/farm/messages`, `/farm/refresh`.
- `tools/` — `pull.py` (reads `CSA_SHEET_URL` / `CSA_SHEET_FILE` / `DEFAULT_SHEET`), `csa.service`, `check.py`, `refresh.py`.
- `generate.py`, `csa/html.py`, `csa/pages.py`, `csa/picking.py` — Legacy static PoC generator (kept for reference/tests).
- `tests/` — Unit tests (`test_store.py`, `test_serve.py`, `test_structure.py`, `test_refresh.py`).

## Open Questions

- **Pi mounting & cold room**: How should we physically mount the Pi, and can it reliably run if the room drops below 0 °C (condensation, SD card/power supply ratings)?
- **Throughput & capacity**: How many concurrent requests can the current `ThreadingHTTPServer` setup on a Pi handle comfortably?
- **In-memory caching**: Does the server currently cache `week.json` / `edits.json` in memory, or re-read from disk on every request?
- **Porting / efficiency**: If needed later, how cleanly can this setup be ported to a more efficient runtime/server (e.g., WSGI/ASGI, reverse proxy, or static/cached reads)?
- **Future polish**: Tightening member visibility (hiding group totals / other families if desired), HTTPS + `marcellosfarm.se` subdomain via Loopia DNS.

## Deferred & Maintenance Watchlist

- **Deferred — Archive restore & delete**: Restoring a previous `data/archive/<timestamp>/` state (and deleting old archives from the dashboard).
- **Deferred — Meat Breakdown testing**: Validate the Meat Breakdown printout against a dev version of the source sheet with richer meat order data.
- **Pending feedback**: Additional minor UX tweaks to be collected after testing the new state machine and `/` member navigation on the Pi.
- **Complexity watch**:
  - `csa/views.py` (~1,550 lines): Split into `views_member.py`, `views_farm.py`, `views_print.py` + shared shell/CSS if more UI is added.
  - `csa/store.py` (~880 lines): Split `events.jsonl` analytics into its own module if filtering/charts grow.
  - Legacy static PoC (`generate.py`, `csa/html.py`, `csa/pages.py`, `csa/picking.py`): Remove once static generation is no longer needed.
