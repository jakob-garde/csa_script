"""HTML views for Member pages, Farm dashboard/editor, and printable sheets."""

from __future__ import annotations

import html
import json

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
.meat-fam {
  margin-bottom: 0.45rem;
  padding-bottom: 0.35rem;
  border-bottom: 1px solid #ccc;
  break-inside: avoid;
}
.meat-fam-name { font-weight: 700; }
.meat-lines { margin: 0.15rem 0 0 1.1rem; padding: 0; }
.meat-lines li { margin: 0.08rem 0; }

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
    def _cls(key):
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


# ---------------- Member Views ----------------

_MEMBER_ORDER_JS = """<script>
(function () {
  var showAllBox = document.getElementById('member-show-all');
  if (showAllBox) {
    showAllBox.addEventListener('change', function () {
      document.body.classList.toggle('show-all', showAllBox.checked);
    });
  }

  document.querySelectorAll('tr.member-edit-row').forEach(function (row) {
    var amt = row.querySelector('.member-order-input');
    var note = row.querySelector('.member-note-input');
    var dot = row.querySelector('.save-dot');
    if (!amt || !note) return;
    var timer = null;

    function commit() {
      if (timer) { clearTimeout(timer); timer = null; }
      if (dot) dot.textContent = '…';
      fetch('/api/order', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          group: row.dataset.group,
          family: row.dataset.family,
          item: row.dataset.item,
          amount: amt.value,
          note: note.value
        })
      })
      .then(function (r) {
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.json();
      })
      .then(function () {
        if (dot) {
          dot.textContent = '✓';
          setTimeout(function () { if (dot.textContent === '✓') dot.textContent = ''; }, 1400);
        }
      })
      .catch(function () {
        if (dot) dot.textContent = '!';
      });
    }

    function scheduleCommit() {
      if (timer) clearTimeout(timer);
      timer = setTimeout(commit, 450);
    }

    amt.addEventListener('input', scheduleCommit);
    note.addEventListener('input', scheduleCommit);
    amt.addEventListener('change', commit);
    note.addEventListener('change', commit);
    amt.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); commit(); amt.blur(); } });
    note.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); commit(); note.blur(); } });
  });
})();
</script>"""


def render_member_waiting(waiting_message: str, is_farm: bool = False) -> str:
    msg = waiting_message.strip() or "Veckans beställningslista förbereds. Kom tillbaka snart!"
    body = f"""<div class="wrap">
  <div class="card">
    <h1>Denna Vecka</h1>
    <div class="notice-banner" style="margin-bottom:0">{_e(msg)}</div>
  </div>
</div>"""
    return _shell("Denna Vecka", body, _member_nav(is_farm))


def _render_member_totals_section(eff, group_slug: str) -> str:
    pages = eff.group_totals_print()
    page = next((p for p in pages if p["group_slug"] == group_slug), None)
    if not page:
        return ""
    parts = [f'<h2>{_e(page["group_heading"])} — Grupptotaler</h2>']
    if page["note"]:
        parts.append(f'<p style="white-space:pre-wrap">{_e(page["note"])}</p>')
    for sec in page["sections"]:
        parts.append(f'<h3>{_e(sec["label"])}</h3>')
        parts.append('<table class="data"><thead><tr><th>Vara</th><th class="num">Totalt</th></tr></thead><tbody>')
        for row in sec["rows"]:
            cls = ' class="edited-row"' if row["changed"] else ""
            if row["changed"]:
                base_s = f'<span class="base-strike">{_e(row["base_total"] or "0")}</span>'
                val_s = f'{base_s}<span class="actual-val">{_e(row["total"] or "0")}</span>'
            else:
                val_s = _e(row["total"])
            parts.append(f'<tr{cls}><td style="white-space:pre-wrap">{_e(row["name"])}</td><td class="num">{val_s}</td></tr>')
        parts.append("</tbody></table>")
    return "\n".join(parts)


