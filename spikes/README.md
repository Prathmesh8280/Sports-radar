# Feasibility spike scripts

Throwaway scripts that validate candidate data providers for
[docs/discovery/api-validation.md](../docs/discovery/api-validation.md).
They are **not** application code.

- Python 3.11+, standard library only (no installs).
- API keys come from environment variables. They are never printed, logged or written to disk.
- Successful responses are cached in `spikes/.cache/`, which is git-ignored, so a rerun spends no quota. Delete the folder to force fresh calls.
- Downloaded datasets (Cricsheet zips) belong outside the repo or in `spikes/data/`, which is also git-ignored. Do not commit third-party data.

## 1. Get free keys (no payment details needed)

| Provider | Register at | Env variable | Free limit |
|---|---|---|---|
| BALLDONTLIE | https://www.balldontlie.io (Sign up, then copy the key from the account dashboard) | `BALLDONTLIE_API_KEY` | 5 requests/min |
| football-data.org | https://www.football-data.org/client/register (token is emailed) | `FOOTBALL_DATA_API_KEY` | 10 requests/min, 12 competitions |
| CricketData.org | https://cricketdata.org (Sign up, then copy the key from the member area) | `CRICKETDATA_API_KEY` | 100 hits/day |

Cricsheet needs no key.

## 2. Set keys for the current terminal only (PowerShell)

```powershell
$env:BALLDONTLIE_API_KEY   = "<your key>"
$env:FOOTBALL_DATA_API_KEY = "<your key>"
$env:CRICKETDATA_API_KEY   = "<your key>"
```

These last only for that terminal window. Never paste keys into code, docs, commits or chat transcripts.

## 3. Run

```powershell
python spikes/football_data.py          # ~8 calls, under 2 minutes
python spikes/bdl_nba.py 2026           # ~15 calls, about 3 minutes at 5/min (first run)
python spikes/cricketdata.py            # ~6-8 of your 100 daily hits
python spikes/cricsheet.py <path>\recently_added_30_json.zip
python spikes/cricsheet.py <path>\ipl_json.zip --event "Indian Premier League" --season 2026
```

Cricsheet archives: https://cricsheet.org/downloads/ (for example `recently_added_30_json.zip`, `ipl_json.zip`).

Each script prints the calls it made. Share its output, never your keys, to complete the BLOCKED sections of the validation report.
