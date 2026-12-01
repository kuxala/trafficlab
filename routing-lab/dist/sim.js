// Evening-peak mesoscopic sim for the browser. Runs in a Web Worker.
// Physics: each road has storage (length × lanes / 7.5 m) and a discharge limit at its end
// (≈1,800 cars/h/lane). A car can only leave a road when the next road has space, so queues
// back up across junctions. Cars stuck >300 s at a road end jump ahead (SUMO-style teleport, counted).
// Routing: one next-hop tree per destination zone and strategy, rebuilt from live conditions on a
// 90 s cycle, so every car follows current navigation without per-car route searches.

const DT = 2;                 // seconds per step
const REFRESH_S = 90;         // full routing-tree refresh cycle
const LANE_FLOW = 0.5;        // cars/s/lane at a road end (≈1,800/h)
const STUCK_S = 300;          // teleport threshold, as in SUMO's time-to-teleport
const GRAVITY_KM = 4;         // destination choice decay
const MIN_TRIP_KM = 0.9;

let E, NE, pred, len, cap, rate, vfree, isRes, destZone, zones, NZ;
let blocked = new Set(), cfg, t = 0, trips, arms, sample = 1, treesPerStep = 1;
let heapKey, heapVal, heapSize = 0, dist;

/* ───────── setup ───────── */

function init(edges, zoneData) {
  E = edges; NE = E.length;
  len = new Float32Array(NE); cap = new Float32Array(NE); rate = new Float32Array(NE);
  vfree = new Float32Array(NE); isRes = new Uint8Array(NE);
  const predLists = Array.from({ length: NE }, () => []);
  E.forEach((e, i) => {
    len[i] = Math.max(1, e.length);
    cap[i] = Math.max(3, e.length * e.lanes / 7.5);
    rate[i] = e.lanes * LANE_FLOW * (/trunk/.test(e.kind) ? 1.1 : 1);
    vfree[i] = Math.max(1, e.speed);
    isRes[i] = /residential|living_street|unclassified/.test(e.kind) ? 1 : 0;
    for (const n of e.next) predLists[n].push(i);
  });
  pred = predLists;
  zones = zoneData; NZ = zones.dests.length;
  destZone = new Int16Array(NE).fill(-1);
  zones.dests.forEach((z, k) => { for (const e of z.edges) destZone[e] = k; });
  dist = new Float64Array(NE);
  heapKey = new Float64Array(NE * 4); heapVal = new Int32Array(NE * 4);
  treesPerStep = Math.ceil(NZ / (REFRESH_S / DT));
}

function rng(seed) {
  return () => { seed = (Math.imul(1664525, seed) + 1013904223) >>> 0; return seed / 4294967296; };
}

function pickWeighted(cumulative, r) {
  let lo = 0, hi = cumulative.length - 1;
  while (lo < hi) { const mid = (lo + hi) >> 1; if (cumulative[mid] < r) lo = mid + 1; else hi = mid; }
  return lo;
}

function makeTrips(c) {
  const rand = rng(42), N = c.count, window = 3600 / c.intensity;
  const origins = zones.origins, dests = zones.dests;
  const originCum = []; let total = 0;
  for (const o of origins) { total += o.w; originCum.push(total); }
  const kmLon = 111.32 * Math.cos(41.72 * Math.PI / 180), kmLat = 110.57;
  const destCum = origins.map(o => {
    let sum = 0;
    return dests.map(d => {
      const km = Math.hypot((d.c[0] - o.c[0]) * kmLon, (d.c[1] - o.c[1]) * kmLat);
      sum += km < MIN_TRIP_KM ? 0 : d.w * Math.exp(-km / GRAVITY_KM);
      return sum;
    });
  });
  const depart = new Float32Array(N);
  for (let i = 0; i < N; i++) depart[i] = rand() * window;
  depart.sort();                                   // trips are i.i.d., so sorted times can be assigned in index order
  const origin = new Int32Array(N), dest = new Int16Array(N), adopter = new Uint8Array(N);
  for (let i = 0; i < N; i++) {
    const o = pickWeighted(originCum, rand() * total);
    const cum = destCum[o];
    const d = pickWeighted(cum, rand() * cum[cum.length - 1]);
    const edgesO = origins[o].edges;
    origin[i] = edgesO[Math.floor(rand() * edgesO.length)];
    dest[i] = d;
    adopter[i] = rand() < c.adoption / 100 ? 1 : 0;
  }
  return { N, depart, origin, dest, adopter };
}

