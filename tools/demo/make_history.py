#!/usr/bin/env python3
"""Make 30 days of history for a demo profile, ending with the engine's own entry.

    make_history.py <dash_<p>.json> <dash_<p>.h.json> <profile>

The engine wrote one history entry (its run). This writes the 30 days before it, one run every
10 minutes, in the same format: the Pi-hole and upstream figures drift slowly around the
engine's, Unbound and dnscrypt-proxy get per-run numbers with a day/night pattern, and restart
when their uptime says they did, so the "since start" figures end where the overview shows them.
"""
import json, math, random, sys, time
from datetime import datetime, timedelta

snap_file, hist_file, profile = sys.argv[1], sys.argv[2], sys.argv[3]
snap = json.load(open(snap_file))
engine = json.load(open(hist_file))
last = engine[-1] if engine else {"date": snap["date"], "version": snap.get("version", "")}
random.seed(f"phls-demo-history-{profile}")

STEP, DAYS = 600, 30
end = datetime.strptime(last["date"], "%Y-%m-%d %H:%M:%S")
times = [end - timedelta(seconds=STEP * i) for i in range(DAYS * 86400 // STEP, -1, -1)]

def traffic(t):   # share of the day's queries in this run: quiet at night, busy in the evening
    h = t.hour + t.minute / 60
    w = 0.25 + 0.75 * max(0.0, math.sin((h - 6) / 24 * 2 * math.pi)) + (0.35 if 18 <= h <= 23 else 0)
    return w * (1.15 if t.weekday() >= 5 else 1.0) * random.uniform(0.85, 1.15)

class Drift:      # a slow wander around 1.0 (a few %), with a daily ripple
    def __init__(self, size): self.v, self.size, self.ph = 0.0, size, random.random() * 6.3
    def __call__(self, t):
        self.v = self.v * 0.995 + random.gauss(0, self.size * 0.1)
        return 1 + self.v + self.size * 0.4 * math.sin((t.hour / 24) * 2 * math.pi + self.ph)

def r2(x): return round(x, 2)
def shaped(base, keys, drift, t):
    f = drift(t)
    return {k: r2(base[k] * f * random.uniform(0.99, 1.01)) for k in keys}

pi_base = snap.get("stats_30d") or {"average": 10, "median": 0.1, "p95": 30, "stddev": 40}
up_base = snap.get("up_stats_all") or {}
pi_drift, up_drift = Drift(0.05), Drift(0.06)
by_server = {}
if isinstance(last.get("u_by"), dict):
    by_server = {k: (v, Drift(0.06)) for k, v in last["u_by"].items() if isinstance(v, list) and len(v) >= 3}

# --- Unbound: per-run cache hits / lookups, buckets, cache size, restarts ---
ub = snap.get("unbound") if snap.get("unbound_state") == "active" else None
if ub:
    up_secs = float(ub.get("rec_up") or ub.get("uptime_s") or 4 * 86400)
    restarts = [end - timedelta(seconds=up_secs), end - timedelta(days=17, hours=5)]
    h = ub.get("histogram") or {}
    hist = [float(h.get(f"b{k}", 0)) for k in range(1, 10)] if isinstance(h, dict) else []
    shape = [x / sum(hist) for x in hist] if len(hist) == 9 and sum(hist) > 0 else [0.01, 0.05, 0.18, 0.33, 0.24, 0.11, 0.05, 0.02, 0.01]
    cc = ub.get("cache_count") or {}
    msgs, rrs = float(cc.get("messages") or 5800), float(cc.get("rrsets") or 6200)
    mem = ub.get("memory") or {}
    mb_msg = float(((mem.get("msg") or {}).get("used_mb")) or 1.6); mb_rr = float(((mem.get("rrset") or {}).get("used_mb")) or 2.3)
    target_avg = float(ub.get("rec_avg_ms") or 36)
# --- dnscrypt-proxy: per-run queries and average, restarts ---
dc = snap.get("dnscrypt") if snap.get("dnscrypt_state") == "active" else None
if dc:
    dc_up = float(dc.get("uptime") or 4 * 86400)
    dc_restarts = [end - timedelta(seconds=dc_up), end - timedelta(days=13, hours=2)]
    dc_target = float(dc.get("dc_avg_raw") or dc.get("avg_ms") or 13.6)
    dc_hit = 0.6 if dc.get("cache_enabled", True) else 0.0

out, u_sum, u_n, d_sum, d_n = [], 0.0, 0, 0.0, 0
prev_t = None
for i, t in enumerate(times):
    e = {"version": last.get("version", ""), "date": t.strftime("%Y-%m-%d %H:%M:%S")}
    if i == len(times) - 1:
        e.update({k: last[k] for k in ("average", "median", "p95", "stddev", "u_avg", "u_std", "u_med", "u_p95") if k in last})
    else:
        s = shaped(pi_base, ["average", "median", "p95", "stddev"], pi_drift, t)
        e.update(s)
        if up_base:
            u = shaped(up_base, ["average", "stddev", "median", "p95"], up_drift, t)
            e.update({"u_avg": u["average"], "u_std": u["stddev"], "u_med": u["median"], "u_p95": u["p95"]})
    if by_server:
        e["u_by"] = {k: (v if i == len(times) - 1 else [r2(x * d(t) * random.uniform(0.98, 1.02)) for x in v[:3]]) for k, (v, d) in by_server.items()}
    w = traffic(t)
    if ub:
        restarted = any(prev_t is not None and prev_t < r <= t for r in restarts)
        if restarted: u_sum, u_n = 0.0, 0
        since = min([(t - r).total_seconds() for r in restarts if r <= t] or [30 * 86400])
        n = max(1, int(157 * w))
        hits = int(n * random.uniform(0.72, 0.82)); miss = n - hits
        avg = max(8.0, random.gauss(target_avg, 6) + (random.uniform(60, 250) if random.random() < 0.01 else 0))
        u_sum += avg * miss; u_n += miss
        grow = 1 - math.exp(-since / (1.3 * 86400))
        buckets = [0] * 9
        for _ in range(miss):
            x, acc = random.random(), 0.0
            for k, p in enumerate(shape):
                acc += p
                if x <= acc: buckets[k] += 1; break
            else: buckets[8] += 1
        e.update({"messages": int(msgs * grow * random.uniform(0.98, 1.0)), "rrsets": int(rrs * grow * random.uniform(0.98, 1.0)),
                  "cache_mb_msg": r2(mb_msg * grow), "cache_mb_rr": r2(mb_rr * grow),
                  "diff_hits": hits, "diff_miss": miss, "ub": buckets, "ua": r2(avg), "un": miss,
                  "uca": r2(u_sum / u_n if u_n else avg), "ue": int(hits * random.uniform(0.7, 0.85)),
                  "usf": 1 if random.random() < 0.01 else 0})
        if restarted: e.update({"ua": None, "ue": None, "usf": None, "ub": [0] * 9, "un": 0})
    elif "diff_hits" in last:
        e.update({"messages": 0, "rrsets": 0, "cache_mb_msg": 0.0, "cache_mb_rr": 0.0, "diff_hits": 0, "diff_miss": 0})
    if dc:
        restarted = any(prev_t is not None and prev_t < r <= t for r in dc_restarts)
        if restarted: d_sum, d_n = 0.0, 0
        n = max(1, int(296 * w))
        avg = max(4.0, random.gauss(dc_target, 1.6) + (random.uniform(40, 220) if random.random() < 0.004 else 0))
        d_sum += avg * n; d_n += n
        e.update({"dc_avg": r2(avg), "dn": n, "dca": r2(d_sum / d_n), "dc_hits": int(n * dc_hit), "dc_miss": n - int(n * dc_hit)})
        if restarted: e.update({"dn": None, "dc_avg": e["dca"]})
    out.append(e)
    prev_t = t

json.dump(out, open(hist_file, "w"), separators=(",", ":"))
print(f"{hist_file}: {len(out)} runs")