def render_member_page(
    eff,
    state_doc: dict,
    selected_group: str = "",
    selected_family: str = "",
    view_mode: str = "family",
    is_farm: bool = False,
) -> str:
    app_state = state_doc["state"]
    parts = ['<div class="wrap">']

    if is_farm and app_state == "waiting":
        w_msg = state_doc.get("waiting_message", "").strip() or "Veckans beställningslista förbereds. Kom tillbaka snart!"
        parts.append(
            f'<div class="card">'
            f'<h2 style="margin-top:0">Waiting message (what members see now)</h2>'
            f'<div class="notice-banner" style="margin-bottom:0">{_e(w_msg)}</div>'
            f'</div>'
            f'<div class="preview-divider">Farm preview — here\'s what members will see once the page is [open]:</div>'
        )

    parts.append('<h1>Denna Vecka</h1>')
    parts.append(f'<p class="muted">Uppdaterad: {_e(eff.pulled_at)}</p>')

    if app_state == "open":
        open_msg = state_doc.get("open_message", "").strip()
        if open_msg:
            parts.append(f'<div class="notice-banner">{_e(open_msg)}</div>')

    # Group -> Family picker bar
    group_opts = [f'<option value=""{" selected" if not selected_group else ""}>Välj grupp</option>']
    current_group = None
    for g in eff.groups:
        sel = " selected" if g["slug"] == selected_group else ""
        if sel:
            current_group = g
        group_opts.append(f'<option value="{_e(g["slug"])}"{sel}>{_e(g["heading"])}</option>')

    fam_select_html = ""
    totals_link_html = ""
    if current_group is not None:
        fam_opts = [f'<option value=""{" selected" if not selected_family else ""}>Välj familj</option>']
        for f in current_group["families"]:
            sel = " selected" if f["slug"] == selected_family else ""
            fam_opts.append(f'<option value="{_e(f["slug"])}"{sel}>{_e(f["name"])}</option>')
        fam_select_html = (
            f'<select id="family-select" aria-label="Välj familj" '
            f'onchange="location.href=\'/?group=\'+encodeURIComponent(document.getElementById(\'group-select\').value)+\'&family=\'+encodeURIComponent(this.value)">'
            f'{"".join(fam_opts)}</select>'
        )
        if view_mode == "totals":
            back_href = f'/?group={_e(selected_group)}' + (f'&family={_e(selected_family)}' if selected_family else "")
            totals_link_html = f'<a class="btn btn-small" href="{back_href}">← Tillbaka</a>'
        else:
            totals_link_html = f'<a class="btn btn-small" href="/?group={_e(selected_group)}&view=totals">Grupptotaler</a>'

    show_all_html = ""
    if app_state == "locked" and view_mode == "family" and selected_group and selected_family:
        show_all_html = (
            '<label class="muted" style="white-space:nowrap;cursor:pointer;margin-left:auto">'
            '<input id="member-show-all" type="checkbox"> Visa alla'
            '</label>'
        )

    parts.append(
        f'<div class="card"><div class="picker-bar">'
        f'<select id="group-select" aria-label="Välj grupp" '
        f'onchange="location.href=this.value?\'/?group=\'+encodeURIComponent(this.value):\'/?group=\'">'
        f'{"".join(group_opts)}</select>'
        f'{fam_select_html}'
        f'{totals_link_html}'
        f'{show_all_html}'
        f'</div></div>'
    )

    if view_mode == "totals" and selected_group:
        parts.append(_render_member_totals_section(eff, selected_group))
    elif selected_group and selected_family:
        fam = eff.family_view(selected_group, selected_family)
        if fam is not None:
            parts.append(f'<h2>{_e(fam["group_heading"])} — {_e(fam["family_name"])}</h2>')
            if fam["note"]:
                parts.append(f'<p style="white-space:pre-wrap">{_e(fam["note"])}</p>')

            if app_state == "open":
                for sec in fam["sections"]:
                    parts.append(f'<h3>{_e(sec["label"])}</h3>')
                    parts.append('<table class="data"><thead><tr><th>Vara</th><th class="num">Antal</th><th>Kommentar</th><th style="width:1.8rem"></th></tr></thead><tbody>')
                    for row in sec["rows"]:
                        parts.append(
                            f'<tr class="member-edit-row" '
                            f'data-group="{_e(fam["group_slug"])}" '
                            f'data-family="{_e(fam["family_slug"])}" '
                            f'data-item="{_e(row["name"])}">'
                            f'<td style="white-space:pre-wrap">{_e(row["name"])}</td>'
                            f'<td class="num"><input class="member-order-input" type="text" inputmode="decimal" value="{_e(row["amount"])}" aria-label="Antal"></td>'
                            f'<td><input class="member-note-input" type="text" value="{_e(row["note"])}" placeholder="kommentar…" aria-label="Kommentar"></td>'
                            f'<td class="num"><span class="save-dot"></span></td>'
                            f'</tr>'
                        )
                    parts.append("</tbody></table>")
            else:
                # Locked (or farm previewing while waiting)
                is_locked = app_state == "locked"
                if is_locked and not fam["has_orders"]:
                    parts.append('<p class="muted empty-hint">Inga beställningar registrerade denna vecka. Kryssa i "Visa alla" för att se hela listan.</p>')
                for sec in fam["sections"]:
                    sec_cls = ' class="member-sec-empty"' if (is_locked and not sec["has_activity"]) else ""
                    parts.append(f'<div{sec_cls}><h3>{_e(sec["label"])}</h3>')
                    parts.append('<table class="data"><tbody>')
                    for row in sec["rows"]:
                        row_classes = []
                        if row["edited"]:
                            row_classes.append("edited-row")
                        if is_locked and not row["has_activity"]:
                            row_classes.append("member-empty")
                        cls = f' class="{" ".join(row_classes)}"' if row_classes else ""
                        parts.append(
                            f'<tr{cls}>'
                            f'<td style="white-space:pre-wrap">{_e(row["name"])}</td>'
                            f'<td class="num">{_format_amount_cell(row)}</td>'
                            f'<td style="min-width:7rem">{_format_note_cell(row)}</td>'
                            f'</tr>'
                        )
                    parts.append("</tbody></table></div>")
    elif selected_group:
        parts.append('<p class="muted">Välj en familj i menyn ovan.</p>')
    else:
        parts.append('<p class="muted">Välj din grupp och familj i menyn ovan.</p>')

    parts.append("</div>")
    parts.append(_MEMBER_ORDER_JS)
    return _shell("Denna Vecka", "\n".join(parts), _member_nav(is_farm))


