"""Weeding Crashers tracker: merge ESPN week pulls into store.json and build the site's data.json.

Usage:  python update.py week12.json [week13.json ...]   (files from espn_week.js)
        python update.py                                  (rebuild data.json from store.json only)
Exit code 0 = data.json written and safe to publish. Any other exit = do NOT publish.
"""
import json, sys, re, io, os, datetime, urllib.request
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
STORE, OUT = os.path.join(HERE, 'store.json'), os.path.join(HERE, 'data.json')
STATS = ['pts', 'ptd', 'rutd', 'rectd', 'int', 'fum', 'rec', 'dst', 'k', 'fgm', 'fga', 'xpm',
         'passyds', 'rushyds', 'recyds', 'sacks', 'defint']


def fail(msg):
    print('CHECK FAILED:', msg)
    sys.exit(2)


def validate(wk, n_teams=8):
    w = wk['week']
    if len(wk['teams']) != n_teams: fail(f'week {w}: {len(wk["teams"])} teams, expected {n_teams}')
    if len(wk['matchups']) != n_teams // 2: fail(f'week {w}: {len(wk["matchups"])} matchups')
    seen = set()
    for _, a, pa, b, pb in wk['matchups']:
        for tid, p in ((a, pa), (b, pb)):
            t = wk['teams'].get(str(tid))
            if t is None: fail(f'week {w}: team {tid} missing')
            if abs(t['pts'] - p) > 0.05: fail(f'week {w}: team {tid} starters sum {t["pts"]} != ESPN score {p}')
            s = t['acq']['d'] + t['acq']['w'] + t['acq']['t']
            if abs(s - t['pts']) > 0.05: fail(f'week {w}: team {tid} acquisition split {s} != {t["pts"]}')
            if t['opt'] + 0.05 < t['pts']: fail(f'week {w}: team {tid} best lineup below actual')
            seen.add(tid)
    if len(seen) != n_teams: fail(f'week {w}: matchups cover {len(seen)} teams')


def snaps(store):
    """Offensive snaps of fantasy starters by position (nflverse). Keeps old values if download fails."""
    url = f'https://github.com/nflverse/nflverse-data/releases/download/snap_counts/snap_counts_{store["season"]}.csv'
    try:
        import csv
        txt = urllib.request.urlopen(url, timeout=60).read().decode('utf-8')
        norm = lambda s: re.sub(r'[^a-z]', '', re.sub(r'\b(jr|sr|ii|iii|iv|v)\b\.?', '', str(s).lower()))
        sn = {}
        for r in csv.DictReader(io.StringIO(txt)):
            k = (int(r['week']), norm(r['player']))
            sn[k] = max(sn.get(k, 0), int(float(r['offense_snaps'] or 0)))
        out = []
        for w, wk in store['weeks'].items():
            for tid, t in wk['teams'].items():
                tot = defaultdict(int)
                for pos, name in t['starters']: tot[pos] += sn.get((int(w), norm(name)), 0)
                for pos, v in tot.items(): out.append([int(w), store['teamMap'][tid], pos, v])
        if out: store['snaps'] = out
        print('snaps: updated', len(out), 'rows')
    except Exception as e:
        print('snaps: kept previous values (', e, ')')



