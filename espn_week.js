// Run in any tab on fantasy.espn.com (no sign-in needed: the league is public). Set WEEK before running, e.g. const WEEK=12;
// Returns one week's league data as JSON (read-only calls only).
(async (WEEK) => {
  const LEAGUE = 733858481, SEASON = 2026;
  const base = `https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/${SEASON}/segments/0/leagues/${LEAGUE}`;
  const get = async (q, hdr) => { const r = await fetch(base + q, { credentials: 'omit', headers: hdr || {} }); if (!r.ok) throw new Error(q + ' ' + r.status); return r.json(); };
  const POS = { 1: 'QB', 2: 'RB', 3: 'WR', 4: 'TE', 5: 'K', 16: 'D/ST' };
  const SLOT = { 0: 'QB', 2: 'RB', 4: 'WR', 6: 'TE', 16: 'D/ST', 17: 'K', 20: 'Bench', 21: 'IR', 23: 'FLEX' };
  const ELIG = { QB: ['QB'], RB: ['RB'], WR: ['WR'], TE: ['TE'], FLEX: ['RB', 'WR', 'TE'], 'D/ST': ['D/ST'], K: ['K'] };
  const NEED = [['QB', 1], ['RB', 2], ['WR', 2], ['TE', 1], ['FLEX', 1], ['D/ST', 1], ['K', 1]];
  const weekOf = d => Math.floor((Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate()) - Date.UTC(SEASON, 8, 8)) / 864e5 / 7) + 1;

  // schedule: the matchups that include this scoring period. A two-week final is one matchup period (16 holds weeks 16 and 17),
  // so pick the matchups by scoring period, falling back to the matchup period.
  const sch = await get('?view=mMatchupScore&scoringPeriodId=' + WEEK);
  const inWeek = g => g.home?.pointsByScoringPeriod?.[WEEK] !== undefined || g.away?.pointsByScoringPeriod?.[WEEK] !== undefined;
  const games = (sch.schedule || []).filter(g => inWeek(g) || g.matchupPeriodId === WEEK);
  // draft + trades
  const dr = await get('?view=mDraftDetail');
  const drafted = new Set((dr.draftDetail?.picks || []).map(p => p.teamId + '|' + p.playerId));
  // rosters
  const ro = await get('?view=mRoster&scoringPeriodId=' + WEEK);
  const ps = await (await fetch(`https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/${SEASON}?view=proTeamSchedules_wl`, { credentials: 'omit' })).json();
  const pro = {}, now = Date.now();
  for (const t of (ps.settings?.proTeams || [])) { const g = (t.proGamesByScoringPeriod || {})[WEEK]?.[0]; pro[t.id] = { abbrev: t.abbrev, g }; }
  const status = tid => { const g = pro[tid]?.g; if (!g) return 'bye'; if (g.statsOfficial || now > g.date + 4.5 * 36e5) return 'done'; return now < g.date ? 'pre' : 'live'; };
  // finality: every matchup decided, or every NFL game in this week official. ESPN leaves a two-week final's matchups UNDECIDED
  // until its second week ends, so the game check is what locks week 16 in.
  const proGames = new Map(Object.values(pro).filter(p => p.g).map(p => [p.g.id, p.g]));
  const final = games.length > 0 && (games.every(g => g.winner && g.winner !== 'UNDECIDED') || (proGames.size >= 8 && [...proGames.values()].every(g => g.statsOfficial)));
  const name = {}, pos = {}, ptsOf = {};
  const teams = {};
  for (const t of ro.teams) {
    const rows = [];
    for (const e of t.roster.entries) {
      const p = e.playerPoolEntry.player; name[p.id] = p.fullName; pos[p.id] = POS[p.defaultPositionId] || '?';
      const s = (p.stats || []).find(x => x.scoringPeriodId === WEEK && x.statSourceId === 0 && x.statSplitTypeId === 1);
      const v = +(s?.appliedTotal || 0); ptsOf[p.id] = Math.max(ptsOf[p.id] ?? -1e9, v);
      const pj = (p.stats || []).find(x => x.scoringPeriodId === WEEK && x.statSourceId === 1);
      rows.push({ id: p.id, slot: SLOT[e.lineupSlotId] ?? String(e.lineupSlotId), pos: pos[p.id], pts: v, gp: (s?.stats?.['210'] || 0) >= 1 ? 1 : 0, st: s?.stats || {}, proj: +(pj?.appliedTotal || 0), pro: p.proTeamId });
    }
    teams[t.id] = rows;
  }
  // Trades: ESPN's trade feed needs a sign-in, so the season's trades are listed here instead.
  // The 2026 trade deadline (Dec 2) has passed, so this list is final: [fromTeam, toTeam, player, playerId].
  const TRADES = [{"date":"2026-09-23T13:05","week":3,"items":[[2,5,"James Cook III",4379399],[5,2,"Saquon Barkley",3929630],[5,2,"Puka Nacua",4426515],[2,5,"George Kittle",3040151],[5,2,"Colston Loveland",4723086]]},{"date":"2026-10-01T14:05","week":4,"items":[[5,6,"Jeremiyah Love",4870808],[6,5,"Davante Adams",16800],[6,5,"Bhayshul Tuten",4882093]]},{"date":"2026-10-16T16:35","week":6,"items":[[1,5,"Rhamondre Stevenson",4569173],[5,1,"Jalen Coker",4695883],[1,5,"Devaughn Vele",4569559]]},{"date":"2026-11-03T12:09","week":9,"items":[[8,2,"Amon-Ra St. Brown",4374302],[8,2,"Braelon Allen",4685247],[2,8,"Josh Jacobs",4047365],[2,8,"Nico Collins",4258173],[2,8,"Ashton Jeanty",4890973]]},{"date":"2026-11-04T00:00","week":9,"items":[[8,5,"Jameson Williams",4426388],[5,8,"Denzel Boston",4832800],[5,8,"Ollie Gordon II",4711533]]},{"date":"2026-11-04T00:00","week":9,"items":[[7,2,"Christian McCaffrey",3117251],[2,7,"Saquon Barkley",3929630],[2,7,"Tee Higgins",4239993]]},{"date":"2026-11-10T08:04","week":10,"items":[[4,1,"Bo Nix",4426338],[1,4,"Patrick Mahomes",3139477],[1,4,"Rams D/ST",-16014],[1,4,"Dalton Kincaid",4385690],[4,1,"CeeDee Lamb",4241389],[1,4,"Zay Flowers",4429615]]},{"date":"2026-11-17T16:25","week":11,"items":[[2,4,"Jadarian Price",4685512],[4,2,"Jaxon Smith-Njigba",4430878],[4,2,"Lamar Jackson",3916387],[2,4,"Jordan Love",4036378],[2,4,"Amon-Ra St. Brown",4374302],[4,2,"Carnell Tate",4871023]]},{"date":"2026-11-18T12:07","week":11,"items":[[8,2,"C.J. Stroud",4432577],[2,8,"Tucker Kraft",4572680],[2,8,"Bryce Young",4685720]]},{"date":"2026-11-18T22:02","week":11,"items":[[5,8,"A.J. Brown",4047646],[5,8,"Jameson Williams",4426388],[8,5,"D'Andre Swift",4259545]]},{"date":"2026-12-02T22:46","week":13,"items":[[5,2,"Davante Adams",16800],[5,2,"Travis Kelce",15847],[2,5,"Carnell Tate",4871023]]}];
  const trades = TRADES.map(t => ({ date: t.date, week: t.week, items: t.items.map(x => x.slice()) }));
  // names for traded players no longer on any roster this week
  const unknown = [...new Set(trades.flatMap(t => t.items.map(x => x[3])).filter(id => !name[id]))];
  if (unknown.length) {
    const r = await fetch(`https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/${SEASON}/players?view=players_wl`, { credentials: 'omit', headers: { 'x-fantasy-filter': JSON.stringify({ filterIds: { value: unknown } }) } });
    const pl = r.ok ? await r.json() : [];
    for (const p of (Array.isArray(pl) ? pl : [])) { name[p.id] = p.fullName; pos[p.id] = pos[p.id] || POS[p.defaultPositionId] || '?'; }
    for (const t of trades) for (const x of t.items) if (/^\d+$/.test(x[2]) && name[x[3]]) x[2] = name[x[3]];
  }
  const arrived = {}; // team|pid -> earliest trade week
  for (const tr of trades) for (const [f, to, , pid] of tr.items) { const k = to + '|' + pid; arrived[k] = Math.min(arrived[k] ?? 99, tr.week); }
  const r2 = x => Math.round(x * 100) / 100;
  const out = { week: WEEK, final, matchups: [], teams: {}, lineups: {}, trades: trades.map(t => ({ date: t.date, week: t.week, items: t.items.map(x => x.slice(0, 3)) })), gains: [] };
  for (const tid in teams) {
    const rows = teams[tid].filter(r => r.slot !== 'IR');
    const st = rows.filter(r => r.slot !== 'Bench');
    const sum = f => st.reduce((a, r) => a + f(r), 0);
    const S = (r, id) => +(r.st[id] || 0);
    const o = {
      pts: r2(sum(r => r.pts)), ptd: sum(r => S(r, 4)), rutd: sum(r => S(r, 25)), rectd: sum(r => S(r, 43)), int: sum(r => S(r, 20)), fum: sum(r => S(r, 72)), rec: sum(r => S(r, 53)),
      dst: r2(sum(r => r.pos === 'D/ST' ? r.pts : 0)), k: r2(sum(r => r.pos === 'K' ? r.pts : 0)), fgm: sum(r => S(r, 83)), fga: sum(r => S(r, 84)), xpm: sum(r => S(r, 86)),
      passyds: Math.round(sum(r => S(r, 3))), rushyds: Math.round(sum(r => S(r, 24))), recyds: Math.round(sum(r => S(r, 42))),
      sacks: sum(r => r.pos === 'D/ST' ? S(r, 99) : 0), defint: sum(r => r.pos === 'D/ST' ? S(r, 95) : 0), pos: {}, acq: { d: 0, w: 0, t: 0 }, starters: [], wstarts: []
    };
    for (const r of st) {
      o.pos[r.pos] = r2((o.pos[r.pos] || 0) + r.pts);
      const k = tid + '|' + r.id; const cls = (arrived[k] !== undefined && arrived[k] <= WEEK) ? 't' : (drafted.has(k) ? 'd' : 'w');
      o.acq[cls] = r2(o.acq[cls] + r.pts);
      if (cls === 'w') o.wstarts.push([name[r.id], r2(r.pts)]);
      if (['QB', 'RB', 'WR', 'TE'].includes(r.pos)) o.starters.push([r.pos, name[r.id]]);
    }
    // best possible lineup
    const pool = rows.slice().sort((a, b) => b.pts - a.pts), used = new Set(); let opt = 0;
    for (const [sl, n] of NEED) { let c = 0; for (const r of pool) { if (c >= n) break; if (used.has(r.id) || !ELIG[sl].includes(r.pos)) continue; used.add(r.id); opt += r.pts; c++; } }
    o.opt = r2(opt);
    const ord = { QB: 0, RB: 1, WR: 2, TE: 3, FLEX: 4, 'D/ST': 5, K: 6, Bench: 7, IR: 8 };
    out.lineups[tid] = teams[tid].slice().sort((a, b) => (ord[a.slot] ?? 9) - (ord[b.slot] ?? 9) || b.pts - a.pts)
      .map(r => [r.slot, name[r.id], r.pos, r2(r.pts), r2(r.proj), status(r.pro), pro[r.pro]?.abbrev || '']);
    out.teams[tid] = o;
  }
  // ESPN totals cover a whole matchup period, so in the two-week final they add both weeks; use the week's own score there
  const sc = (g, side) => { const p = g[side]?.pointsByScoringPeriod || {}; if (Object.keys(p).length > 1) return p[WEEK] ?? 0;
    return final ? (g[side]?.totalPoints ?? 0) : (g[side]?.totalPointsLive ?? out.teams[g[side]?.teamId]?.pts ?? 0); };
  out.matchups = games.map((g, i) => [i + 1, g.home?.teamId, r2(sc(g, 'home')), g.away?.teamId, r2(sc(g, 'away'))]);
  // trade net gain for this week (only trades effective by this week)
  for (const tr of trades) {
    if (tr.week > WEEK) continue;
    const sides = [...new Set(tr.items.flatMap(x => [x[0], x[1]]))];
    for (const m of sides) {
      const R = new Set(tr.items.filter(x => x[1] === m).map(x => x[3])), G = tr.items.filter(x => x[0] === m).map(x => x[3]);
      const rows = (teams[m] || []).filter(r => r.slot !== 'IR'); if (!rows.length) continue;
      const st = rows.filter(r => r.slot !== 'Bench'); const A = st.reduce((a, r) => a + r.pts, 0);
      const rawIn = st.filter(r => R.has(r.id)).reduce((a, r) => a + r.pts, 0);
      let C = st.filter(r => !R.has(r.id)).reduce((a, r) => a + r.pts, 0);
      const vac = st.filter(r => R.has(r.id)).map(r => r.slot).sort((a, b) => (a === 'FLEX') - (b === 'FLEX'));
      const onRos = new Set(rows.map(r => r.id));
      const bench = rows.filter(r => r.slot === 'Bench' && !R.has(r.id)).map(r => ({ pos: r.pos, pts: r.pts }));
      for (const g of G) if (!onRos.has(g)) bench.push({ pos: pos[g] || '?', pts: ptsOf[g] ?? 0 });
      for (const sl of vac) { let bi = -1; bench.forEach((b, i) => { if ((ELIG[sl] || []).includes(b.pos) && (bi < 0 || b.pts > bench[bi].pts)) bi = i; }); if (bi >= 0) { C += bench[bi].pts; bench.splice(bi, 1); } }
      const items = tr.items.filter(x => x[1] === m).map(x => { const r = st.find(y => y.id === x[3]); return [x[2], r ? 1 : 0, r ? r2(r.pts) : 0]; });
      out.gains.push([tr.date, m, r2(A - C), r2(rawIn), items]);
    }
  }
  // ESPN's simulated playoff chances per team (0-1)
  try { const stn = await get('?view=mStandings'); out.odds = Object.fromEntries((stn.teams || []).map(t => [t.id, t.currentSimulationResults?.playoffPct ?? null])); } catch (e) { out.odds = null; }
  // NFL clinch flags from ESPN (x playoffs, y division, z bye, * top seed, e eliminated) and current seeds
  try {
    const ns = await (await fetch(`https://site.api.espn.com/apis/v2/sports/football/nfl/standings?season=${SEASON}`, { credentials: 'omit' })).json();
    out.nflStatus = {};
    for (const c of ns.children || []) for (const e of c.standings?.entries || []) {
      const st = Object.fromEntries((e.stats || []).map(s => [s.name, s.displayValue ?? s.value]));
      out.nflStatus[e.team.abbreviation] = [st.clincher || '', +st.playoffSeed || null];
    }
  } catch (e) { out.nflStatus = null; }
  // whole season's matchups (for the playoff scenario calculator): [week, homeTeamId, awayTeamId]
  out.schedule = (sch.schedule || []).filter(g => g.home?.teamId && g.away?.teamId).map(g => [g.matchupPeriodId, g.home.teamId, g.away.teamId]);
  // full rosters for this week (ownership stints and trade averages)
  out.roster = {};
  for (const tid in teams) out.roster[tid] = teams[tid].map(r => [name[r.id], r.pos, r.slot, r2(r.pts), r.gp, +(r.st[4] || 0), +(r.st[25] || 0), +(r.st[43] || 0), pro[r.pro]?.abbrev || '']);
  // season-to-date fantasy points, league scoring: top 80 players (incl. free agents)
  try {
    const pf = { players: { filterStatsForTopScoringPeriodIds: { value: 2, additionalValue: ['00' + SEASON] }, sortAppliedStatTotal: { sortAsc: false, sortPriority: 1, value: '00' + SEASON }, limit: 80, offset: 0 } };
    const kp = await get('?view=kona_player_info', { 'x-fantasy-filter': JSON.stringify(pf) });
    out.players = (kp.players || []).map(e => { const p = e.player; const s = (p.stats || []).find(x => x.statSourceId === 0 && x.statSplitTypeId === 0 && x.seasonId === SEASON) || { stats: {} };
      return [p.fullName, POS[p.defaultPositionId] || '?', pro[p.proTeamId]?.abbrev || '', e.onTeamId || 0, r2(+(s.appliedTotal || 0)), +(s.stats[4] || 0), +(s.stats[25] || 0), +(s.stats[43] || 0)]; });
  } catch (e) { out.players = null; }
  // players on injured reserve (ESPN status), for red names on the site
  try {
    const irf = { players: { limit: 1500, offset: 0, sortPercOwned: { sortPriority: 1, sortAsc: false } } };
    const kp2 = await get('?view=kona_player_info', { 'x-fantasy-filter': JSON.stringify(irf) });
    const all = kp2.players || [];
    out.ir = all.length >= 300 ? all.filter(e => e.player.injuryStatus === 'INJURY_RESERVE').map(e => e.player.fullName) : null;
  } catch (e) { out.ir = null; }
  return JSON.stringify(out);
})(WEEK);