function makeArm(k) {
  const N = trips.N;
  const arm = {
    k, occ: new Float32Array(NE), past: new Float32Array(NE), queue: new Uint16Array(NE), tokens: new Float32Array(NE),
    edge: new Int32Array(N), pos: new Float32Array(N), wait: new Float32Array(N), stuck: new Float32Array(N),
    doneTime: new Float32Array(N).fill(-1),
    active: new Int32Array(N), nActive: 0, backlog: new Int32Array(N), nBacklog: 0, cursor: 0,
    done: 0, doneSum: 0, departed: 0, waitSum: 0, teleports: 0,
    // routing trees: [strategy][zone*NE + edge] → next edge, -2 = arrived, -1 = unreachable
    trees: [new Int32Array(NZ * NE)], cost: [new Float32Array(NE)],
  };
  if (k === 1) { arm.trees.push(new Int32Array(NZ * NE)); arm.cost.push(new Float32Array(NE)); }
  arm.treeCursor = arm.trees.map(() => 0);
  return arm;
}

function reset(c) {
  cfg = c; t = 0; blocked.clear();
  trips = makeTrips(c);
  sample = Math.max(1, Math.round(trips.N / 50000));
  arms = [makeArm(0), makeArm(1)];
  for (const arm of arms) { updateCosts(arm); for (let s = 0; s < arm.trees.length; s++) for (let z = 0; z < NZ; z++) buildTree(arm, s, z); }
  snapshot();
}

/* ───────── routing ───────── */

function travelTime(arm, e) {
  const rho = arm.occ[e] / cap[e];
  return len[e] / (vfree[e] * Math.max(0.08, 1 - 0.85 * Math.min(1, rho))) + arm.queue[e] / rate[e];
}

function updateCosts(arm) {
  const selfish = arm.cost[0];
  for (let e = 0; e < NE; e++) selfish[e] = travelTime(arm, e);
  if (arm.cost[1]) {
    // network-aware: price predicted load (current + 2× recent growth) and keep through-traffic off residential streets
    const aware = arm.cost[1];
    for (let e = 0; e < NE; e++) {
      const predicted = Math.min(1.5, (arm.occ[e] + 2 * Math.max(0, arm.occ[e] - arm.past[e])) / cap[e]);
      aware[e] = selfish[e] * (1 + 2 * predicted) * (isRes[e] ? 1.5 : 1);
    }
  }
}

function heapPush(key, val) {
  let i = heapSize++;
  while (i > 0) { const p = (i - 1) >> 1; if (heapKey[p] <= key) break; heapKey[i] = heapKey[p]; heapVal[i] = heapVal[p]; i = p; }
  heapKey[i] = key; heapVal[i] = val;
}

function heapPop() {
  const top = heapVal[0], key = heapKey[--heapSize], val = heapVal[heapSize];
  let i = 0;
  while (true) {
    let c = 2 * i + 1; if (c >= heapSize) break;
    if (c + 1 < heapSize && heapKey[c + 1] < heapKey[c]) c++;
    if (heapKey[c] >= key) break;
    heapKey[i] = heapKey[c]; heapVal[i] = heapVal[c]; i = c;
  }
  heapKey[i] = key; heapVal[i] = val;
  return top;
}

// Reverse Dijkstra from the zone's edges: dist[e] = cost from the start of e to arrival.
function buildTree(arm, strategy, z) {
  const cost = arm.cost[strategy], hop = arm.trees[strategy], base = z * NE;
  dist.fill(Infinity); hop.fill(-1, base, base + NE); heapSize = 0;
  for (const e of zones.dests[z].edges) {
    if (blocked.has(e)) continue;
    dist[e] = cost[e]; hop[base + e] = -2; heapPush(cost[e], e);
  }
  while (heapSize) {
    const d = heapKey[0], v = heapPop();
    if (d > dist[v]) continue;
    for (const u of pred[v]) {
      if (blocked.has(u) || hop[base + u] === -2) continue;
      const nd = d + cost[u];
      if (nd < dist[u] && heapSize < heapKey.length) { dist[u] = nd; hop[base + u] = v; heapPush(nd, u); }
    }
  }
}

/* ───────── physics ───────── */

function insert(arm, i) {
  const e = trips.origin[i];
  if (blocked.has(e) || arm.occ[e] >= cap[e]) return false;
  arm.edge[i] = e; arm.pos[i] = 0; arm.occ[e]++;
  arm.active[arm.nActive++] = i; arm.departed++;
  return true;
}

