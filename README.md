# Weeding Crashers tracker

Fantasy football tracker for the Weeding Crashers ESPN league (league 733858481), hosted on GitHub Pages.

## How it updates

| Part | How | How often |
|---|---|---|
| Live tab (scores, lineups in progress) | The page reads ESPN directly in the visitor's browser | Every 60 seconds while the page is open |
| Everything else | The **Update tracker** workflow runs `scripts/update_site.mjs`, which runs `espn_week.js` and `update.py`, then commits `store.json` and `data.json` and redeploys the site | Every 15 minutes during games, every 3 hours otherwise |

GitHub may start scheduled runs a few minutes late on busy days. To update right away: **Actions → Update tracker → Run workflow**.

## Files

| File | What it is |
|---|---|
| `index.html` | The site page: tabs, tables, charts, and the live-score refresh |
| `data.json` | What the page shows. Rebuilt by `update.py` on every run |
| `store.json` | The full season record (source of truth). Only added to |
| `espn_week.js` | Reads one week from ESPN (read-only; the league is public, so no sign-in) |
| `update.py` | Merges a week into `store.json`, adds NFL play-by-play and snap counts from nflverse, checks everything, writes `data.json` |
| `scripts/update_site.mjs` | Picks which week(s) to pull, runs the two above |
| `.github/workflows/update.yml` | The schedule and deploy steps |

## Safety

- Only read requests go to ESPN; nothing in the league is ever changed.
- `update.py` refuses to write `data.json` if a week is missing teams or games, a team's starters don't add up to ESPN's score,
  the drafted/waiver/trade split doesn't add up, or ESPN returns fewer trades than before. A failed run publishes nothing
  and shows as a red X under **Actions**.
- Every update is a commit, so any change can be undone from the history.

## Notes

- Trades come from a fixed list inside `espn_week.js`, because ESPN's trade feed needs a sign-in. The 2026 trade deadline
  (Dec 2) has passed, so the list is final. Next season it needs another source.
- To see the site from your own computer: run `python -m http.server` in this folder and open `http://localhost:8000`.
  Opening `index.html` directly shows no data, because browsers block a local file from loading `data.json`.