# ---------------- Farm Dashboard & Editors ----------------

_STATE_JS = """<script>
(function () {
  var form = document.getElementById('state-form');
  var stateInput = document.getElementById('state-input');
  var syncInput = document.getElementById('sync-input');
  var dialog = document.getElementById('sync-dialog');
  var dialogTitle = document.getElementById('sync-dialog-title');
  var dialogText = document.getElementById('sync-dialog-text');
  var btnSync = document.getElementById('sync-btn-yes');
  var btnNoSync = document.getElementById('sync-btn-no');
  var btnCancel = document.getElementById('sync-btn-cancel');
  if (!form) return;

  var currentState = form.dataset.currentState;
  var canPull = form.dataset.canPull === '1';
  var pendingTarget = null;
  var pendingSyncMode = 'no';

  function submitState(target, syncMode) {
    stateInput.value = target;
    syncInput.value = syncMode;
    form.submit();
  }

  document.querySelectorAll('.state-btn').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var target = btn.dataset.state;
      if (target === currentState) return;

      if (canPull && dialog && currentState === 'waiting' && target === 'open') {
        pendingTarget = target;
        pendingSyncMode = 'new_week';
        dialogTitle.textContent = 'Open for ordering';
        dialogText.textContent = 'Sync fresh data from Google Sheets before opening? (Previous week and edits will be archived.)';
        btnSync.textContent = 'Sync Google Sheet & Open';
        btnNoSync.textContent = 'Open without syncing';
        dialog.showModal();
        return;
      }

      if (canPull && dialog && currentState === 'open' && target === 'locked') {
        pendingTarget = target;
        pendingSyncMode = 'merge';
        dialogTitle.textContent = 'Lock ordering';
        dialogText.textContent = 'Sync latest Google Sheet orders before locking? (Orders entered in this web app will be kept.)';
        btnSync.textContent = 'Sync Google Sheet & Lock';
        btnNoSync.textContent = 'Lock without syncing';
        dialog.showModal();
        return;
      }

      if (confirm('Change app state from [' + currentState + '] to [' + target + ']?')) {
        submitState(target, 'no');
      }
    });
  });

  if (btnSync) {
    btnSync.addEventListener('click', function () {
      dialog.close();
      if (pendingTarget) submitState(pendingTarget, pendingSyncMode);
    });
  }
  if (btnNoSync) {
    btnNoSync.addEventListener('click', function () {
      dialog.close();
      if (pendingTarget) submitState(pendingTarget, 'no');
    });
  }
  if (btnCancel) {
    btnCancel.addEventListener('click', function () {
      pendingTarget = null;
      dialog.close();
    });
  }
})();
</script>"""


