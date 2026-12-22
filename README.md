# Weeding Crashers tracker

Fantasy football tracker for the Weeding Crashers ESPN league (league 733858481), hosted on GitHub Pages.

**Live site: https://michaelzhang2125.github.io/weeding-crashers/**

## Opening the site from this repository

- **The link above** always works, and so does the link in the repository's **About** box on the right of the main page,
  if it has been added (gear icon next to About → tick **Use your GitHub Pages website** → Save change).
- **Settings → Pages** shows the address under "Your site is live at".
- **Actions →** any **Update tracker** run that published → the **deploy** job shows the address under its name.
- **Environments → github-pages** (right-hand column of the main page) → **View deployment**.

## How it updates

| Part | How | How often |
|---|---|---|
| Live tab (scores, lineups in progress) | The page reads ESPN directly in the visitor's browser | Every 60 seconds while the page is open |
| Everything else | The **Update tracker** workflow runs `scripts/update_site.mjs`, which runs `espn_week.js` and `update.py`, then commits `store.json` and `data.json` and redeploys the site | Every 15 minutes during games, every 3 hours otherwise |

GitHub may start scheduled runs a few minutes late on busy days. To update right away: **Actions → Update tracker → Run workflow**.

## Files

| File | What it is |
|---|---|
| `index.html` | The site page: Home page, tabs, tables, charts, the live-score refresh, the playoff scenario calculator, the NFL scores tab and the NFL playoff race tab |
| `data.json` | What the page shows. Rebuilt by `update.py` on every run |
| `store.json` | The full season record (source of truth). Only added to |
| `espn_week.js` | Reads one week from ESPN (read-only; the league is public, so no sign-in) |
| `update.py` | Merges a week into `store.json`, adds NFL play-by-play and snap counts from nflverse, checks everything, writes `data.json` |
| `scripts/update_site.mjs` | Picks which week(s) to pull, runs the two above |
| `scripts/infer_trades.mjs` | Works out trades from public ESPN data (tested on 2026; planned for next season) |
| `.github/workflows/update.yml` | The schedule and deploy steps |
| `REBUILD.md` | Step-by-step guide to recreating the tracker for a new league or season |

## Playoffs tab, during the regular season: playoff scenarios

Shown until the regular season ends; after that this whole section (calculator and "pick the winners") is replaced by
team ratings and odds (next section), since nothing is left to pick.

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
- **Pick the winners:** pick results for any remaining regular-season game. The chances are re-simulated with those
  results fixed, and the paths and clinched / eliminated labels only consider combinations that match the picks, so
  paths can be listed earlier than the last 3 weeks once enough games are picked.
- **ESPN's estimate:** with one manager picked, ESPN's own playoff chance is shown alongside (from ESPN's standings data,
  also used for the Playoff % column). ESPN doesn't publish its method, so the two won't always match.
- **Statuses:** "clinched" and "eliminated" are exact, worked out from every possible set of results, not from the
  simulation. A team that can still go either way never shows exactly 0% or 100% (it shows <0.1% or >99.9%).
- **Schedule:** each update saves the full season schedule from ESPN (`sched` in `data.json`), so the calculator works
  with several weeks left.

## Playoffs tab, after the regular season: team ratings and odds

Once ESPN marks the last regular-season week final, the playoff scenarios section is hidden and three tables take its
place (all in `index.html`):

- **Team ratings** (`teamRatings(from, to)`): each team's points for, against and margin per game, and three ratings
  side by side: regular season (Weeks 1–14), playoffs (completed playoff weeks only) and overall (every completed week).
  Rating = 25% points per game + 75% (league average + point differential per game); e.g. Jackson's 2026 regular season,
  130.7 scored and 107.5 allowed against a 126.5 league average, rates 143.9.
- **Championship odds, week by week** (`bracketOdds()`, mode `win`): the four playoff teams' title odds after the last
  regular-season week, after the semifinals and after the first week of the two-week final. A team knocked out shows 0;
  the headline names the champion.