function stepArm(arm) {
  const { occ, queue, tokens, edge, pos, wait, stuck, active } = arm;
  if (Math.floor(t / 30) !== Math.floor((t - DT) / 30)) arm.past.set(occ);
  for (let e = 0; e < NE; e++) tokens[e] = Math.min(tokens[e] + rate[e] * DT, rate[e] * DT + 1);

  // routing trees: refresh a slice of every strategy each step (full cycle = REFRESH_S)
  updateCosts(arm);
  for (let s = 0; s < arm.trees.length; s++) {
    for (let n = 0; n < treesPerStep; n++) { buildTree(arm, s, arm.treeCursor[s]); arm.treeCursor[s] = (arm.treeCursor[s] + 1) % NZ; }
  }

  // insertion: cars wait to enter if their first road is full (that delay counts toward journey time)
  let kept = 0;
  for (let b = 0; b < arm.nBacklog; b++) { const i = arm.backlog[b]; if (!insert(arm, i)) arm.backlog[kept++] = i; }
  arm.nBacklog = kept;
  while (arm.cursor < trips.N && trips.depart[arm.cursor] <= t) {
    const i = arm.cursor++;
    if (!insert(arm, i)) arm.backlog[arm.nBacklog++] = i;
  }

  queue.fill(0);
  kept = 0;
  for (let a = 0; a < arm.nActive; a++) {
    const i = active[a], e = edge[i];
    if (blocked.has(e)) { wait[i] += DT; arm.waitSum += DT; active[kept++] = i; continue; }
    const speed = vfree[e] * Math.max(0.08, 1 - 0.85 * Math.min(1, occ[e] / cap[e]));
    if (pos[i] < len[e]) {
      pos[i] += speed * DT;
      if (speed < 1) { wait[i] += DT; arm.waitSum += DT; }
      if (pos[i] < len[e]) { active[kept++] = i; continue; }
      pos[i] = len[e];
    }
    // at the road end
    const z = trips.dest[i];
    if (destZone[e] === z) {
      occ[e]--; arm.done++;
      const time = t - trips.depart[i]; arm.doneTime[i] = time; arm.doneSum += time;
      continue;
    }
    const tree = arm.trees[arm.k === 1 && trips.adopter[i] ? 1 : 0];
    const next = tree[z * NE + e];
    if (next >= 0 && !blocked.has(next) && tokens[e] >= 1 && occ[next] < cap[next]) {
      tokens[e]--; occ[e]--; occ[next]++; edge[i] = next; pos[i] = 0; stuck[i] = 0;
    } else {
      stuck[i] += DT; wait[i] += DT; arm.waitSum += DT; queue[e]++;
      if (stuck[i] > STUCK_S && next >= 0 && !blocked.has(next)) {
        occ[e]--; occ[next]++; edge[i] = next; pos[i] = 0; stuck[i] = 0; arm.teleports++;
      }
    }
    active[kept++] = i;
  }
  arm.nActive = kept;
}

/* ───────── output ───────── */

function sampleRoute(arm) {
  for (let a = 0; a < arm.nActive; a++) {
    const i = arm.active[a];
    if (i % sample) continue;
    const tree = arm.trees[arm.k === 1 && trips.adopter[i] ? 1 : 0], base = trips.dest[i] * NE, route = [];
    let e = arm.edge[i];
    for (let n = 0; n < 400 && e >= 0; n++) { route.push(e); const next = tree[base + e]; if (next < 0) break; e = next; }
    return route;
  }
  return [];
}

function snapshot() {
  const out = arms.map(arm => {
    const picked = [];
    for (let a = 0; a < arm.nActive; a++) {
      const i = arm.active[a];
      if (i % sample === 0) picked.push(arm.edge[i], arm.pos[i] / len[arm.edge[i]], i);
    }
    return {
      vehicles: new Float32Array(picked), occ: arm.occ.slice(), route: sampleRoute(arm),
      done: arm.done, mean: arm.done ? arm.doneSum / arm.done : null,
      wait: arm.departed ? arm.waitSum / arm.departed : 0,
      active: arm.nActive, pending: trips.N - arm.departed, backlog: arm.nBacklog, teleports: arm.teleports,
    };
  });
  let x = 0, y = 0, n = 0;
  const [d0, d1] = [arms[0].doneTime, arms[1].doneTime];
  for (let i = 0; i < trips.N; i++) if (d0[i] >= 0 && d1[i] >= 0) { x += d0[i]; y += d1[i]; n++; }
  postMessage({ type: 'state', t, sample, arms: out, paired: { n, value: n ? 100 * (x - y) / x : null }, blocked: [...blocked] },
    out.flatMap(a => [a.vehicles.buffer, a.occ.buffer]));
}

onmessage = ({ data: m }) => {
  try {
    if (m.type === 'init') { init(m.edges, m.zones); reset(m.cfg); }
    if (m.type === 'reset') reset(m.cfg);
    if (m.type === 'tick') { for (let s = 0; s < m.steps; s++) { t += DT; for (const arm of arms) stepArm(arm); } snapshot(); }
    if (m.type === 'block') {
      blocked.has(m.edge) ? blocked.delete(m.edge) : blocked.add(m.edge);
      for (const arm of arms) { updateCosts(arm); for (let s = 0; s < arm.trees.length; s++) for (let z = 0; z < NZ; z++) buildTree(arm, s, z); }
      snapshot();
    }
  } catch (e) { postMessage({ type: 'error', message: e.message }); }
};