def render_farm_dashboard(
    eff,
    state_doc: dict | None = None,
    analytics: dict | None = None,
    flash: str = "",
    can_pull: bool = True,
) -> str:
    flash_html = f'<div class="flash">{_e(flash)}</div>' if flash else ""
    state_doc = state_doc or {
        "state": "locked",
        "state_changed_at": "",
        "waiting_message": "",
        "open_message": "",
    }
    current_state = state_doc["state"]
    state_changed_at = state_doc.get("state_changed_at", "")
    analytics = analytics or {
        "total": {"member_views": 0, "member_visitors": 0, "farm_views": 0, "farm_visitors": 0},
        "since_state_change": {"member_views": 0, "member_visitors": 0, "farm_views": 0, "farm_visitors": 0},
    }

    state_buttons = "".join(
        f'<button type="button" class="state-btn{" active" if s == current_state else ""}" '
        f'data-state="{s}" aria-pressed="{"true" if s == current_state else "false"}">{s.capitalize()}</button>'
        for s in ("waiting", "open", "locked")
    )
    sc = analytics["since_state_change"]
    tot = analytics["total"]
    since_label = f'Since [{current_state}]' + (f' ({state_changed_at[:16].replace("T", " ")} UTC)' if state_changed_at else "")

    state_card = f"""<div class="card">
  <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:0.6rem">
    <div>
      <h2 style="margin:0 0 0.15rem">App State</h2>
      <div class="muted">Waiting: blocked · Open: members edit · Locked: read-only + farm edits</div>
    </div>
    <div class="state-menu" role="group" aria-label="App state">{state_buttons}</div>
  </div>
  <form id="state-form" method="post" action="/farm/state" data-current-state="{_e(current_state)}" data-can-pull="{"1" if can_pull else "0"}" style="display:none">
    <input id="state-input" type="hidden" name="state" value="{_e(current_state)}">
    <input id="sync-input" type="hidden" name="sync" value="no">
  </form>
  <dialog id="sync-dialog" class="modal">
    <h2 id="sync-dialog-title" style="margin-top:0">Change state</h2>
    <p id="sync-dialog-text" class="muted" style="margin:0.35rem 0 0"></p>
    <div class="modal-actions">
      <button id="sync-btn-cancel" type="button" class="btn">Cancel</button>
      <button id="sync-btn-no" type="button" class="btn">Continue without syncing</button>
      <button id="sync-btn-yes" type="button" class="btn btn-primary">Sync &amp; Continue</button>
    </div>
  </dialog>
  <div class="stats-grid">
    <div class="stat-box">
      <strong>{_e(since_label)}</strong>
      Members: {sc["member_visitors"]} visitors ({sc["member_views"]} views)<br>
      Farm: {sc["farm_visitors"]} visitors ({sc["farm_views"]} views)
    </div>
    <div class="stat-box">
      <strong>All-time views</strong>
      Members: {tot["member_visitors"]} visitors ({tot["member_views"]} views)<br>
      Farm: {tot["farm_visitors"]} visitors ({tot["farm_views"]} views)
    </div>
  </div>
</div>"""

    messages_card = f"""<div class="card">
  <h2 style="margin-top:0">Member Messages</h2>
  <form method="post" action="/farm/messages">
    <div class="msg-field">
      <label for="waiting-msg">Waiting message (shown when state is Waiting)</label>
      <textarea id="waiting-msg" name="waiting_message">{_e(state_doc.get("waiting_message", ""))}</textarea>
    </div>
    <div class="msg-field">
      <label for="open-msg">Open message (shown when state is Open)</label>
      <textarea id="open-msg" name="open_message">{_e(state_doc.get("open_message", ""))}</textarea>
    </div>
    <button class="btn" type="submit">Save messages</button>
  </form>
</div>"""

    if eff is None:
        pull_btn = (
            '<form method="post" action="/farm/refresh">'
            '<button class="btn btn-primary" type="submit">Pull week from Google Sheet</button>'
            '</form>'
            if can_pull
            else '<p class="muted">Pull hook not configured.</p>'
        )
        body = f'<div class="wrap">{flash_html}{state_card}{messages_card}<div class="card"><h1>Farm Dashboard</h1><p>No week loaded yet.</p>{pull_btn}</div></div>{_STATE_JS}'
        return _shell("Farm Dashboard", body, _farm_nav())

    confirm_msg = (
        f"Start a new week from Google Sheets? Current week, {eff.member_edit_count} member edit(s), and {eff.edit_count} farm edit(s) will be archived."
        if (eff.edit_count or eff.member_edit_count)
        else "Pull latest order list from Google Sheets?"
    )
    pull_form = (
        f'<form method="post" action="/farm/refresh" onsubmit="return confirm({_e(json.dumps(confirm_msg))})" style="margin:0">'
        f'<button class="btn btn-primary" type="submit">Pull new week from Sheet</button></form>'
        if can_pull
        else ""
    )
    member_pill = (
        f'<span class="pill">{eff.member_edit_count} member edit{"s" if eff.member_edit_count != 1 else ""}</span>'
    )
    edit_pill = (
        f'<span class="pill pill-edit">{eff.edit_count} farm edit{"s" if eff.edit_count != 1 else ""}</span>'
        if eff.edit_count
        else '<span class="pill">0 farm edits</span>'
    )

    group_cards = "".join(
        f'<a class="link-card" href="/farm/group/{_e(g["slug"])}">'
        f'<span>{_e(g["heading"])}</span>'
        f'<span class="muted">{len(g["families"])}</span></a>'
        for g in eff.groups
    )

    catalog = eff.catalog()
    by_band_html = []
    for bkey, blabel, _hdr in SECTION_HEADERS:
        entries = [c for c in catalog if c["band_key"] == bkey]
        if not entries:
            continue
        rows_html = []
        for entry in entries:
            tot_pill = (
                f'<span class="pill pill-edit">Total: {_e(entry["all_total"])} (base {_e(entry["base_all_total"])})</span>'
                if entry["changed"]
                else f'<span class="pill">Total: {_e(entry["all_total"])}</span>'
            )
            rows_html.append(
                f'<a class="item-row-link" href="/farm/item/{_e(entry["slug"])}">'
                f'<span>{_e(_short_item(entry["name"]))}</span>{tot_pill}</a>'
            )
        by_band_html.append(f'<h3>{_e(blabel)}</h3><div class="item-list">{"".join(rows_html)}</div>')

    body = f"""<div class="wrap">
  {flash_html}
  <div class="card" style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:0.6rem">
    <div>
      <h1 style="margin:0">Farm Dashboard</h1>
      <div class="muted">Week pulled: {_e(eff.pulled_at)} · {member_pill} · {edit_pill}</div>
    </div>
    {pull_form}
  </div>

  {state_card}
  {messages_card}

  <div class="card">
    <h2 style="margin-top:0">Printouts</h2>
    <div class="grid-cards">
      <a class="link-card" href="/farm/print/all-totals"><span><strong>Picking List</strong><br><span class="muted">For picking in the fields</span></span></a>
      <a class="link-card" href="/farm/print/group-totals"><span><strong>Group Totals</strong><br><span class="muted">One page per pickup group</span></span></a>
      <a class="link-card" href="/farm/print/meat-breakdown"><span><strong>Meat Breakdown</strong><br><span class="muted">Per-group Nötkött list</span></span></a>
    </div>
  </div>

  <div class="card">
    <h2 style="margin-top:0">Edit by Group</h2>
    <div class="grid-cards">{group_cards}</div>
  </div>

  <div class="card">
    <h2 style="margin-top:0">Edit by Item</h2>
    {"".join(by_band_html)}
  </div>
</div>
{_STATE_JS}"""
    return _shell("Farm Dashboard", body, _farm_nav())