- **Beer mile odds, week by week** (mode `lose`): the four consolation teams' odds of finishing 8th (lose the consolation
  semifinal, then the two-week 7th-place game). 0 once a team is safe.

**Live odds in the finals** (`liveFinalOdds()`): while the two-week championship and the beer mile (last place) game
are being played, both tables get a "Live, Wk N" column that refreshes with each live score check. Same odds rating, with
ESPN's projection for this week's lineup. Expected rest of the week = rating × the share of the lineup's projection still to play (not started:
full projection; in progress: projection minus points so far). Margin ~ Normal(lead so far + expected rest,
SD·√(share left A + share left B + 2 × weeks after this one)).

**Who plays whom:** semifinal pairs come from ESPN's schedule for the semifinal week (`semiPairs()`); in this league the
main bracket is 1v4 and 2v3, and the consolation bracket 5v6 and 7v8. Without a schedule it falls back to top v
bottom.

**How the odds are set:** the odds use their own rating (`oddsRate()`), separate from the Team ratings table: 50%
(league average + point differential per game) + 25% points per game + 25% ESPN's projected points for the team's
starters in the next week to be played. Projections are saved by `update.py` before each week's first kickoff
(`proj` in `data.json`; Week 15 of 2026 was recovered from the site's saved data). Each column uses every completed
week through that week (so playoff weeks count once they finish). A weekly score is the rating plus a normal swing with the league's pooled week-to-week standard deviation
(about 24 points in 2026). Team x outscores y over n remaining weeks, already leading by L, with probability
Φ((L + n·gap) / (SD·√(2n))): a one-week game is Φ(gap / (SD·√2)) and the two-week final Φ(gap / SD). With four teams the
semifinal and the possible finals combine exactly (no simulation). Shown as American odds (+142, −150).

### Headline (same model, after the regular season)

- Semifinal week: "Fantasy Playoffs Set; Jackson favored to win at +142"
- After the semifinals: "Jackson v Michael Final; Michael favored to win at −102"
- After the first week of the two-week final: "…; Jackson favored to win at −256, change from +102 odds last week"
- After the final: "Michael wins 2026 Weeding Crashers"

The headline (`titleHeadline()`) only moves on when ESPN marks a week final. During the regular season it shows the
record leader and how many playoff spots are still open.

## Home page

The site opens on a Home page: a welcome message, what's in each tab, when things update, how the numbers are
worked out (including the normal-distribution assumptions behind the simulations), data sources, and a legend of
colors, abbreviations and terms. The headline figures at the top appear once you open any other tab.

## Player colors

Player names are red when on injured reserve (ESPN), green when their NFL team has clinched a playoff spot, and gray
when it has been eliminated (ESPN's official clinch marks, saved with each update as `nfl.status`).

## Wins swung and losses on the bench (Players tab)

- **Wins swung:** in a win, a starter whose points minus his replacement's exceed the winning margin decided the game.
  The replacement is the best bench player who could fill his slot, or the median bench score at that position if
  nobody on the bench fits. Each such starter gets 1, so several can share one close game.
- **Losses on the bench:** in a loss, a starter outscored by a bench player who could have filled his slot, by more
  than the losing margin. Each such starter gets 1.
- Counted for every completed game, playoffs included, per stint and for the whole season.

## NFL scores tab

Every game for a chosen week or playoff round (or all weeks), filterable by team, grouped by day in kickoff order (US Eastern).
Each game shows away and home teams with current records, the score, and the pregame spread, over/under and moneylines.
- **Schedule, final scores and lines:** nflverse `games.csv` (`gameday`, `gametime`, `away_moneyline`, `home_moneyline`,
  `spread_line`, `total_line`, `location`, `overtime`, `espn`), refreshed with every site update.
- **Live scores:** the page reads ESPN's public NFL scoreboard (`site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard`)
  when the tab is opened and every 30 seconds while a game is in progress: quarter and clock, down and distance, and who has the
  ball. If ESPN can't be reached, the nflverse scores are shown.

## NFL playoff race tab

- **Data:** the 2026 regular-season schedule, scores, betting spreads and divisions from nflverse (`nfl` in
  `data.json`, refreshed each run), and ESPN's official seeds and clinch marks (x, y, z, *, e). `update.py` reads ESPN's
  NFL standings itself on every run, so seeds stay current after the fantasy season ends.
- **Columns:** Div is the division record; Playoffs and Div win are the chances of making the playoffs and of winning
  the division.
- **Chances:** the rest of the season is simulated 10,000 times (5,000 with picks). Each game's margin is drawn from a
  normal distribution centered on the betting spread when one is posted, otherwise on a rating from each team's point
  differential (60% of net points per game) plus 1.5 points for home field, with a spread of ±13.5 points.
- **Tiebreakers:** the NFL's order is applied: division (head-to-head, division record, common games, conference
  record, strength of victory, strength of schedule) and wild card (head-to-head sweep, conference record, common
  games with at least 4, strength of victory, strength of schedule), restarting when a multi-team tie is reduced.
  The final points-based steps are approximated by net points, then a coin flip.
- **Calculator:** pick up to 7 teams for the chance they all make it, plus the remaining games that move that chance
  most. **Pick the winners** fixes results and reruns the simulation.
- **Bracket** (third button next to AFC / NFC): all 14 playoff teams, AFC on the left and NFC on the right, meeting in
  the Super Bowl in the middle. Before Week 18 ends it's "if the season ended today" (ESPN's current seeds). Wild Card:
  #2 hosts #7, #3 hosts #6, #4 hosts #5, #1 has a bye. The Divisional round is reseeded (#1 hosts the lowest remaining
  seed; the other two winners meet at the higher seed), conference championships are at the higher seed, and the Super
  Bowl is at a neutral site. Results, kickoff times and pregame lines (spread, over/under, moneylines) come from nflverse's playoff games (weeks 19–22,
  `post` in `data.json`), so the bracket fills in round by round through the Super Bowl. Slots not yet known say who
  goes there (e.g. "Lowest remaining seed").