def redzone(store):
    """Exact red-zone opportunities from nflverse play-by-play (inside the 10 and inside the 20).
    Keeps the previous values if a download fails."""
    try:
        import csv, gzip
        base = 'https://github.com/nflverse/nflverse-data/releases/download'
        norm = lambda s: re.sub(r'[^a-z]', '', re.sub(r'\b(jr|sr|ii|iii|iv|v)\b\.?', '', str(s).lower()))
        pl = {}
        for r in csv.DictReader(io.StringIO(urllib.request.urlopen(f'{base}/players/players.csv', timeout=120).read().decode('utf-8'))):
            pl[r['gsis_id']] = (r['display_name'], r['position'])
        raw = gzip.decompress(urllib.request.urlopen(f'{base}/pbp/play_by_play_{store["season"]}.csv.gz', timeout=180).read()).decode('utf-8')
        # per (week, pid): [c10,t10,td10,c20,t20,td20,pa10,ptd10,pa20,ptd20], plus player's NFL team
        wk = defaultdict(lambda: [0] * 10); team = {}
        f = lambda x: float(x) if x not in ('', 'NA', None) else 0.0
        for r in csv.DictReader(io.StringIO(raw)):
            if r.get('season_type') != 'REG' or r.get('play_type') not in ('pass', 'run') or f(r.get('two_point_attempt')) == 1: continue
            if r.get('yardline_100') in ('', 'NA'): continue
            yl = f(r['yardline_100'])
            if yl > 20: continue
            w = int(r['week']); zones = (0, 3) if yl <= 10 else (3,)
            rush, pas = f(r.get('rush_attempt')) == 1, f(r.get('pass_attempt')) == 1 and f(r.get('sack')) == 0
            rp, rc, qb = r.get('rusher_player_id'), r.get('receiver_player_id'), r.get('passer_player_id')
            for z in zones:
                if rush and rp not in ('', 'NA'):
                    a = wk[(w, rp)]; a[z] += 1; a[z + 2] += int(f(r.get('rush_touchdown')) == 1); team[rp] = r['posteam']
                if pas and rc not in ('', 'NA'):
                    a = wk[(w, rc)]; a[z + 1] += 1; a[z + 2] += int(f(r.get('pass_touchdown')) == 1); team[rc] = r['posteam']
                if pas and qb not in ('', 'NA'):
                    a = wk[(w, qb)]; o = 6 if z == 0 else 8; a[o] += 1; a[o + 1] += int(f(r.get('pass_touchdown')) == 1); team[qb] = r['posteam']
        # season totals by player (QB/RB/WR/TE)
        tot = defaultdict(lambda: [0] * 10)
        for (w, pid), a in wk.items():
            for i, v in enumerate(a): tot[pid][i] += v
        owner = {}
        lw = store.get('live') or {}
        for tid, rows in (lw.get('lineups') or {}).items():
            for row in rows: owner[norm(row[1])] = store['teamMap'][str(tid)]
        players = []
        for pid, a in tot.items():
            name, pos = pl.get(pid, (pid, ''))
            pos = 'RB' if pos == 'FB' else pos
            if pos not in ('QB', 'RB', 'WR', 'TE') or not any(a[:6]) and not a[6] and not a[8]: continue
            players.append([name, pos, team.get(pid, ''), owner.get(norm(name), '')] + a)
        # manager totals: each week's fantasy starters
        byname = defaultdict(dict)
        for (w, pid), a in wk.items(): byname[w][norm(pl.get(pid, (pid,))[0])] = a
        weekly = []
        for w, wkd in store['weeks'].items():
            if not wkd.get('final'): continue
            for tid, t in wkd['teams'].items():
                s = defaultdict(lambda: [0] * 10)
                for pos, name in t['starters']:
                    for i, v in enumerate(byname[int(w)].get(norm(name), [0] * 10)): s[pos][i] += v
                for pos, v in s.items(): weekly.append([int(w), store['teamMap'][tid], pos] + v)
        pw = [[w, norm(pl.get(pid, (pid,))[0])] + list(a) for (w, pid), a in wk.items()]
        store['rz'] = {'players': players, 'weekly': weekly, 'pw': pw,
                       'through': max((w for w, _ in wk), default=0)}
        print('redzone: updated', len(players), 'players')
    except Exception as e:
        print('redzone: kept previous values (', e, ')')

def roster_weeks(store):
    """week -> tid -> rows [name, pos, slot, pts, gp, ptd, rutd, rectd, nfl] for completed weeks that have rosters."""
    return {int(w): wk['roster'] for w, wk in store['weeks'].items() if wk.get('final') and wk.get('roster')}


ELIG = {'QB': {'QB'}, 'RB': {'RB'}, 'WR': {'WR'}, 'TE': {'TE'}, 'FLEX': {'RB', 'WR', 'TE'}, 'D/ST': {'D/ST'}, 'K': {'K'}}