_EDITOR_JS = """<script>
(function () {
  var showAllBox = document.getElementById('show-all-toggle');
  if (showAllBox) {
    showAllBox.addEventListener('change', function () {
      document.body.classList.toggle('show-all', showAllBox.checked);
    });
  }

  function updateTotals(data) {
    document.querySelectorAll('[data-all-total]').forEach(function (el) {
      if (el.dataset.itemName === data.item) {
        var changed = data.all_total !== data.base_all_total;
        el.textContent = changed
          ? 'Total: ' + data.all_total + ' (base ' + data.base_all_total + ')'
          : 'Total: ' + data.all_total;
        el.classList.toggle('pill-edit', changed);
      }
    });
    document.querySelectorAll('[data-group-total]').forEach(function (el) {
      if (el.dataset.groupSlug === data.group && el.dataset.itemName === data.item) {
        var changed = data.group_total !== data.base_group_total;
        el.textContent = changed
          ? 'GroupTotal: ' + data.group_total + ' (base ' + data.base_group_total + ')'
          : 'GroupTotal: ' + data.group_total;
        el.classList.toggle('pill-edit', changed);
      }
    });
  }

  function sendEdit(row, payload, forceOverwrite) {
    var dot = row.querySelector('.save-dot');
    if (dot) dot.textContent = '…';
    fetch('/farm/api/edit', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    })
    .then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    })
    .then(function (data) {
      row.classList.toggle('is-edited', !!data.edited);
      row.classList.remove('is-empty');
      var amtEl = row.querySelector('.amt-input');
      var noteEl = row.querySelector('.note-input');
      if (forceOverwrite || document.activeElement !== amtEl) amtEl.value = data.amount;
      if (forceOverwrite || document.activeElement !== noteEl) noteEl.value = data.note;
      var resetBtn = row.querySelector('.reset-btn');
      if (resetBtn) resetBtn.hidden = !data.edited;
      if (dot) {
        dot.textContent = '✓';
        setTimeout(function () { if (dot.textContent === '✓') dot.textContent = ''; }, 1400);
      }
      updateTotals(data);
    })
    .catch(function () {
      if (dot) dot.textContent = '!';
    });
  }

  document.querySelectorAll('.edit-row').forEach(function (row) {
    var amt = row.querySelector('.amt-input');
    var note = row.querySelector('.note-input');
    var resetBtn = row.querySelector('.reset-btn');
    var timer = null;

    function commit() {
      if (timer) { clearTimeout(timer); timer = null; }
      sendEdit(row, {
        group: row.dataset.group,
        family: row.dataset.family,
        item: row.dataset.item,
        amount: amt.value,
        note: note.value
      }, false);
    }

    function scheduleCommit() {
      if (timer) clearTimeout(timer);
      timer = setTimeout(commit, 450);
    }

    amt.addEventListener('input', scheduleCommit);
    note.addEventListener('input', scheduleCommit);
    amt.addEventListener('change', commit);
    note.addEventListener('change', commit);
    amt.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); commit(); amt.blur(); } });
    note.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); commit(); note.blur(); } });

    if (resetBtn) {
      resetBtn.addEventListener('click', function () {
        if (timer) { clearTimeout(timer); timer = null; }
        sendEdit(row, {
          group: row.dataset.group,
          family: row.dataset.family,
          item: row.dataset.item,
          clear: true
        }, true);
      });
    }
  });
})();
</script>"""


def _render_edit_row(group_slug: str, item_name: str, row: dict) -> str:
    classes = ["edit-row"]
    if row["edited"]:
        classes.append("is-edited")
    if not row["has_activity"]:
        classes.append("is-empty")
    base_label = f'Base: {row["base_amount"]}' if row["base_amount"] != "" else "Base: —"
    hidden = "" if row["edited"] else " hidden"
    return (
        f'<div class="{" ".join(classes)}" '
        f'data-group="{_e(group_slug)}" data-family="{_e(row["family_slug"])}" data-item="{_e(item_name)}">'
        f'<div class="fam-name">{_e(row["family_name"])}</div>'
        f'<div class="base-col">{_e(base_label)}</div>'
        f'<input class="amt-input" type="text" inputmode="decimal" value="{_e(row["amount"])}" aria-label="Amount">'
        f'<input class="note-input" type="text" value="{_e(row["note"])}" placeholder="note…" aria-label="Note">'
        f'<div class="row-actions">'
        f'<span class="save-dot"></span>'
        f'<button type="button" class="reset-btn" title="Reset to base"{hidden}>↺</button>'
        f'</div></div>'
    )