- Teams are shown in team colors (chosen for readability; lightened in dark mode).

## Safety

- Only read requests go to ESPN; nothing in the league is ever changed.
- `update.py` refuses to write `data.json` if a week is missing teams or games, a team's starters don't add up to ESPN's score,
  the drafted/waiver/trade split doesn't add up, or ESPN returns fewer trades than before. A failed run publishes nothing
  and shows as a red X under **Actions**.
- Every update is a commit, so any change can be undone from the history.

## Trades without a sign-in

ESPN's own trade history needs a signed-in ESPN account, but the site never signs in. Two pieces cover trades instead:

- **This season (2026):** the 11 trades are a fixed list inside `espn_week.js`. The trade deadline (Dec 2) has passed, so the
  list is final.
- **Future seasons:** `scripts/infer_trades.mjs` works trades out from data ESPN shares publicly for public leagues:
  1. It compares every team's roster week to week. A player who shows up on a new team either was picked up or was traded.
  2. ESPN's public transaction log lists every waiver and free-agent pickup and drop, with player and team. A move with a
     matching pickup is a pickup; a move without one is a trade.
  3. A player dropped by a team that didn't have him the week before (and didn't pick him up) came in a trade and was
     dropped before the next weekly roster.
  4. ESPN trades are always between two teams, so each week's moves are grouped by team pair.

  Tested against 2026: it rebuilt all 11 trades and all 43 player moves exactly, each in the right week. Limits: a trade
  shows up once the next weekly roster is saved (within a few hours with this schedule), and a player traded and moved
  again within the same week would be missed. A small hand-edited trades file can cover anything it misses.

  Run it with `node scripts/infer_trades.mjs <leagueId> <season> <lastWeek>`. It needs the league to be public.

## Notes

- To see the site from your own computer: run `python -m http.server` in this folder and open `http://localhost:8000`.
  Opening `index.html` directly shows no data, because browsers block a local file from loading `data.json`.
