"""Printable HTML sheets (Picking List, Group Totals, Meat Breakdown)."""

from __future__ import annotations

from csa.views.common import _e, _print_shell


def _fmt_print_total(total: str, base_total: str, changed: bool, bold_always: bool = False, base_prefix: str = "") -> str:
    if changed:
        return f'<strong>{_e(total or "0")}</strong> <span class="base-note">({base_prefix}{_e(base_total or "0")})</span>'
    if bold_always:
        return f'<strong>{_e(total)}</strong>'
    return _e(total)


def render_print_all_totals(eff) -> str:
    bands = eff.all_totals_print()
    group_headers = "".join(f'<th class="num">{_e(g["clean_name"])}</th>' for g in eff.groups)
    parts = [
        '<div class="sheet">',
        '<h1>Picking List</h1>',
        f'<p class="meta">Pulled: {_e(eff.pulled_at)}</p>',
    ]
    for band in bands:
        parts.append(f'<h2>{_e(band["label"])}</h2>')
        parts.append(f'<table><thead><tr><th>Item</th><th class="num">Total</th>{group_headers}</tr></thead><tbody>')
        for row in band["rows"]:
            all_cell = _fmt_print_total(row["all_total"], row["base_all_total"], row["changed"], bold_always=True)
            g_cells = [
                f'<td class="num">{_fmt_print_total(gc["total"], gc["base_total"], gc["changed"])}</td>'
                for gc in row["per_group"]
            ]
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
            rows_html = [
                f'<tr><td class="item-col">{_e(row["name"])}</td>'
                f'<td class="num">{_fmt_print_total(row["total"], row["base_total"], row["changed"], base_prefix="base ")}</td></tr>'
                for row in sec["rows"]
            ]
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
        inner = [f'<p class="note">{_e(notice)}</p>' for notice in page["notices"]]
        if page["items"]:
            rows_html = []
            for item in page["items"]:
                tot_val = _fmt_print_total(item["total"], item["base_total"], item["changed"], base_prefix="base ")
                fam_bits = []
                for ord_row in item["orders"]:
                    qty = _fmt_print_total(
                        ord_row["amount"],
                        ord_row["base_amount"],
                        bool(ord_row["edited"] and ord_row["amount"] != ord_row["base_amount"]),
                        bold_always=True,
                    )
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