def render_farm_item(eff, item_slug: str) -> str | None:
    view = eff.item_view(item_slug)
    if not view:
        return None
    catalog = eff.catalog()
    options = []
    for entry in catalog:
        sel = " selected" if entry["slug"] == item_slug else ""
        options.append(
            f'<option value="/farm/item/{_e(entry["slug"])}"{sel}>'
            f'[{_e(entry["band_label"])}] {_e(_short_item(entry["name"], 54))} ({_e(entry["all_total"])})'
            f'</option>'
        )
    all_pill_cls = "pill pill-edit" if view["changed"] else "pill"
    all_pill_text = (
        f'Total: {view["all_total"]} (base {view["base_all_total"]})'
        if view["changed"]
        else f'Total: {view["all_total"]}'
    )

    blocks = []
    for g in view["groups"]:
        g_cls = "pill pill-edit" if g["changed"] else "pill"
        g_text = (
            f'GroupTotal: {g["group_total"]} (base {g["base_group_total"]})'
            if g["changed"]
            else f'GroupTotal: {g["group_total"]}'
        )
        rows_html = "".join(_render_edit_row(g["group_slug"], view["name"], r) for r in g["rows"])
        active_count = sum(1 for r in g["rows"] if r["has_activity"])
        empty_hint = '<div class="empty-hint">No orders in this group.</div>' if active_count == 0 else ""
        blocks.append(
            f'<div class="subhead">'
            f'<span class="subhead-title"><a href="/farm/group/{_e(g["group_slug"])}">{_e(g["group_heading"])}</a></span>'
            f'<span class="subhead-totals">'
            f'<span class="{g_cls}" data-group-total data-group-slug="{_e(g["group_slug"])}" data-item-name="{_e(view["name"])}">{_e(g_text)}</span>'
            f'</span></div>'
            f'<div class="row-list">{empty_hint}{rows_html}</div>'
        )

    sticky = f"""<div class="sticky-bar">
  <div class="sticky-inner">
    <div style="display:flex;flex-wrap:wrap;align-items:center;gap:0.5rem;min-width:0">
      <select onchange="if(this.value)location.href=this.value" style="max-width:100%;padding:0.28rem 0.45rem;font:inherit;border:1px solid var(--border);border-radius:4px">
        {"".join(options)}
      </select>
      <label class="muted" style="white-space:nowrap;cursor:pointer">
        <input id="show-all-toggle" type="checkbox"> Show all families
      </label>
    </div>
    <div class="totals-bar">
      <span class="{all_pill_cls}" data-all-total data-item-name="{_e(view["name"])}">{_e(all_pill_text)}</span>
    </div>
  </div>
</div>"""

    body = f"""{sticky}
<div class="wrap">
  <h1 style="font-size:1.1rem;white-space:pre-wrap;margin-top:0.4rem">{_e(view["name"])}</h1>
  {"".join(blocks)}
</div>
{_EDITOR_JS}"""
    return _shell(f'Farm — {_short_item(view["name"], 40)}', body, _farm_nav("items"))


def render_farm_group(eff, group_slug: str, band_filter: str = "all") -> str | None:
    view = eff.group_view(group_slug, band_filter=band_filter)
    if not view:
        return None
    options = []
    for g in eff.groups:
        sel = " selected" if g["slug"] == group_slug else ""
        options.append(f'<option value="/farm/group/{_e(g["slug"])}"{sel}>{_e(g["heading"])}</option>')

    pills = [f'<a href="/farm/group/{_e(group_slug)}?band=all" class="{"active" if band_filter == "all" else ""}">All</a>']
    for bkey, blabel, _hdr in SECTION_HEADERS:
        act = "active" if band_filter == bkey else ""
        pills.append(f'<a href="/farm/group/{_e(group_slug)}?band={_e(bkey)}" class="{act}">{_e(blabel)}</a>')

    sections_html = []
    for sec in view["sections"]:
        sections_html.append(f'<h2>{_e(sec["label"])}</h2>')
        for notice in sec["notices"]:
            sections_html.append(f'<p class="muted">{_e(notice)}</p>')
        for item in sec["items"]:
            g_cls = "pill pill-edit" if item["changed"] else "pill"
            g_text = (
                f'GroupTotal: {item["group_total"]} (base {item["base_group_total"]})'
                if item["changed"]
                else f'GroupTotal: {item["group_total"]}'
            )
            a_changed = item["all_total"] != item["base_all_total"]
            a_cls = "pill pill-edit" if a_changed else "pill"
            a_text = (
                f'Total: {item["all_total"]} (base {item["base_all_total"]})'
                if a_changed
                else f'Total: {item["all_total"]}'
            )
            rows_html = "".join(_render_edit_row(group_slug, item["name"], r) for r in item["rows"])
            active_count = sum(1 for r in item["rows"] if r["has_activity"])
            empty_hint = '<div class="empty-hint">No orders for this item in this group.</div>' if active_count == 0 else ""
            sections_html.append(
                f'<div class="subhead">'
                f'<span class="subhead-title"><a href="/farm/item/{_e(item["slug"])}">{_e(_short_item(item["name"], 68))}</a></span>'
                f'<span class="subhead-totals">'
                f'<span class="{g_cls}" data-group-total data-group-slug="{_e(group_slug)}" data-item-name="{_e(item["name"])}">{_e(g_text)}</span>'
                f'<span class="{a_cls}" data-all-total data-item-name="{_e(item["name"])}">{_e(a_text)}</span>'
                f'</span></div>'
                f'<div class="row-list">{empty_hint}{rows_html}</div>'
            )

    sticky = f"""<div class="sticky-bar">
  <div class="sticky-inner">
    <div style="display:flex;flex-wrap:wrap;align-items:center;gap:0.5rem">
      <select onchange="if(this.value)location.href=this.value" style="padding:0.28rem 0.45rem;font:inherit;border:1px solid var(--border);border-radius:4px">
        {"".join(options)}
      </select>
      <label class="muted" style="white-space:nowrap;cursor:pointer">
        <input id="show-all-toggle" type="checkbox"> Show all families
      </label>
    </div>
    <div class="filter-pills" style="margin:0">{"".join(pills)}</div>
  </div>
</div>"""

    body = f"""{sticky}
<div class="wrap">
  {"".join(sections_html)}
</div>
{_EDITOR_JS}"""
    return _shell(f'Farm — {view["group_heading"]}', body, _farm_nav("groups"))


