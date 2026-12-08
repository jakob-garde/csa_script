"""HTML views for Member pages (waiting, open ordering, locked read-only, group totals)."""

from __future__ import annotations

from csa.store import DEFAULT_WAITING_MESSAGE
from csa.views.common import _e, _format_amount_cell, _format_note_cell, _member_nav, _shell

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
    msg = waiting_message.strip() or DEFAULT_WAITING_MESSAGE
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
        w_msg = state_doc.get("waiting_message", "").strip() or DEFAULT_WAITING_MESSAGE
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
