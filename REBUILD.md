# Rebuilding the league tracker

How to recreate the Weeding Crashers tracker (or something like it) for a new ESPN fantasy football league. It covers what the product is, how it's put together, where every number comes from, and a step-by-step checklist for a new season.

The 2026 version lives at https://michaelzhang2125.github.io/weeding-crashers/ and in the repository https://github.com/michaelzhang2125/weeding-crashers. Its `README.md` documents each feature in detail; this guide is the "how to build it again" companion.

---

## 1. What the product is

A public website for one fantasy league that updates itself, with no server to run:

| Tab | What it shows |
|---|---|
| Home | Welcome message, what's in each tab, update times, methods and assumptions, data sources, legend |
| Live | This week's matchups and every lineup, refreshed from ESPN about once a minute in the visitor's browser |
| Standings | Records, PF/PA and every team stat, with Overall / Regular season / Playoffs views and sortable, explained columns |
| Playoffs | Playoff table with ESPN's playoff odds, brackets (champion and last-place punishment boxes), fantasy playoff scenario calculator, fantasy "pick the winners" |
| Schedule swap | Each manager's scores against every other schedule, plus average wins per schedule |
| Trades & pickups | Each trade's net gain, players' averages before and after, best pickups |
| Insights | All-play record, luck, volatility, full numbers table |
| Stat leaders | Bar charts for any team stat |
| Players | Most valuable players per ownership stint or whole season: red-zone chances, TDs, wins swung, losses on the bench; searchable |
| Positions | Points by position, snap counts, red-zone opportunities by manager and player |
| Points | Weekly and cumulative PF/PA charts |
| NFL scores | Every game by week, playoff round or team in kickoff order: live scores, pregame spread, O/U, moneylines |
| NFL playoff race | NFL standings by conference, playoff odds, calculator, "pick the winners" what-if, and a playoff bracket (AFC / NFC / Bracket buttons) through the Super Bowl |

Player names are colored site-wide: red on injured reserve, green when their NFL team has clinched, gray when it's eliminated.

---

## 2. What you need