def render_farm_all_items(eff, band_filter: str = "all") -> str:
    """Sequential By-Item overview of every item across all groups."""
    pills = [f'<a href="/farm/all-items?band=all" class="{"active" if band_filter == "all" else ""}">All</a>']
    for bkey, blabel, _hdr in SECTION_HEADERS:
        act = "active" if band_filter == bkey else ""
        pills.append(f'<a href="/farm/all-items?band={_e(bkey)}" class="{act}">{_e(blabel)}</a>')

    catalog = eff.catalog()
    sections_html = []
    for bkey, blabel, _hdr in SECTION_HEADERS:
        if band_filter != "all" and bkey != band_filter:
            continue
        entries = [c for c in catalog if c["band_key"] == bkey]
        if not entries:
            continue
        sections_html.append(f'<h2 style="margin-top:1.2rem;border-bottom:2px solid var(--border);padding-bottom:0.25rem">{_e(blabel)}</h2>')
        for entry in entries:
            view = eff.item_view(entry["slug"])
            if not view:
                continue
            all_cls = "pill pill-edit" if view["changed"] else "pill"
            all_text = (
                f'Total: {view["all_total"]} (base {view["base_all_total"]})'
                if view["changed"]
                else f'Total: {view["all_total"]}'
            )
            blocks = []
            for g in view["groups"]:
                g_cls = "pill pill-edit" if g["changed"] else "pill"
                g_text = (
                    f'GroupTotal: {g["group_total"]} (base {g["base_group_total"]})'
                    if g["changed"]
                    else f'GroupTotal: {g["group_total"]}'
                )
                rows_html = "".join(_render_edit_row(g["group_slug"], view["name"], r) for r in g["rows"])
                active_count = sum(1 for r in g["rows"] if r["has_activity"])
                empty_hint = '<div class="empty-hint">No orders in this group.</div>' if active_count == 0 else ""
                blocks.append(
                    f'<div class="subhead">'
                    f'<span class="subhead-title"><a href="/farm/group/{_e(g["group_slug"])}">{_e(g["group_heading"])}</a></span>'
                    f'<span class="subhead-totals">'
                    f'<span class="{g_cls}" data-group-total data-group-slug="{_e(g["group_slug"])}" data-item-name="{_e(view["name"])}">{_e(g_text)}</span>'
                    f'</span></div>'
                    f'<div class="row-list">{empty_hint}{rows_html}</div>'
                )
            sections_html.append(
                f'<div class="card" style="margin-top:0.8rem">'
                f'<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;gap:0.5rem;margin-bottom:0.35rem">'
                f'<h3 style="margin:0;font-size:1rem;white-space:pre-wrap">'
                f'<a href="/farm/item/{_e(view["slug"])}">[{_e(blabel)}] {_e(view["name"])}</a></h3>'
                f'<span class="{all_cls}" data-all-total data-item-name="{_e(view["name"])}">{_e(all_text)}</span>'
                f'</div>'
                f'{"".join(blocks)}'
                f'</div>'
            )

    sticky = f"""<div class="sticky-bar">
  <div class="sticky-inner">
    <div style="display:flex;flex-wrap:wrap;align-items:center;gap:0.6rem">
      <strong>All Items</strong>
      <label class="muted" style="white-space:nowrap;cursor:pointer">
        <input id="show-all-toggle" type="checkbox"> Show all families
      </label>
    </div>
    <div class="filter-pills" style="margin:0">{"".join(pills)}</div>
  </div>
</div>"""

    body = f"""{sticky}
<div class="wrap">
  {"".join(sections_html) or '<p class="muted">No items in this section.</p>'}
</div>
{_EDITOR_JS}"""
    return _shell("Farm — All Items", body, _farm_nav("all-items"))


# ---------------- Printable Sheets ----------------

