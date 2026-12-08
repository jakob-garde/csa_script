# CSA Script — Marcello's Farm CSA

Web app for Marcello's Farm's weekly CSA order list: member ordering & pickup views on `/`, plus the farm dashboard, live post-lock editors, and printable sheets on `/farm/`.

## Setup & Local Run

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python serve.py
```

If `data/week.json` does not exist yet, `serve.py` bootstraps from `DEV_CSA_lista.xlsx` when present.

- Member view: `http://127.0.0.1:8080/` (dev default password: `tomat`)
- Farm dashboard: `http://127.0.0.1:8080/farm/` (dev default password: `farm`)

## Configuration (Environment Variables)

| Variable | Purpose | Default |
|---|---|---|
| `CSA_PORT` | HTTP port to bind (or pass as `argv[1]`) | `8080` |
| `CSA_DATA_DIR` | Directory for `week.json`, `member_edits.json`, `edits.json`, `state.json`, `events.jsonl`, `archive/` | `./data` |
| `CSA_MEMBER_PASSFILE` | File whose first line is the member password | dev default `tomat` |
| `CSA_FARM_PASSFILE` | File whose first line is the farm admin password (falls back to `CSA_REFRESH_PASSFILE`) | dev default `farm` |
| `CSA_SHEET_URL` | Google Sheet URL or bare spreadsheet ID used by `tools/pull.py` | — |
| `CSA_SHEET_FILE` | File whose first line holds the Google Sheet URL/ID (used if `CSA_SHEET_URL` is unset) | — |

```bash
mkdir -p ~/.local/state
printf '%s\n' 'member-pass' > ~/.local/state/csa-member-pass
printf '%s\n' 'farm-pass'   > ~/.local/state/csa-farm-pass
printf '%s\n' 'https://docs.google.com/spreadsheets/d/...' > ~/.local/state/csa-sheet-url
```

## Pulling the Google Sheet Manually

```bash
python3 tools/pull.py                         # uses CSA_SHEET_URL / CSA_SHEET_FILE / DEFAULT_SHEET
python3 tools/pull.py SHEET_URL_OR_ID         # writes DEV_CSA_lista.xlsx
```

## Systemd Service (Pi / Office Box)

Edit `User`, `WorkingDirectory`, `ExecStart`, and the `Environment=` paths in `tools/csa.service`, then install:

```bash
sudo cp tools/csa.service /etc/systemd/system/csa.service
sudo systemctl daemon-reload
sudo systemctl enable --now csa
journalctl -u csa -f
```

### Quick Tunnel for Testing

```bash
~/.local/bin/cloudflared tunnel --url http://127.0.0.1:8080 --no-autoupdate 2>&1 | tee ~/.local/state/csa-tunnel.log
```

## Daily Health Check

Prints only when the public IP changes or the server stops answering. First run records the IP; `--accept` stores a new one.

```bash
15 7 * * * python3 /path/to/csa_script/tools/check.py
python3 tools/check.py --accept
```

## Contributing & Deployment

- Anyone with repo access pushes directly; run the tests first.
- Pushing does not deploy - Jakob handles that. Let him know when a change is ready.
- `current_gscode/` holds the original Google Apps Script this app is based on (sheet parsing, member presentation, and the old printout generators).

## Tests

```bash
venv/bin/python3 -m unittest discover -s tests -t . -v
```

## Domain Name

Planned: a subdomain of `marcellosfarm.se` in Loopia's DNS editor (one A record, TTL 300; leave the apex `marcellosfarm.se` record untouched).