1. **An ESPN fantasy league set to public** (League Manager: League settings → "Make league viewable to public"). Public leagues can be read without a sign-in, which is what makes the automation possible. Note the league ID from the league URL (`leagueId=...`).
2. **A free GitHub account** and a **public repository** (free GitHub Pages hosting needs public).
3. In the repository: **Settings → Pages → Source: GitHub Actions**.
4. If building with Claude: connect GitHub to Claude (claude.ai/code → connect GitHub) and install the Claude GitHub App on the repository (https://github.com/apps/claude/installations/select_target → Only select repositories). Without the app, Claude can read but not push.

Nothing else: no server, no database, no paid services, no passwords stored anywhere.

---

## 3. How it fits together

```
                 every 15 min in game windows, every 3 h otherwise
GitHub Actions ─────────────────────────────────────────────────────┐
  scripts/update_site.mjs                                           │
    ├─ espn_week.js  (Node) ── reads ESPN league API + ESPN NFL standings
    └─ update.py     ── merges into store.json, downloads nflverse,
                        checks everything, writes data.json
  commit store.json + data.json (only if changed) ─► deploy Pages ──┘

Visitor's browser:
  index.html ── loads data.json ── draws every tab
             ── reads ESPN directly for live scores (every 60 s), fantasy playoff odds, NFL clinch marks
```

| File | Role |
|---|---|
| `index.html` | The whole site: HTML, CSS and JavaScript in one file. All charts are hand-drawn SVG; no libraries. |
| `data.json` | What the page shows. Rebuilt from scratch on every run. |
| `store.json` | Source of truth: every week, roster, trade and stat ever collected. Only added to. |
| `espn_week.js` | Reads one fantasy week from ESPN and returns JSON. Written to run in a browser tab or in Node 20+ (same `fetch`). |
| `update.py` | Merges a week into `store.json`, adds nflverse data, validates, computes derived numbers, writes `data.json`. Exits non-zero if any check fails. |
| `scripts/update_site.mjs` | Picks which week(s) to pull, runs the two above. |
| `scripts/infer_trades.mjs` | Works out trades from public data (see section 7). |
| `.github/workflows/update.yml` | Schedule, update job, deploy job. |

Design rules that held up well:
- **Keep page and data separate.** The page never contains a number; the updater never touches the page.
- **One source of truth.** `store.json` is never rebuilt, so `data.json` can always be regenerated.
- **Check before publishing.** A failed check publishes nothing; the site stays as it was.
- **Read-only.** Only GET requests go to ESPN; nothing can change the league.

---

## 4. Data sources

### ESPN fantasy API (public league, no sign-in)

Base: `https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/{SEASON}/segments/0/leagues/{LEAGUE_ID}`

| Query | Gives |
|---|---|
| `?view=mSettings` | Scoring, roster slots, regular-season length, playoff teams and weeks, trade deadline |
| `?view=mMatchupScore&scoringPeriodId={w}` | Full season schedule; scores (`totalPointsLive` while games are on, `totalPoints` after) and `pointsByScoringPeriod`, which is the only per-week score in the two-week final |
| `?view=mRoster&scoringPeriodId={w}` | Every roster for that week: lineup slot, player, actual stats (`statSourceId 0`) and projections (`statSourceId 1`). Past weeks return the rosters as they were. |
| `?view=mDraftDetail` | Draft picks (to tell drafted from acquired players) |
| `?view=mTransactions2&scoringPeriodId={w}` | Waiver and free-agent adds/drops with players and teams; trade acceptances (dates only, no players) |
| `?view=mStandings` | `currentSimulationResults.playoffPct`: ESPN's playoff odds per team |
| `?view=kona_player_info` + header `x-fantasy-filter` | Player pool: season totals, injury status (`INJURY_RESERVE`), etc. |
| `https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/{SEASON}?view=proTeamSchedules_wl` | NFL team abbreviations and game times (for game status) |
| `.../seasons/{SEASON}/players?view=players_wl` + `filterIds` | Names for player IDs (players no longer on any roster) |

Useful constants: lineup slots `0 QB, 2 RB, 4 WR, 6 TE, 16 D/ST, 17 K, 20 Bench, 21 IR, 23 FLEX`; positions `1 QB, 2 RB, 3 WR, 4 TE, 5 K, 16 D/ST`; stats `4` pass TD, `25` rush TD, `43` rec TD, `210` games played.

Only the trade feed (`/communication/?view=kona_league_communication`, message type 244) needs a sign-in; see section 7.

### ESPN NFL standings (public)

`https://site.api.espn.com/apis/v2/sports/football/nfl/standings?season={SEASON}`: per team `clincher` (x playoffs, y division, z bye, * #1 seed, e eliminated) and `playoffSeed`. The page can also read it directly.

### nflverse (free, public, on GitHub)

| File | Used for |
|---|---|
| `nflverse-data` releases: `play_by_play_{SEASON}.csv.gz` | Red-zone opportunities and TDs |
| `nflverse-data` releases: `snap_counts_{SEASON}.csv` | Snap counts |
| `nflverse-data` releases: `players/players.csv` | Player IDs → names and positions |
| `nflverse/nfldata` `data/games.csv` | NFL schedule, kickoff date and time (US Eastern), scores, betting spread (`spread_line` = expected home margin), total, moneylines, ESPN game id |
| `site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?seasontype=2&week={W}&dates={SEASON}` | Live NFL scores, clock, down and distance, possession (read by the page, every 30 s during games) |
| `nflverse/nfldata` `data/standings.csv` | Conference and division per team |
| `nflverse/nfldata` `data/teamcolors.csv` | Team colors (the site uses a hand-picked readable set) |

nflverse uses `LA` and `WAS`; ESPN uses `LAR` and `WSH`. Convert to ESPN's.

---

## 5. How each number is worked out

| Metric | Formula |
|---|---|
| PF / PA | Starters' points / opponent's points |
| All-play | Your record if you had played every other team every week |
| Expected wins, Luck | Expected W = all-play win rate × games; Luck = actual W − expected W |
| Volatility | Standard deviation of weekly scores ÷ average score |
| Points left on the bench | Best possible lineup from your roster (slot-eligible, greedy) − actual starters |
| Utilization | Points started ÷ (points started + bench points) |
| Waiver | Points from starters acquired by waiver/free agency |
| Trade in | Points from starters acquired by trade, from the trade week on |
| Trade gain | Each week: actual starters' points − best lineup without the trade (received players removed, given-up players restored) |
| Weekly scoring titles | Weeks with the league's top score (ties count for all) |
| Schedule swap | Your real scores against another manager's opponents; average wins per column = schedule ease |
| Red-zone opportunities | Carries + targets + pass attempts on plays starting inside the 10 / 20 (no two-point tries, no sacks) |
| RZ10 / RZ20 TD% | Rushing + receiving + passing TDs ÷ those opportunities |
| Stint | Consecutive weeks on one fantasy roster; free-agent weeks excluded |
| Wins swung | In a win, a starter whose points − replacement's points > winning margin (replacement = best slot-eligible bench player, else median bench score at the position). Count per starter. |
| Losses on the bench | In a loss, a starter outscored by a slot-eligible bench player by more than the losing margin. Count per starter. |
| Trade averages | Points per start for the old team before the trade and the new team after; 0 if no starts |

---

## 6. Playoff calculators

### Fantasy, during the regular season: scenario calculator

Shown until the last regular-season week is final, then replaced by ratings and odds (below).

- **Paths:** every remaining game has 3 outcomes (win, loss, tie = half a win). All 3^n combinations are checked when n ≤ 13 (the last 3 weeks of an 8-team league). Ties in wins go to total points, so a path can carry conditions like "A outscores B by more than X" (X = current PF gap; "outscore" = total points over the remaining regular-season weeks). Paths are merged so that games that don't matter drop out.
- **Clinched / eliminated:** exact, from the same enumeration (in under every combination / under none even with every tiebreak).
- **Chances:** 20,000 simulated seasons; each team's weekly score ~ Normal(season average, season spread), independent; teams with fewer than 4 games use the league-wide spread and an average blended toward the league average. Fixed random seed so numbers don't jump between visits. Each path's chance is the share of simulations whose results fit the path and get everyone in, so paths add up to the headline.
- **Pick the winners:** any remaining regular-season game can be fixed as a win, loss or tie. The enumeration only varies the unpicked games (so paths show up as soon as ≤ 13 games are left unpicked), and the simulation keeps only seasons that match the picks. Picked games are left out of path text.
- Matching ESPN's own odds exactly isn't possible (their model isn't published); show ESPN's number next to ours, labeled "without your picks" when picks are set.

### NFL

- **Chances:** 10,000 simulated seasons (5,000 when the user has picked results). Each game's home margin ~ Normal(mean, 13.5), where mean = betting spread if posted, else rating(home) − rating(away) + 1.5; rating = 0.6 × net points per game. Tie if |margin| < 0.06 (about 0.35%).
- **Tiebreakers** (official order, restarting whenever a multi-team tie shrinks):
  - Division: head-to-head, division record, common games, conference record, strength of victory, strength of schedule, net points, coin flip.
  - Wild card: first keep only the best team from each division (division rules), then head-to-head (two teams; for three or more only a sweep counts), conference record, common games (minimum 4), strength of victory, strength of schedule, net points, coin flip.
  - Seeds 1–4: division winners ordered by record with wild-card rules; 5–7 the best non-winners.
- **Games that matter most:** from the same simulations, the chance for the chosen teams when each side wins each remaining game; sorted by the swing.
- **Pick the winners:** fixes chosen results and reruns.

### NFL playoff bracket

- Seeds: ESPN's `playoffSeed` (1–7 per conference) when all 7 are present, otherwise the site's own tiebreaker ranking. `update.py` reads ESPN's NFL standings on every run (not only with fantasy weeks), so seeds keep updating after the fantasy season.
- Games: nflverse `games.csv` rows with `game_type` WC / DIV / CON / SB (weeks 19–22), kept as `post` in `data.json`. A winner is the higher score once both scores are in. Each game card also shows the pregame spread, O/U and moneylines, as on the scores tab.
- Bracket rules: Wild Card #2–#7, #3–#6, #4–#5 (#1 bye); Divisional reseeded (#1 vs lowest remaining seed, other two at the higher seed); conference title at the higher seed; Super Bowl neutral. Unknown slots are labeled with who goes there.
- Layout: seven columns (AFC Wild Card → AFC Championship → Super Bowl ← NFC Championship ← NFC Wild Card); under 900 px wide it stacks AFC, Super Bowl, NFC.
- Super Bowl name and site: the Roman numeral is worked out from the season (2026 → LXI). The stadium comes from nflverse's `stadium` column once the game is scheduled; until then `SB_SITES` in `index.html` holds the NFL's announced site and date (2026: SoFi Stadium, Inglewood, California, Feb 14, 2027). Add the next season's entry when the league announces it.
- The scores tab adds the rounds to its week list; ESPN's scoreboard uses `seasontype=3` with weeks 1, 2, 3 and 5 (week 4 is the Pro Bowl).

### Fantasy, after the regular season: team ratings and odds (replace the calculator)

Once the last regular-season week is final, the scenario calculator and "pick the winners" are hidden and these take their place on the Playoffs tab:

- **Team ratings table** (`teamRatings(from, to)`): points for, against and margin per game; a rating for the regular season, for completed playoff weeks, and overall. Rating = 25% points for per game + 75% (league average + point differential per game). The weights were the commissioner's choice; points for alone predicts slightly better, since points against is outside a team's control.
- **Championship odds, week by week** (seeds 1–4) and **beer mile odds, week by week** (seeds 5–8, chance of finishing 8th). `bracketOdds(four, mode, upto)`: mode `win` = win the semifinal and the final; mode `lose` = lose the semifinal and the losers' final. Columns: after the last regular-season week, after the semifinals, after the first week of the final (nothing changes after the last week). Teams that can't reach the outcome show 0.
- **Model:** the odds use their own rating (`oddsRate()`), not the Team ratings blend: 50% (league average + point differential/g) + 25% points/g + 25% ESPN's projected points for the team's starters in the next week to be played. `update.py` saves each week's starter projections from the last pull before that week's first kickoff (`store['proj']`, `proj` in `data.json`). Each column uses every completed week through that week. Weekly score ~ Normal(rating, pooled SD of weekly scores around each team's average). x beats y over n remaining weeks with lead L: Φ((L + n·gap)/(SD·√(2n))); one week Φ(gap/(SD√2)), two-week total Φ(gap/SD). Exact for 4 teams; American odds format.
- **Live odds in the finals** (`liveFinalOdds()`): a "Live, Wk N" column during the two-week finals, refreshed with each live check. Same odds rating, with the live lineup's projection. Rest of week = rating × share of lineup projection still to play (not started: projection; in progress: projection − points so far). Margin ~ Normal(lead + expected rest, SD·√(left A + left B + 2·weeks after)).
- **Pairings:** take the semifinal pairs from ESPN's schedule for the semifinal week (`semiPairs()`), never from seed arithmetic: ESPN's consolation bracket here is 5v6 / 7v8, not 5v8 / 6v7. Both the bracket display and the odds use it.
- **Headline** (same model): "Playoffs Set; X favored to win at +142", then "A v B Final; X favored to win at −102", then "…, change from +102 odds last week" after the first week of a two-week final, then "X wins {season} {league}". It moves on only when ESPN marks a week final: every matchup decided, or every NFL game in that week official (`statsOfficial`). The two-week final is a single ESPN matchup period (weeks 16 and 17), so its matchups stay UNDECIDED until week 17 ends; the official-games check is what locks week 16 in.
- Uses the league's playoff settings (`semis`, `finals` weeks and 4 playoff teams); a league with 6 playoff teams or one-week finals needs the formula adjusted.

### Improvement planned for next season

Start NFL ratings from something better than zero, such as last season's point differential scaled down or preseason betting win totals, and fade it out as real games come in, so September odds are sensible.

---

## 7. Trades without a sign-in

ESPN's trade history needs a sign-in, so trades are worked out from public data (`scripts/infer_trades.mjs`, tested against 2026: all 11 trades and all 43 player moves matched exactly):

1. Compare each week's rosters (`mRoster` per week) with the previous week's.
2. A player who arrived on a new team is a **pickup** if `mTransactions2` shows that team adding him (waiver or free agent) that week or the week before; otherwise a **trade** (old team = last week's owner, or the team that picked him up that week).
3. A player **dropped** by a team that didn't have him the week before and didn't pick him up was received in a trade and dropped before the next roster.
4. ESPN trades are between two teams, so group each week's moves by team pair.

Limits: trades show up with the next weekly roster; a player traded and moved again within the same week is missed. Backup: a hand-edited trades file in the repository.

---

## 8. Update schedule (`.github/workflows/update.yml`)

Crons are in UTC (Eastern + 5 in winter, + 4 in early season; adjust):

```
*/15 17-23 * * 0    Sunday afternoon games
*/15 0-4  * * 1     Sunday night
*/15 0-4  * * 2     Monday night
*/15 0-4  * * 5     Thursday night
*/15 17-23 * * 6    Saturday games (late season)
*/15 0-4  * * 0     Saturday night
7 */3 * * *         every 3 hours otherwise
```

Two jobs: **update** (pull, rebuild, commit only if changed, build the Pages artifact) and **deploy** (`actions/deploy-pages`), which runs only when something changed, on pushes to `index.html` / `data.json`, or on a manual run. Keep deploy in its own job; in the same job it fails to find the artifact. Use `concurrency` so runs never overlap. GitHub may start scheduled runs 5–20 minutes late; that's why live scores come from the browser instead.

---

## 9. Checks before publishing (`update.py`)

Refuse to write `data.json` if any of these fail:
- the expected number of teams and games in each week, every team in exactly one game;
- each team's starters add up to ESPN's score;
- drafted + waiver + trade points add up to the team total;
- optimal lineup ≥ actual points;
- no fewer trades than before.

A failed check exits non-zero, the workflow stops, nothing is published, and GitHub emails the owner.

---

## 10. Optional: next-season projections (not on the site yet)

A table of each player's projected fantasy points for next season, built and tried in the private preview (December 2026, as a section under Players) and left off the live site for now. If it comes back, it should update itself.

**The model** (code in the separate Projections project: `season_features.py`, `season_projections.py`, `data.py`, `config.py`):
- Two gradient-boosted tree models (scikit-learn `HistGradientBoostingRegressor`): next-season points per game (trained on players who played, weighted by games played) and share of games played (everyone, so injuries and retirements count). Projection = 17 × points per game × share of games.
- Features: this season so far (points, xFP, points over xFP, targets, carries, pass attempts, share of team points, EPA per play with minimum-play rules, games played, last 4 games), last season and two seasons ago (points per game, games, usage), age next Sept 1, NFL seasons played, draft round and pick, team Vegas implied total.
- Settings (both models): learning rate 0.04, up to 500 trees with early stopping, 24 leaves per tree, at least 100 samples per leaf, L2 regularization 1.0, position as a categorical feature, random seed 0.
- 80% points-per-game range from actual ÷ projected ratios in the last 3 seasons projected out of sample, by position and projection level.
- Data: nflverse via `nflreadpy` (weekly player stats, schedules with betting lines, players, `ff_opportunity` for xFP), every season since 2012. League scoring (full PPR, 4-point passing TDs).
- Backtest (targets 2021–2025, projected from late in the season before): average miss 50.5 points vs 60.5 for "this season's pace"; the 80% range held the actual 77% of the time. Not covered: rookies, offseason moves.

**Table:** rank (overall and by position), player, position, NFL team, projected points, projected points per game with the 80% range, projected games, EPA per play (QB per dropback, RB per carry, WR/TE per target), age, years in the league, usage (QB pass attempts + carries per game, others carries + targets), xFP per game, team Vegas implied total. Filters: position, name search, top 50 / 100 / all. A caption names the model, features and data source; the settings and backtest go in the note under the table. The page reads it from its own file (`proj{SEASON}.json`: one row per player), separate from `data.json`.

**Keeping it up to date on its own** (planned):
1. Copy the four model files plus an export script (`projections/export_site.py`: runs the model and writes `proj{SEASON}.json`) into a `projections/` folder in the repo. Treat that copy as the main one, so the model isn't edited in two places.
2. Add a separate job to the workflow, scheduled once a week on Tuesday morning (after Monday Night Football and nflverse's overnight stats update) plus a manual trigger. It installs `nflreadpy`, `scikit-learn`, `pandas` and `pyarrow`, runs the export (about 2–3 minutes, free for a public repo), commits the file only if it changed, and redeploys. Keep it apart from the live-score job so it never slows that down.
3. Checks before committing: at least 300 players, every position present, the top 10 all with projections above 200 points, no blank names or teams. If a check or download fails, keep last week's file.
4. During the offseason the job has nothing new to read, so the table keeps the final regular-season projections until games are played again.

---

## 11. New-season checklist

1. Make the new league **public**; note its **league ID** and the **season** year.
2. Create a new repository (or a new branch/folder) with Pages set to GitHub Actions; install the Claude GitHub App on it.
3. Update everything tied to the old league:
   - `espn_week.js`: `LEAGUE`, `SEASON`, the Week 1 date used to date trades (`weekOf`), and remove the fixed trade list in favor of `scripts/infer_trades.mjs`.
   - `index.html`: the league ID in the live-refresh code, the header ("Weeding Crashers · 2026"), the Home welcome text, the last-place punishment box.
   - `update.py`: the season for nflverse downloads (add `season` to settings), the team/game counts in the checks (`8` teams / `4` games for an 8-team league), and the odds-length check.
4. Start with an empty `store.json` (`{"weeks": {}, "teamMap": {}, ...}` as `update.py` expects) and run the workflow by hand once to pull Week 1.
5. Add the NFL preseason ratings (section 6) before Week 1.
6. Point the scenario calculator's limits at the new league size: paths are listed when 3^(games left) ≤ 3^13, so a 10- or 12-team league gets paths for fewer weeks (earlier with picks).
7. Add the season's Super Bowl site and date to `SB_SITES` in `index.html`.
8. Open the site on a phone and a desktop, in light and dark mode, before sharing the link.

---

## 12. Lessons from building it

- **Round once, at display time.** A value stored as 29.95 and rounded again showed 30.0 instead of 29.9. Likewise 99.9% once displayed as "100%".
- **Test with games in every state:** before, during and after. Live scores first read the final-score field and showed 0.
- **Check counts against something you trust.** The first trade source found 2 of 10 trades; starter totals vs ESPN scores caught most data bugs.
- **Plan for disappearing data.** Players dropped from every roster need a name lookup.
- **Unique IDs and class names.** A header class named `live` leaked onto the "playing" dot and stretched it into an oval.
- **Never show 0% or 100% unless it's settled.** Use <0.1% / >99.9% while a team can still go either way.
- **Save files, then read them back.** A save that ran before the copies finished wrote the previous version.
- **Try new features in a private preview first,** then merge to the live site.