def render_print_all_totals(eff) -> str:
    bands = eff.all_totals_print()
    group_headers = "".join(f'<th class="num">{_e(g["clean_name"])}</th>' for g in eff.groups)
    parts = [
        '<div class="sheet">',
        f'<h1>Picking List</h1>',
        f'<p class="meta">Pulled: {_e(eff.pulled_at)}</p>',
    ]
    for band in bands:
        parts.append(f'<h2>{_e(band["label"])}</h2>')
        parts.append(f'<table><thead><tr><th>Item</th><th class="num">Total</th>{group_headers}</tr></thead><tbody>')
        for row in band["rows"]:
            all_cell = _e(row["all_total"])
            if row["changed"]:
                all_cell = f'<strong>{_e(row["all_total"] or "0")}</strong> <span class="base-note">({_e(row["base_all_total"] or "0")})</span>'
            else:
                all_cell = f'<strong>{all_cell}</strong>'
            g_cells = []
            for gc in row["per_group"]:
                if gc["changed"]:
                    g_cells.append(f'<td class="num"><strong>{_e(gc["total"] or "0")}</strong> <span class="base-note">({_e(gc["base_total"] or "0")})</span></td>')
                else:
                    g_cells.append(f'<td class="num">{_e(gc["total"])}</td>')
            parts.append(f'<tr><td class="item-col">{_e(row["name"])}</td><td class="num">{all_cell}</td>{"".join(g_cells)}</tr>')
        parts.append("</tbody></table>")
    parts.append("</div>")
    return _print_shell("Picking List", "\n".join(parts), "@page { size: landscape; margin: 10mm; }")


def render_print_group_totals(eff) -> str:
    pages = eff.group_totals_print()
    parts = []
    for page in pages:
        sec_parts = []
        for sec in page["sections"]:
            rows_html = []
            for row in sec["rows"]:
                if row["changed"]:
                    val = f'<strong>{_e(row["total"] or "0")}</strong> <span class="base-note">(base {_e(row["base_total"] or "0")})</span>'
                else:
                    val = _e(row["total"])
                rows_html.append(f'<tr><td class="item-col">{_e(row["name"])}</td><td class="num">{val}</td></tr>')
            if rows_html:
                sec_parts.append(
                    f'<h2>{_e(sec["label"])}</h2>'
                    f'<table><thead><tr><th>Item</th><th class="num">GroupTotal</th></tr></thead>'
                    f'<tbody>{"".join(rows_html)}</tbody></table>'
                )
        note_html = f'<p class="note">{_e(page["note"])}</p>' if page["note"] else ""
        parts.append(
            f'<section class="print-page">'
            f'<h1>{_e(page["group_heading"])} — Group Totals</h1>'
            f'<p class="meta">Pulled: {_e(eff.pulled_at)}</p>'
            f'{note_html}'
            f'{"".join(sec_parts) or "<p class=meta>No items.</p>"}'
            f'</section>'
        )
    return _print_shell("Group Totals", "\n".join(parts), "@page { size: portrait; margin: 12mm; }")


def render_print_meat_breakdown(eff) -> str:
    pages = eff.meat_breakdown_print()
    parts = []
    for page in pages:
        inner = []
        for notice in page["notices"]:
            inner.append(f'<p class="note">{_e(notice)}</p>')
        if page["items"]:
            rows_html = []
            for item in page["items"]:
                if item["changed"]:
                    tot_val = f'<strong>{_e(item["total"] or "0")}</strong> <span class="base-note">(base {_e(item["base_total"] or "0")})</span>'
                else:
                    tot_val = _e(item["total"])
                fam_bits = []
                for ord_row in item["orders"]:
                    if ord_row["edited"] and ord_row["amount"] != ord_row["base_amount"]:
                        qty = f'<strong>{_e(ord_row["amount"] or "0")}</strong> <span class="base-note">({_e(ord_row["base_amount"] or "0")})</span>'
                    else:
                        qty = f'<strong>{_e(ord_row["amount"])}</strong>'
                    note_s = f' <em>({_e(ord_row["note"])})</em>' if ord_row["note"] else ""
                    fam_bits.append(f'{_e(ord_row["family_name"])}: {qty}{note_s}')
                rows_html.append(
                    f'<tr>'
                    f'<td class="item-col">{_e(item["name"])}</td>'
                    f'<td class="num">{tot_val}</td>'
                    f'<td>{", ".join(fam_bits)}</td>'
                    f'</tr>'
                )
            inner.append(
                '<table><thead><tr><th>Item</th><th class="num">GroupTotal</th><th>Families</th></tr></thead>'
                f'<tbody>{"".join(rows_html)}</tbody></table>'
            )
        elif not page["notices"]:
            inner.append('<p class="meta">No meat items in this group.</p>')
        parts.append(
            f'<section class="print-page">'
            f'<h1>{_e(page["group_heading"])} — Meat Breakdown</h1>'
            f'<p class="meta">Pulled: {_e(eff.pulled_at)}</p>'
            f'{"".join(inner)}'
            f'</section>'
        )
    return _print_shell("Meat Breakdown", "\n".join(parts), "@page { size: portrait; margin: 12mm; }")
