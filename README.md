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
| `index.html` | The site page: tabs, tables, charts, the live-score refresh, and the playoff scenario calculator |
| `data.json` | What the page shows. Rebuilt by `update.py` on every run |
| `store.json` | The full season record (source of truth). Only added to |
| `espn_week.js` | Reads one week from ESPN (read-only; the league is public, so no sign-in) |
| `update.py` | Merges a week into `store.json`, adds NFL play-by-play and snap counts from nflverse, checks everything, writes `data.json` |
| `scripts/update_site.mjs` | Picks which week(s) to pull, runs the two above |
| `scripts/infer_trades.mjs` | Works out trades from public ESPN data (tested on 2026; planned for next season) |
| `.github/workflows/update.yml` | The schedule and deploy steps |

## Playoff scenarios (Playoffs tab)

Pick up to as many managers as there are playoff spots to see whether they can all make it.

- **Paths:** every remaining regular-season game can be a win, a loss or a tie (a tie counts as half a win), so the page checks
  all 3^n sets of results, where n is the number of games left. It lists the sets that get everyone in, merged so that
  games that don't matter are left out. When teams finish tied in wins, ties go to total points; those paths also list
  how much one team has to outscore another by over the rest of the regular season. Paths are listed with 13 games
  (about 3 weeks) or fewer left.
- **Chances:** the page simulates the rest of the regular season 20,000 times. Each team's weekly score is drawn from a
  normal distribution with that team's season average and spread; a team with fewer than 4 games uses the league-wide
  spread and an average pulled toward the league average. The headline is the share of simulations in which everyone
  picked makes it, and each path's chance is the share in which its results happen and everyone picked makes it, so
  the paths add up to the headline. A fixed random seed keeps the numbers the same between visits until the data
  changes. The simulation knows only season-long scoring, not injuries or lineup changes.
- **ESPN's estimate:** with one manager picked, ESPN's own playoff chance is shown alongside (from ESPN's standings data,
  also used for the Playoff % column). ESPN doesn't publish its method, so the two won't always match.
- **Statuses:** "clinched" and "eliminated" are exact, worked out from every possible set of results, not from the
  simulation. A team that can still go either way never shows exactly 0% or 100%.
- **Schedule:** each update saves the full season schedule from ESPN (`sched` in `data.json`), so the calculator works
  with several weeks left.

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