def swings(store):
    """Per (week, team id, player): share of a win he swung, and share of a loss his benched alternative would have avoided.
    Wins swung: in a win, a starter whose points minus his replacement's exceed the winning margin decided the game
    (replacement = best bench player who could fill the slot, else a typical bench score at that position).
    Every starter who decided a win gets 1.
    Losses on the bench: in a loss, a starter outscored by a bench player who could have filled his slot,
    by more than the losing margin. Every such starter gets 1."""
    weeks = {w: wk for w, wk in store['weeks'].items() if wk.get('final') and wk.get('roster')}
    bench = defaultdict(list)
    for wk in weeks.values():
        for rows in wk['roster'].values():
            for r in rows:
                if r[2] == 'Bench' and r[4]: bench[r[1]].append(r[3])
    repl = {p: sorted(v)[len(v) // 2] for p, v in bench.items() if v}
    won, cost = defaultdict(float), defaultdict(float)
    for w, wk in weeks.items():
        for _, h, hs, a, as_ in wk['matchups']:
            for tid, me, opp in ((str(h), hs, as_), (str(a), as_, hs)):
                rows = wk['roster'].get(tid, [])
                bn = [r for r in rows if r[2] == 'Bench']
                starters = [r for r in rows if r[2] not in ('Bench', 'IR')]
                if me > opp:
                    hit = []
                    for r in starters:
                        el = ELIG.get(r[2], set())
                        alts = [b[3] for b in bn if b[1] in el]
                        alt = max(alts) if alts else max((repl.get(p, 0) for p in el), default=0)
                        if r[3] - alt > me - opp: hit.append(r[0])
                    for n in hit: won[(int(w), tid, n)] += 1
                elif me < opp:
                    hit = []
                    for r in starters:
                        alts = [b[3] for b in bn if b[1] in ELIG.get(r[2], set())]
                        if alts and max(alts) - r[3] > opp - me: hit.append(r[0])
                    for n in hit: cost[(int(w), tid, n)] += 1
    return won, cost


def stints(store):
    """Each player's ownership stints (consecutive completed weeks on one fantasy roster) with per-game averages."""
    RW = roster_weeks(store)
    if not RW: return None
    SW, SC = swings(store)
    norm = lambda s: re.sub(r'[^a-z]', '', re.sub(r'\b(jr|sr|ii|iii|iv|v)\b\.?', '', str(s).lower()))
    rzc = {(r[0], r[1]): r[2:12] for r in (store.get('rz') or {}).get('pw', []) if len(r) >= 12}
    rzw = (store.get('rz') or {}).get('through', 0)
    weeks = sorted(RW); last = weeks[-1]
    seen = defaultdict(dict)  # name -> week -> (tid, row)
    for w in weeks:
        for tid, rows in RW[w].items():
            for r in rows: seen[r[0]][w] = (tid, r)
    out = []
    for name, byw in seen.items():
        ws = sorted(byw); i = 0
        while i < len(ws):
            tid = byw[ws[i]][0]; j = i
            while j + 1 < len(ws) and ws[j + 1] == ws[j] + 1 and byw[ws[j + 1]][0] == tid: j += 1
            span = ws[i:j + 1]; rows = [byw[w][1] for w in span]
            g = sum(r[4] for r in rows); pts = sum(r[3] for r in rows if r[4]); pos = rows[-1][1]
            starts = sum(1 for r in rows if r[2] not in ('Bench', 'IR'))
            skill = pos in ('QB', 'RB', 'WR', 'TE')
            zc = [sum(rzc.get((w, norm(name)), [0] * 10)[i] for w in span) for i in range(10)]
            o10 = zc[0] + zc[1] + zc[6] if skill else None
            o20 = zc[3] + zc[4] + zc[8] if skill else None
            out.append([name, pos, rows[-1][8], store['teamMap'][str(tid)], span[0], span[-1], g, starts,
                        round(pts / g, 2) if g else 0, round(pts, 2), o20, o10,
                        sum(r[6] for r in rows), sum(r[7] for r in rows), sum(r[5] for r in rows), int(span[-1] == last),
                        zc if skill else None,
                        int(sum(SW.get((w, str(tid), name), 0) for w in span)),
                        int(sum(SC.get((w, str(tid), name), 0) for w in span))])
            i = j + 1
    out.sort(key=lambda r: -r[8])
    return {'rows': out, 'through': last, 'rzThrough': rzw}


def trade_avgs(store, trades):
    """Per traded player: average points per start with the old team before the trade and with the new team after."""
    RW = roster_weeks(store)
    res = {}
    for n, tr in enumerate(trades, 1):
        for f, to, name in [x[:3] for x in tr['items']]:
            def avg(tid, cond):
                pts = [r[3] for w, teams in RW.items() if cond(w) for r in teams.get(str(tid), []) if r[0] == name and r[2] not in ('Bench', 'IR')]
                return [round(sum(pts) / len(pts), 2) if pts else 0, len(pts)]
            res[(n, name)] = avg(f, lambda w: w < tr['week']) + avg(to, lambda w: w >= tr['week'])
    return res


ESPN_ABBR = {'LA': 'LAR', 'WAS': 'WSH'}  # nflverse → ESPN team abbreviations


def nfl(store):
    """NFL regular season from nflverse (schedule, scores, betting spreads, divisions). Keeps the old copy if a download fails."""
    season = store['settings'].get('season', 2026) if isinstance(store.get('settings'), dict) else 2026
    def csv_rows(name):
        local = os.environ.get('NFLDATA_DIR')
        if local:
            text = open(os.path.join(local, name), encoding='utf-8').read()
        else:
            url = f'https://raw.githubusercontent.com/nflverse/nfldata/master/data/{name}'
            text = urllib.request.urlopen(url, timeout=60).read().decode('utf-8')
        import csv
        return list(csv.DictReader(io.StringIO(text)))
    try:
        ab = lambda t: ESPN_ABBR.get(t, t)
        st = [r for r in csv_rows('standings.csv') if r['season'] == str(season)]
        if len(st) != 32:  # standings for a new season appear once it starts; fall back to the latest season's divisions
            latest = max(int(r['season']) for r in csv_rows('standings.csv'))
            st = [r for r in csv_rows('standings.csv') if r['season'] == str(latest)]
        teams = sorted([[ab(r['team']), r['conf'], r['division'].split(' ', 1)[1]] for r in st])
        games, post = [], []
        for r in csv_rows('games.csv'):
            if r['season'] != str(season): continue
            num = lambda k: float(r[k]) if r.get(k) not in (None, '', 'NA') else None
            if r['game_type'] != 'REG':   # playoffs: weeks 19-22, type WC / DIV / CON / SB
                post.append([int(r['week']), r['game_type'], ab(r['away_team']), ab(r['home_team']), num('away_score'), num('home_score'),
                             num('spread_line'), num('total_line'), r['gameday'], r['gametime'], num('away_moneyline'), num('home_moneyline'),
                             1 if r.get('location') == 'Neutral' else 0, 1 if r.get('overtime') == '1' else 0, r.get('espn') or None,
                             r.get('stadium') or None])
                continue
            games.append([int(r['week']), ab(r['away_team']), ab(r['home_team']), num('away_score'), num('home_score'),
                          num('spread_line'), num('total_line'),
                          # scoreboard extras: date, kickoff (US Eastern), pregame moneylines, neutral site, overtime, ESPN game id
                          r['gameday'], r['gametime'], num('away_moneyline'), num('home_moneyline'),
                          1 if r.get('location') == 'Neutral' else 0, 1 if r.get('overtime') == '1' else 0, r.get('espn') or None])
        if len(teams) == 32 and len(games) >= 256:
            store['nfl'] = {'teams': teams, 'games': games, 'post': post, 'pulled': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='minutes')}
    except Exception as e:
        print('NFL data not refreshed:', e)
    # ESPN's clinch marks and seeds. espn_week.js also reads these, but it stops running when the fantasy season ends,
    # so read them here too to keep seeds current through Week 18 and the playoffs. Keeps the old copy on failure.
    try:
        req = urllib.request.Request(f'https://site.api.espn.com/apis/v2/sports/football/nfl/standings?season={season}',
                                     headers={'User-Agent': 'Mozilla/5.0'})
        ns = json.loads(urllib.request.urlopen(req, timeout=30).read().decode('utf-8'))
        status, logos = {}, {}
        for c in ns.get('children') or []:
            for e in (c.get('standings') or {}).get('entries') or []:
                st = {s.get('name'): s.get('displayValue', s.get('value')) for s in e.get('stats') or []}
                seed = st.get('playoffSeed')
                try: seed = int(float(seed)) or None
                except (TypeError, ValueError): seed = None
                status[e['team']['abbreviation']] = [st.get('clincher') or '', seed]
                lg = (e['team'].get('logos') or [{}])[0].get('href')
                if lg: logos[e['team']['abbreviation']] = lg
        if len(status) == 32: store['nflStatus'] = status
        if len(logos) >= 30: store['nflLogos'] = logos
    except Exception as e:
        print('ESPN NFL standings not refreshed:', e)


def players_table(store):
    """Season leaders by fantasy points (ESPN, league scoring) joined to red-zone opportunities (QB pass attempts included)."""
    P = store.get('players')
    if not P: return None
    norm = lambda s: re.sub(r'[^a-z]', '', re.sub(r'\b(jr|sr|ii|iii|iv|v)\b\.?', '', str(s).lower()))
    rz = {norm(r[0]): r[4:] for r in (store.get('rz') or {}).get('players', [])}
    out = []
    for name, pos, nfl, tid, pts, ptd, rutd, rectd in P['rows']:
        z = rz.get(norm(name)); skill = pos in ('QB', 'RB', 'WR', 'TE')
        o20 = (z[3] + z[4] + z[8]) if z else 0
        o10 = (z[0] + z[1] + z[6]) if z else 0
        out.append([name, pos, nfl, store['teamMap'].get(str(tid), ''), pts,
                    o20 if skill else None, o10 if skill else None, rutd, rectd, ptd])
    return {'rows': out, 'pulled': P['pulled'], 'rzThrough': (store.get('rz') or {}).get('through')}


def build(store):
    M = store['teamMap']
    finals = sorted(int(w) for w, wk in store['weeks'].items() if wk['final'])
    games, optimal, acq, pos, starts_w = [], [], [], [], defaultdict(lambda: [0, 0.0])
    gain_wm = defaultdict(float)
    for w in finals:
        wk = store['weeks'][str(w)]
        for g in wk['gains']: gain_wm[(w, M[str(g[1])])] += g[2]
        for mu, a, pa, b, pb in wk['matchups']:
            for tid in (a, b):
                t, m = wk['teams'][str(tid)], M[str(tid)]
                games.append({'w': w, 'mu': mu, 'm': m, **{k: t[k] for k in STATS}})
                optimal.append([w, m, t['opt']])
                for p, v in t['pos'].items(): pos.append([w, m, p, v])
                for name, v in t['wstarts']:
                    starts_w[(m, name)][0] += 1; starts_w[(m, name)][1] += v
        for tid, t in wk['teams'].items():
            m = M[tid]
            acq.append([w, m, t['acq']['d'], t['acq']['w'], t['acq']['t'], round(gain_wm[(w, m)], 2)])
    # trades: numbered by date
    trades = sorted(store['trades'], key=lambda t: t['date'])
    tsides, titems = [], []
    TA = trade_avgs(store, trades)
    for n, tr in enumerate(trades, 1):
        sides = sorted({x for f, to, _ in tr['items'] for x in (f, to)})
        agg = defaultdict(lambda: [0.0, 0.0, 0])  # tid -> gain, rawIn, weeks
        item = defaultdict(lambda: [0, 0.0])      # (to, name) -> starts, pts
        for w in finals:
            if w < tr['week']: continue
            for g in store['weeks'][str(w)]['gains']:
                if g[0] != tr['date']: continue
                a = agg[g[1]]; a[0] += g[2]; a[1] += g[3]; a[2] += 1
                for name, started, p in g[4]:
                    it = item[(g[1], name)]; it[0] += started; it[1] += p
        nweeks = len([w for w in finals if w >= tr['week']])
        for tid in sides:
            got = [x[2] for x in tr['items'] if x[1] == tid]; gave = [x[2] for x in tr['items'] if x[0] == tid]
            a = agg[tid]
            tsides.append({'n': n, 'date': tr['date'][:10], 'week': tr['week'], 'm': M[str(tid)], 'got': ', '.join(got),
                           'gave': ', '.join(gave), 'rawIn': round(a[1], 2), 'gain': round(a[0], 2), 'weeks': nweeks})
        for f, to, name in tr['items']:
            s, p = item[(to, name)]
            av = TA.get((n, name), [0, 0, 0, 0])
            titems.append([n, name, M[str(f)], M[str(to)], s, round(p, 2)] + av)
    pickups = sorted([[m, name, s, round(p, 2)] for (m, name), (s, p) in starts_w.items() if round(p, 2) != 0],
                     key=lambda x: -x[3])
    live, live_games = None, []
    lw = store.get('live')
    if lw and int(lw['week']) not in finals:
        # in-progress week: stats and points so far (W/L, bench, trades wait until the week is final)
        for mu, a, pa, b, pb in lw['matchups']:
            for tid, p in ((a, pa), (b, pb)):
                t = (lw.get('teams') or {}).get(str(tid))
                if t: live_games.append({'w': int(lw['week']), 'mu': mu, 'm': M[str(tid)], **{k: t[k] for k in STATS}, 'pts': p})
        live = {'week': lw['week'], 'games': [[M[str(a)], pa, M[str(b)], pb] for _, a, pa, b, pb in lw['matchups']],
                'pulled': lw.get('pulled'), 'lineups': {M[str(t)]: rows for t, rows in (lw.get('lineups') or {}).items()}}
    managers = [{'m': M[t], 'team': store['teams'][t]} for t in store['teams']]
    return {'league': store['league'], 'season': store['season'], 'updated': datetime.date.today().isoformat(),
            'throughWeek': finals[-1] if finals else 0, 'settings': store['settings'], 'managers': managers, 'tids': store['teamMap'], 'nfl': dict(store['nfl'], status=store.get('nflStatus'), logos=store.get('nflLogos')) if store.get('nfl') else None, 'odds': {M[str(k)]: v for k, v in (store.get('odds') or {}).get('pct', {}).items()} or None, 'sched': [[w, M[str(h)], M[str(a)]] for w, h, a in store['schedule']] if store.get('schedule') else None,
            'games': games, 'optimal': optimal, 'acq': acq, 'pos': pos, 'trades': tsides, 'tradeItems': titems,
            'pickups': pickups, 'snaps': store.get('snaps', []), 'rz': store.get('rz'), 'players': players_table(store), 'stints': stints(store), 'ir': (store.get('ir') or {}).get('names', []), 'live': live, 'liveGames': live_games, 'proj': store.get('proj', {}),
            'snapSource': 'nflverse snap counts (Pro Football Reference), offensive snaps'}


def main():
    store = json.load(open(STORE))
    for path in [a for a in sys.argv[1:] if not a.startswith("--")]:
        wk = json.load(open(path))
        w = int(wk['week'])
        if wk['final']:
            validate(wk)
            wk['pulled'] = datetime.datetime.now().isoformat(timespec='minutes')
            old_roster = (store['weeks'].get(str(w)) or {}).get('roster')
            store['weeks'][str(w)] = {k: wk[k] for k in ('week', 'final', 'matchups', 'teams', 'gains', 'pulled')}
            if wk.get('roster') or old_roster: store['weeks'][str(w)]['roster'] = wk.get('roster') or old_roster
            print(f'week {w}: final, merged')
        else:
            if len(wk['matchups']) != 4: fail(f'live week {w}: {len(wk["matchups"])} matchups')
            store['live'] = {'week': w, 'matchups': wk['matchups'], 'lineups': wk.get('lineups', {}), 'teams': wk.get('teams', {}),
                             'pulled': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='minutes')}
            # ESPN's projected points for each team's starters this week, kept from before kickoff (for the playoff odds)
            lu = wk.get('lineups', {}) or {}
            tot = {store['teamMap'][str(t)]: round(sum(r[4] for r in rows if r[0] not in ('Bench', 'IR')), 2) for t, rows in lu.items() if str(t) in store['teamMap']}
            started = any(r[5] != 'pre' for rows in lu.values() for r in rows if r[0] not in ('Bench', 'IR'))
            proj = store.setdefault('proj', {})
            if len(tot) == len(store['teamMap']) and (str(w) not in proj or not started): proj[str(w)] = tot
            print(f'week {w}: in progress, live scores updated')
        if isinstance(wk.get('players'), list) and len(wk['players']) >= 50:
            store['players'] = {'rows': wk['players'], 'pulled': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='minutes')}
        if isinstance(wk.get('ir'), list):
            store['ir'] = {'names': wk['ir'], 'pulled': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='minutes')}
        if isinstance(wk.get('schedule'), list) and len(wk['schedule']) >= 4:
            store['schedule'] = wk['schedule']
        if isinstance(wk.get('nflStatus'), dict) and len(wk['nflStatus']) == 32:
            store['nflStatus'] = wk['nflStatus']
        if isinstance(wk.get('odds'), dict) and len(wk['odds']) == 8:
            store['odds'] = {'pct': wk['odds'], 'pulled': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='minutes')}
        if wk.get('trades'):
            if len(wk['trades']) < len(store['trades']): fail('ESPN returned fewer trades than before')
            old = {t['date']: t for t in store['trades']}
            for t in wk['trades']:   # keep known names if ESPN only gave an id
                o = old.get(t['date'])
                for i, x in enumerate(t['items']):
                    if re.fullmatch(r'\d+', str(x[2])) and o and i < len(o['items']): x[2] = o['items'][i][2]
            store['trades'] = wk['trades']
    if sys.argv[1:] or '--redzone' in sys.argv: snaps(store); redzone(store)
    nfl(store)
    data = build(store)
    # final sanity: every final week has 8 games
    per = defaultdict(int)
    for g in data['games']: per[g['w']] += 1
    if any(v != 8 for v in per.values()): fail(f'games per week: {dict(per)}')
    json.dump(store, open(STORE, 'w'), separators=(',', ':'))
    json.dump(data, open(OUT, 'w'), separators=(',', ':'))
    print(f'OK: data.json written through week {data["throughWeek"]}' + (f', live week {data["live"]["week"]}' if data['live'] else ''))


if __name__ == '__main__':
    main()
