# PHLS 5.2.0 · Dashboard 3.2.0

PHLS 5.2 adds **dnscrypt-proxy** support, a lot **more from Unbound**, a **dashboard layout you choose**, and many smaller improvements suggested by the beta testers (thank you **craigfor** and **SpandrelPanel**). It includes everything from the 5.1 betas.

**Update:** **⚙ Manage → PHLS → Update** in the dashboard, or `sudo phls update`. Your settings, profiles and history are kept.

**New install, or upgrade from v4:**
```bash
curl -sSL https://github.com/panoc/pihole-latency-stats/releases/latest/download/install_phls.sh | sudo bash
```

---

## 🔐 dnscrypt-proxy

When Pi-hole uses dnscrypt-proxy on the same machine (e.g. upstream `127.0.0.1#5053`), PHLS reads its monitoring UI ([#8](https://github.com/panoc/pihole-latency-stats/issues/8)). It needs **dnscrypt-proxy 2.1.10 or newer** with the monitoring UI turned on; the [User Guide](docs/USAGE.md#8-unbound-and-dnscrypt-proxy) shows how.

- **Overview:** total queries, average response, cache hits, uptime, resolvers as *Healthy / Passive / Bad*, and the fastest healthy resolver. Four boxes: **Weighted avg** (healthy resolvers, weighted by their recent queries), **Fastest**, **Slowest healthy** and **Degraded / Failing**.
- **dnscrypt-proxy card:** a table of its resolvers with average, success rate, status and recent queries. Resolvers never used are tucked behind a *Show* link.
- **History charts:** response time and cache hit rate. The response chart shows the average **since dnscrypt-proxy started** (the same figure as its `/api/metrics`), over the **last hour**, or **per run**; the tooltip says how many queries a point is made of.
- **Reports** have a dnscrypt-proxy section. Queries blocked by its own block lists are shown when there are any.
- If the stats can't be read, the card says why: version too old, not running, monitoring off, login refused or no answer.

## 🔄 More from Unbound

All from the statistics PHLS already read: no extra commands, no extra CPU.

- **Stale answers:** how many answers came from expired cache (`serve-expired`), refreshed in the background. The cache hit rate chart shows them as a second series.
- **SERVFAIL** share, with NXDOMAIN and REFUSED counts.
- **Health:** queries dropped (request list full, or waited too long) and DNSSEC failures, or *OK*. Hover it for every counter.
- **Unbound latency distribution for 12 h, 24 h, 7 days, 30 days, a custom range,** or since Unbound started.
- **Unbound upstream (ms):** a history chart of Unbound's own lookups: average, median, 95th percentile or standard deviation, since start, over the last hour or per run.
- **Unbound cache:** cached items and cache memory are one chart, with a drop-down: items, memory in MB, or memory as a % of its limit.

## 🧩 Your dashboard, your way

- **Layout** (**⚙ Manage → Settings → Layout**): choose which cards each profile shows and in which order. Drag a card or use the arrows. Setting `DASH_LAYOUT`.
- **Resize any chart** by dragging the small bar under it (mouse or touch). Double-click it, or press **↕**, for the normal size again.
- **Info popups:** hover (or tap, on a phone) any number in the overview to see what it means. They open instantly.
- **Value drop-downs** on the *(ms)* history charts: pick which two of Average, Median, 95th % and Std Dev to draw.
- **All Time** on every history chart, and **Custom** ranges limited to the oldest history point.
- A tidier overview: the summary boxes line up at the bottom of both columns, numbers don't wrap, and the badge says *Unbound: Active* or *dnscrypt-proxy: Active*.
- Two-line chart headers (title on top, controls below), horizontal timestamps, buttons with hover and press feedback, and a spinner while an action is sent.

## 🌐 Upstream servers

- **One Upstream servers card:** the comparison table and the upstream history chart together, right under the upstream distribution. Click a row to see that server's history; click a column name to sort. With one server it's just the history chart.
- The server choice and the time range follow the upstream distribution (**Same server as above**, **Same time range**), or untick them to choose separately.
- **Upstream distribution tiers:** the upstream distribution has its own tiers. By default they are the ranges Unbound reports its lookups in, so the two distributions line up bar by bar; change them for finer ranges such as 8–12 and 12–16 ms. Setting `UPSTREAM_TIERS`.
- **Settings → Tiers:** the global and upstream tier lists each have an **Edit…** button with a **Reset to default**. The Settings page is much shorter.

## 🐞 Fixed

- **Blocked / Ignored** in the dashboard showed *blocked + ignored* as its first number; it now shows *blocked*, like the text report.
- A chart left on **Custom** came back after a reload with empty date fields.
- Hiding a series in a chart's legend now also fits the scale to what is still shown.
- Upstream servers no longer set in Pi-hole are left out for time ranges in which they didn't answer.

## ⚙ Renamed settings

*Unbound stats* is now **Local resolver stats**, and *Unbound cache limit* is now **Local cache limit**: they cover Unbound and dnscrypt-proxy. Your values are kept.
