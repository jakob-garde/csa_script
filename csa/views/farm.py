"""HTML views for the Farm dashboard and live order editors."""

from __future__ import annotations

import json

from csa.bands import SECTION_HEADERS
from csa.views.common import _band_filter_pills, _e, _farm_nav, _shell, _short_item, _total_pill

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


def _render_item_group_blocks(view: dict) -> str:
    blocks = []
    for g in view["groups"]:
        g_pill = _total_pill(
            "GroupTotal",
            g["group_total"],
            g["base_group_total"],
            g["changed"],
            f'data-group-total data-group-slug="{_e(g["group_slug"])}" data-item-name="{_e(view["name"])}"',
        )
        rows_html = "".join(_render_edit_row(g["group_slug"], view["name"], r) for r in g["rows"])
        active_count = sum(1 for r in g["rows"] if r["has_activity"])
        empty_hint = '<div class="empty-hint">No orders in this group.</div>' if active_count == 0 else ""
        blocks.append(
            f'<div class="subhead">'
            f'<span class="subhead-title"><a href="/farm/group/{_e(g["group_slug"])}">{_e(g["group_heading"])}</a></span>'
            f'<span class="subhead-totals">{g_pill}</span></div>'
            f'<div class="row-list">{empty_hint}{rows_html}</div>'
        )
    return "".join(blocks)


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
            tot_pill = _total_pill("Total", entry["all_total"], entry["base_all_total"], entry["changed"])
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
    all_pill = _total_pill(
        "Total",
        view["all_total"],
        view["base_all_total"],
        view["changed"],
        f'data-all-total data-item-name="{_e(view["name"])}"',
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
    <div class="totals-bar">{all_pill}</div>
  </div>
</div>"""

    body = f"""{sticky}
<div class="wrap">
  <h1 style="font-size:1.1rem;white-space:pre-wrap;margin-top:0.4rem">{_e(view["name"])}</h1>
  {_render_item_group_blocks(view)}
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

    pills_html = _band_filter_pills(f'/farm/group/{_e(group_slug)}', band_filter)

    sections_html = []
    for sec in view["sections"]:
        sections_html.append(f'<h2>{_e(sec["label"])}</h2>')
        for notice in sec["notices"]:
            sections_html.append(f'<p class="muted">{_e(notice)}</p>')
        for item in sec["items"]:
            g_pill = _total_pill(
                "GroupTotal",
                item["group_total"],
                item["base_group_total"],
                item["changed"],
                f'data-group-total data-group-slug="{_e(group_slug)}" data-item-name="{_e(item["name"])}"',
            )
            a_pill = _total_pill(
                "Total",
                item["all_total"],
                item["base_all_total"],
                item["all_total"] != item["base_all_total"],
                f'data-all-total data-item-name="{_e(item["name"])}"',
            )
            rows_html = "".join(_render_edit_row(group_slug, item["name"], r) for r in item["rows"])
            active_count = sum(1 for r in item["rows"] if r["has_activity"])
            empty_hint = '<div class="empty-hint">No orders for this item in this group.</div>' if active_count == 0 else ""
            sections_html.append(
                f'<div class="subhead">'
                f'<span class="subhead-title"><a href="/farm/item/{_e(item["slug"])}">{_e(_short_item(item["name"], 68))}</a></span>'
                f'<span class="subhead-totals">{g_pill}{a_pill}</span></div>'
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
    <div class="filter-pills" style="margin:0">{pills_html}</div>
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
    pills_html = _band_filter_pills("/farm/all-items", band_filter)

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
            all_pill = _total_pill(
                "Total",
                view["all_total"],
                view["base_all_total"],
                view["changed"],
                f'data-all-total data-item-name="{_e(view["name"])}"',
            )
            sections_html.append(
                f'<div class="card" style="margin-top:0.8rem">'
                f'<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;gap:0.5rem;margin-bottom:0.35rem">'
                f'<h3 style="margin:0;font-size:1rem;white-space:pre-wrap">'
                f'<a href="/farm/item/{_e(view["slug"])}">[{_e(blabel)}] {_e(view["name"])}</a></h3>'
                f'{all_pill}'
                f'</div>'
                f'{_render_item_group_blocks(view)}'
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
    <div class="filter-pills" style="margin:0">{pills_html}</div>
  </div>
</div>"""

    body = f"""{sticky}
<div class="wrap">
  {"".join(sections_html) or '<p class="muted">No items in this section.</p>'}
</div>
{_EDITOR_JS}"""
    return _shell("Farm — All Items", body, _farm_nav("all-items"))
