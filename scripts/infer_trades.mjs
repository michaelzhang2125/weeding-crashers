// Works out trades from public ESPN data, no sign-in needed (tested 2026-12-08: matched all 11 trades
// and 43 player moves of the 2026 season exactly). Planned replacement for the fixed trade list next season.
//
// Rules:
// 1. A player on team B this week who wasn't on B last week moved to B.
// 2. If the public transaction log shows B picking him up (waiver / free agent) this week or last, it's a pickup.
//    Otherwise it's a trade; the old team is last week's owner (or the team that picked him up that week).
// 3. A player dropped by a team that didn't have him the week before (and didn't pick him up) was received in a trade
//    and dropped before the next weekly roster.
// 4. ESPN trades are between two teams, so each week's moves are grouped by team pair.
//
// Usage: node scripts/infer_trades.mjs <leagueId> <season> <lastWeek>   → prints JSON [{week, items:[[from, to, name, playerId]]}]
const [LEAGUE, SEASON, LAST] = process.argv.slice(2).map(Number);
const base = `https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/${SEASON}/segments/0/leagues/${LEAGUE}`;
const get = async q => { const r = await fetch(base + q); if (!r.ok) throw new Error(q + ' ' + r.status); return r.json(); };

const own = {}, names = {}, adds = [], drops = [];
for (let w = 1; w <= LAST; w++) {
  const ro = await get('?view=mRoster&scoringPeriodId=' + w); own[w] = {};
  for (const t of ro.teams) for (const e of t.roster.entries) { own[w][e.playerId] = t.id; names[e.playerId] = e.playerPoolEntry.player.fullName; }
  const tx = (await get('?view=mTransactions2&scoringPeriodId=' + w)).transactions || [];
  for (const t of tx) if ((t.type === 'WAIVER' || t.type === 'FREEAGENT') && t.status === 'EXECUTED')
    for (const i of t.items || []) {
      if (i.type === 'ADD') adds.push([i.playerId, i.toTeamId, w]);
      if (i.type === 'DROP') drops.push([i.playerId, i.fromTeamId, w]);
    }
}
const pickedUp = (pid, team, w) => adds.some(([p, t, at]) => p === pid && t === team && at >= w - 1 && at <= w);
const moves = [];
for (let w = 2; w <= LAST; w++) for (const [p, to] of Object.entries(own[w])) {
  const pid = +p, prev = own[w - 1][p] || 0;
  if (prev === to || pickedUp(pid, to, w)) continue;
  let from = prev;
  if (!from) { const a = adds.find(([q, t, at]) => q === pid && t !== to && at >= w - 1 && at <= w); from = a ? a[1] : 0; }
  moves.push([w, from, to, pid]);
}
for (const [pid, T, p] of drops) {
  if (p < 2) continue;
  const prev = own[p - 1][pid] || 0, after = own[p]?.[pid] || 0;
  if (prev && prev !== T && after !== T && !pickedUp(pid, T, p) && !moves.some(m => m[3] === pid && m[2] === T)) moves.push([p, prev, T, pid]);
}
const trades = [];
for (let w = 2; w <= LAST; w++) {
  const by = {};
  for (const m of moves.filter(m => m[0] === w)) (by[[m[1], m[2]].sort((a, b) => a - b).join('-')] ??= []).push(m);
  for (const g of Object.values(by)) trades.push({ week: w, items: g.map(([, f, t, pid]) => [f, t, names[pid] || String(pid), pid]) });
}
console.log(JSON.stringify(trades));
