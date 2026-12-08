"""Shared HTML shells, CSS, navigation, and formatting helpers for CSA views."""

from __future__ import annotations

import html

from csa.bands import SECTION_HEADERS


def _e(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _short_item(name: str, limit: int = 72) -> str:
    first_line = name.splitlines()[0].strip() if name else ""
    if len(first_line) <= limit:
        return first_line
    cut = first_line[:limit].rsplit(" ", 1)[0]
    return (cut or first_line[:limit]) + "…"


_BASE_CSS = """
:root {
  --bg: #faf9f6;
  --card: #ffffff;
  --ink: #1f2421;
  --muted: #5c635e;
  --border: #d9dcd6;
  --accent: #2d5a3d;
  --accent-bg: #edf4ef;
  --edit-bg: #fff8e6;
  --edit-border: #d49b27;
  --danger: #a6342a;
}
* { box-sizing: border-box; }
body {
  font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
  background: var(--bg);
  color: var(--ink);
  margin: 0;
  padding: 0;
  line-height: 1.4;
}
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
.wrap { max-width: 980px; margin: 0 auto; padding: 0.9rem 1rem 2.5rem; }
.topbar {
  background: var(--card);
  border-bottom: 1px solid var(--border);
  padding: 0.55rem 1rem;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  font-size: 0.92rem;
}
.topbar-nav { display: flex; flex-wrap: wrap; gap: 0.8rem; align-items: center; }
.brand { font-weight: 700; color: var(--ink); }
.muted { color: var(--muted); font-size: 0.88rem; }
.card {
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 0.85rem 1rem;
  margin-bottom: 0.9rem;
}
h1 { font-size: 1.35rem; margin: 0.2rem 0 0.5rem; }
h2 { font-size: 1.05rem; margin: 0.9rem 0 0.4rem; }
.btn {
  display: inline-block;
  padding: 0.38rem 0.75rem;
  border-radius: 5px;
  border: 1px solid var(--border);
  background: var(--card);
  color: var(--ink);
  font: inherit;
  font-size: 0.9rem;
  cursor: pointer;
}
.btn-primary {
  background: var(--accent);
  border-color: var(--accent);
  color: #fff;
}
.btn-primary:hover { filter: brightness(1.06); text-decoration: none; }
.btn-small { padding: 0.2rem 0.5rem; font-size: 0.82rem; }
.pill {
  display: inline-block;
  padding: 0.15rem 0.5rem;
  border-radius: 999px;
  background: var(--accent-bg);
  color: var(--accent);
  font-size: 0.82rem;
  font-weight: 600;
}
.pill-edit {
  background: var(--edit-bg);
  color: #7c5300;
  border: 1px solid var(--edit-border);
}
.flash {
  background: var(--accent-bg);
  border: 1px solid var(--accent);
  border-radius: 5px;
  padding: 0.55rem 0.8rem;
  margin-bottom: 0.8rem;
  font-size: 0.92rem;
}
table.data {
  width: 100%;
  border-collapse: collapse;
  background: var(--card);
  margin-bottom: 1rem;
  font-size: 0.92rem;
}
table.data th, table.data td {
  border: 1px solid var(--border);
  padding: 0.35rem 0.55rem;
  vertical-align: top;
  text-align: left;
}
table.data th { background: #f2f4f0; font-weight: 600; }
table.data td.num, table.data th.num { text-align: center; white-space: nowrap; }
tr.edited-row { background: var(--edit-bg); }
.base-strike { text-decoration: line-through; color: var(--muted); margin-right: 0.25rem; font-size: 0.86em; }
.actual-val { font-weight: 700; color: #7c5300; }

/* Sticky editor bar */
.sticky-bar {
  position: sticky;
  top: 0;
  z-index: 10;
  background: var(--card);
  border-bottom: 1px solid var(--border);
  padding: 0.55rem 1rem;
  box-shadow: 0 1px 4px rgba(0,0,0,0.05);
}
.sticky-inner {
  max-width: 980px;
  margin: 0 auto;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
}
.totals-bar { display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center; }
.filter-pills { display: flex; flex-wrap: wrap; gap: 0.35rem; margin: 0.45rem 0; }
.filter-pills a {
  padding: 0.2rem 0.6rem;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: var(--card);
  color: var(--ink);
  font-size: 0.84rem;
}
.filter-pills a.active {
  background: var(--accent);
  border-color: var(--accent);
  color: #fff;
}

/* Compact editor groups & rows */
.subhead {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.4rem;
  background: #edf1eb;
  border: 1px solid var(--border);
  border-radius: 5px 5px 0 0;
  padding: 0.38rem 0.65rem;
  margin-top: 0.7rem;
  font-weight: 600;
  font-size: 0.92rem;
}
.subhead-title { min-width: 0; overflow-wrap: anywhere; }
.subhead-totals { display: flex; gap: 0.45rem; align-items: center; flex-shrink: 0; font-size: 0.85rem; }
.row-list {
  border: 1px solid var(--border);
  border-top: none;
  border-radius: 0 0 5px 5px;
  background: var(--card);
  overflow: hidden;
}
.edit-row {
  display: grid;
  grid-template-columns: minmax(9.5rem, 1.3fr) 4.4rem 5.4rem minmax(8rem, 1.4fr) 4.2rem;
  gap: 0.4rem;
  align-items: center;
  padding: 0.32rem 0.6rem;
  border-top: 1px solid #eceee9;
  font-size: 0.88rem;
}
.edit-row:first-child { border-top: none; }
.edit-row.is-edited { background: var(--edit-bg); }
.edit-row.is-empty { display: none; }
body.show-all .edit-row.is-empty { display: grid; opacity: 0.78; }
.fam-name { font-weight: 500; overflow-wrap: anywhere; }
.base-col { color: var(--muted); font-size: 0.82rem; white-space: nowrap; }
.edit-row input[type="text"] {
  width: 100%;
  padding: 0.25rem 0.4rem;
  border: 1px solid var(--border);
  border-radius: 4px;
  font: inherit;
  font-size: 0.88rem;
  background: #fff;
}
.edit-row input.amt-input { text-align: center; font-weight: 600; }
.edit-row input:focus { outline: 2px solid var(--accent); border-color: var(--accent); }
.row-actions { display: flex; align-items: center; justify-content: flex-end; gap: 0.25rem; }
.save-dot { font-size: 0.75rem; color: var(--accent); }
.reset-btn {
  border: 1px solid var(--edit-border);
  background: #fff;
  color: #7c5300;
  border-radius: 4px;
  padding: 0.12rem 0.38rem;
  font-size: 0.8rem;
  cursor: pointer;
}
.reset-btn[hidden] { display: none; }
.empty-hint { padding: 0.4rem 0.65rem; color: var(--muted); font-size: 0.85rem; }
body.show-all .empty-hint { display: none; }

.grid-cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: 0.55rem;
}
.link-card {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.4rem;
  padding: 0.5rem 0.7rem;
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 5px;
  color: var(--ink);
  font-size: 0.9rem;
}
.link-card:hover { border-color: var(--accent); text-decoration: none; background: var(--accent-bg); }
.item-list { display: flex; flex-direction: column; gap: 0.3rem; }
.item-row-link {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.6rem;
  padding: 0.38rem 0.65rem;
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 5px;
  color: var(--ink);
  font-size: 0.9rem;
}
.item-row-link:hover { border-color: var(--accent); background: var(--accent-bg); text-decoration: none; }

.login-box { max-width: 340px; margin: 4rem auto; }
.login-box input[type="password"] {
  width: 100%;
  padding: 0.45rem 0.55rem;
  border: 1px solid var(--border);
  border-radius: 5px;
  font: inherit;
  margin: 0.35rem 0 0.75rem;
}
.err-msg { color: var(--danger); font-size: 0.9rem; margin-bottom: 0.5rem; }

/* App state segmented menu & dialog */
.state-menu {
  display: inline-flex;
  border: 1px solid var(--border);
  border-radius: 6px;
  overflow: hidden;
  background: var(--bg);
}
.state-btn {
  border: none;
  border-right: 1px solid var(--border);
  background: transparent;
  color: var(--ink);
  padding: 0.4rem 0.85rem;
  font: inherit;
  font-size: 0.9rem;
  font-weight: 500;
  cursor: pointer;
}
.state-btn:last-child { border-right: none; }
.state-btn:hover:not(.active) { background: var(--accent-bg); }
.state-btn.active {
  background: var(--accent);
  color: #fff;
  font-weight: 700;
  cursor: default;
}
.state-btn.active[data-state="waiting"] { background: #6b7280; }
.state-btn.active[data-state="open"] { background: #2d5a3d; }
.state-btn.active[data-state="locked"] { background: #9a5b13; }
dialog.modal {
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 1.1rem 1.25rem;
  max-width: 440px;
  width: calc(100% - 2rem);
  box-shadow: 0 10px 30px rgba(0,0,0,0.18);
}
dialog.modal::backdrop { background: rgba(0,0,0,0.35); }
.modal-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  justify-content: flex-end;
  margin-top: 1rem;
}
.msg-field { margin-bottom: 0.65rem; }
.msg-field label { display: block; font-weight: 600; font-size: 0.88rem; margin-bottom: 0.2rem; }
.msg-field textarea {
  width: 100%;
  padding: 0.45rem 0.55rem;
  border: 1px solid var(--border);
  border-radius: 5px;
  font: inherit;
  font-size: 0.9rem;
  min-height: 3.4rem;
  resize: vertical;
}
.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 0.55rem;
  margin-top: 0.65rem;
}
.stat-box {
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 5px;
  padding: 0.45rem 0.65rem;
  font-size: 0.86rem;
}
.stat-box strong { display: block; margin-bottom: 0.15rem; font-size: 0.82rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.02em; }

/* Member picker & open/locked views */
.picker-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
}
.picker-bar select {
  padding: 0.38rem 0.55rem;
  border: 1px solid var(--border);
  border-radius: 5px;
  background: var(--card);
  font: inherit;
  font-size: 0.95rem;
  min-width: 11rem;
}
.notice-banner {
  background: var(--accent-bg);
  border: 1px solid var(--accent);
  border-radius: 6px;
  padding: 0.7rem 0.9rem;
  margin-bottom: 0.9rem;
  white-space: pre-wrap;
}
.preview-divider {
  background: var(--edit-bg);
  border: 1px solid var(--edit-border);
  color: #7c5300;
  border-radius: 6px;
  padding: 0.55rem 0.85rem;
  margin: 0.9rem 0;
  font-weight: 600;
  font-size: 0.9rem;
}
tr.member-empty { display: none; }
body.show-all tr.member-empty { display: table-row; opacity: 0.75; }
.member-sec-empty { display: none; }
body.show-all .member-sec-empty { display: block; }
.member-order-input {
  width: 4.5rem;
  padding: 0.25rem 0.35rem;
  border: 1px solid var(--border);
  border-radius: 4px;
  font: inherit;
  text-align: center;
  font-weight: 600;
}
.member-note-input {
  width: 100%;
  min-width: 6.5rem;
  padding: 0.25rem 0.4rem;
  border: 1px solid var(--border);
  border-radius: 4px;
  font: inherit;
}
.member-order-input:focus, .member-note-input:focus {
  outline: 2px solid var(--accent);
  border-color: var(--accent);
}

/* Mobile compact layout */
@media (max-width: 640px) {
  .wrap { padding: 0.65rem 0.65rem 2rem; }
  .edit-row {
    grid-template-columns: 1fr auto 4.8rem;
    grid-template-rows: auto auto;
    gap: 0.3rem 0.45rem;
    padding: 0.45rem 0.55rem;
  }
  .fam-name { grid-column: 1 / 2; }
  .base-col { grid-column: 2 / 3; }
  .amt-input { grid-column: 3 / 4; }
  .note-input { grid-column: 1 / 3; }
  .row-actions { grid-column: 3 / 4; }
}
"""

_PRINT_CSS = """
body {
  font-family: Georgia, "Times New Roman", serif;
  color: #000;
  background: #fff;
  margin: 0;
  padding: 0;
  font-size: 10.5pt;
  line-height: 1.3;
}
.no-print {
  font-family: system-ui, -apple-system, sans-serif;
  background: #f2f4f0;
  border-bottom: 1px solid #ccc;
  padding: 0.55rem 1rem;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  font-size: 0.92rem;
}
.no-print a { color: #2d5a3d; text-decoration: none; font-weight: 600; }
.no-print button {
  padding: 0.35rem 0.85rem;
  background: #2d5a3d;
  color: #fff;
  border: none;
  border-radius: 4px;
  font: inherit;
  cursor: pointer;
}
.sheet { padding: 0.8rem 1rem; }
.print-page {
  padding: 0.8rem 1rem;
  border-bottom: 2px dashed #bbb;
}
.print-page:last-child { border-bottom: none; }
h1 { font-size: 14pt; margin: 0 0 0.25rem; }
h2 { font-size: 11.5pt; margin: 0.7rem 0 0.25rem; }
.meta { font-size: 9pt; color: #444; margin: 0 0 0.5rem; }
.note { white-space: pre-wrap; margin: 0.25rem 0 0.5rem; font-size: 9.5pt; }
table { width: 100%; border-collapse: collapse; margin-bottom: 0.7rem; }
th, td { border: 1px solid #333; padding: 0.2rem 0.38rem; vertical-align: top; text-align: left; }
th { background: #eee; font-weight: 700; }
td.num, th.num { text-align: center; white-space: nowrap; }
td.item-col { white-space: pre-wrap; }
.base-note { font-size: 8.5pt; color: #555; }

@media print {
  .no-print { display: none !important; }
  .sheet { padding: 0; }
  .print-page {
    padding: 0;
    border-bottom: none;
    page-break-after: always;
    break-after: page;
  }
  .print-page:last-child {
    page-break-after: auto;
    break-after: auto;
  }
  th { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
}
"""


def _shell(title: str, body: str, nav_html: str = "", extra_head: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="sv">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_e(title)}</title>
<style>{_BASE_CSS}</style>
{extra_head}
</head>
<body>
{nav_html}
{body}
</body>
</html>
"""


def _print_shell(title: str, body: str, extra_css: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="sv">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_e(title)}</title>
<style>{_PRINT_CSS}{extra_css}</style>
</head>
<body>
<div class="no-print">
  <a href="/farm/">← Back to Farm Dashboard</a>
  <span><strong>{_e(title)}</strong></span>
  <button type="button" onclick="window.print()">Print</button>
</div>
{body}
</body>
</html>
"""


def _member_nav(is_farm: bool = False) -> str:
    farm_link = '<a href="/farm/">Farm Dashboard</a>' if is_farm else '<a href="/farm/" class="muted">Farm</a>'
    return f"""<div class="topbar">
  <div class="topbar-nav">
    <a class="brand" href="/">Marcello's Farm CSA</a>
  </div>
  <div class="topbar-nav">
    {farm_link}
    <form method="post" action="/logout" style="margin:0"><button class="btn btn-small" type="submit">Log out</button></form>
  </div>
</div>"""


def _farm_nav(active: str = "") -> str:
    def _cls(key: str) -> str:
        return ' style="font-weight:700"' if active == key else ""

    return f"""<div class="topbar">
  <div class="topbar-nav">
    <a class="brand" href="/farm/">Farm Dashboard</a>
    <a href="/farm/items"{_cls("items")}>By Item</a>
    <a href="/farm/groups"{_cls("groups")}>By Group</a>
    <a href="/farm/all-items"{_cls("all-items")}>All Items</a>
  </div>
  <div class="topbar-nav">
    <a href="/">Member View</a>
    <form method="post" action="/farm/logout" style="margin:0"><button class="btn btn-small" type="submit">Log out</button></form>
  </div>
</div>"""


def _total_pill(label: str, total: str, base: str, changed: bool, data_attrs: str = "") -> str:
    cls = "pill pill-edit" if changed else "pill"
    text = f"{label}: {total} (base {base})" if changed else f"{label}: {total}"
    attrs = f" {data_attrs}" if data_attrs else ""
    return f'<span class="{cls}"{attrs}>{_e(text)}</span>'


def _band_filter_pills(base_href: str, band_filter: str) -> str:
    pills = [f'<a href="{base_href}?band=all" class="{"active" if band_filter == "all" else ""}">All</a>']
    for bkey, blabel, _hdr in SECTION_HEADERS:
        act = "active" if band_filter == bkey else ""
        pills.append(f'<a href="{base_href}?band={_e(bkey)}" class="{act}">{_e(blabel)}</a>')
    return "".join(pills)


def _format_amount_cell(cell: dict) -> str:
    if not cell["edited"] or cell["amount"] == cell["base_amount"]:
        return _e(cell["amount"])
    base_part = f'<span class="base-strike">{_e(cell["base_amount"])}</span>' if cell["base_amount"] else ""
    actual = cell["amount"] if cell["amount"] != "" else "0"
    return f'{base_part}<span class="actual-val">{_e(actual)}</span>'


def _format_note_cell(cell: dict) -> str:
    if not cell["edited"] or cell["note"] == cell["base_note"]:
        return _e(cell["note"])
    if cell["base_note"] and cell["note"]:
        return f'<span class="base-strike">{_e(cell["base_note"])}</span> <span class="actual-val">{_e(cell["note"])}</span>'
    if cell["note"]:
        return f'<span class="actual-val">{_e(cell["note"])}</span>'
    return f'<span class="base-strike">{_e(cell["base_note"])}</span>'


def render_login(action: str, title: str, subtitle: str = "", error: str = "", next_path: str = "/") -> str:
    err_html = f'<p class="err-msg">{_e(error)}</p>' if error else ""
    sub_html = f'<p class="muted">{_e(subtitle)}</p>' if subtitle else ""
    body = f"""<div class="wrap">
  <div class="card login-box">
    <h1>{_e(title)}</h1>
    {sub_html}
    {err_html}
    <form method="post" action="{_e(action)}">
      <input type="hidden" name="next" value="{_e(next_path)}">
      <label for="pw">Lösenord</label>
      <input id="pw" type="password" name="password" autofocus required>
      <button class="btn btn-primary" type="submit">Öppna</button>
    </form>
  </div>
</div>"""
    return _shell(title, body)


def render_no_week(is_farm: bool = False) -> str:
    nav = _farm_nav() if is_farm else _member_nav(is_farm)
    action = (
        '<p><a class="btn btn-primary" href="/farm/">Go to Farm Dashboard to pull a week</a></p>'
        if is_farm
        else '<p class="muted">No week has been loaded yet. Ask the farm to pull the order list.</p>'
    )
    return _shell("No week loaded", f'<div class="wrap"><div class="card"><h1>No week loaded</h1>{action}</div></div>', nav)
