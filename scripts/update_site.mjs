// Runs one tracker update on GitHub's servers (Node 20+):
// picks the week(s) to pull, runs espn_week.js against ESPN (public league, no sign-in),
// then runs update.py. Exits non-zero if anything fails, so nothing gets published.
import fs from 'node:fs';
import { execFileSync } from 'node:child_process';

const store = JSON.parse(fs.readFileSync('store.json', 'utf8'));
const finals = Object.entries(store.weeks).filter(([, w]) => w.final).map(([k]) => +k);
const F = finals.length ? Math.max(...finals) : 0;
const src = fs.readFileSync('espn_week.js', 'utf8');

async function pull(WEEK) {
  // espn_week.js is written for a browser tab; Node 20 has the same fetch, so it runs as is.
  const res = await eval(src);
  const file = `week${WEEK}.json`;
  fs.writeFileSync(file, res);
  return { file, final: JSON.parse(res).final };
}

const files = [];
if (F + 1 <= 17) {
  const a = await pull(F + 1);
  files.push(a.file);
  if (a.final && F + 2 <= 17) files.push((await pull(F + 2)).file);
}
console.log('Pulled', files.join(', ') || 'nothing (season over)');
execFileSync('python3', ['update.py', ...files], { stdio: 'inherit' });
