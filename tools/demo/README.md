# The online demo

**https://panoc.github.io/pihole-latency-stats/demo/**: the real dashboard with sample data, served by GitHub Pages from `demo/`.

- `demo/index.html` is `phls_assets/dash.html` with one extra line that loads `demo.js` first.
- `demo.js` answers the dashboard's requests itself: the sample data in `demo/data/` (every time moved so the newest run is "just now"), the profile list, the settings and the countdown. Changes in ⚙ Manage are kept in the visitor's browser only; Run now, Update and the other actions say it's a demo.
- The sample data comes from the real engine, `phls_assets/pihole_stats.sh`, run on simulated Pi-hole databases (`make_db.py`), with stand-ins for Unbound (`unbound-control`, `unbound_stats.txt`) and dnscrypt-proxy (`fake_dnscrypt.py`). The 30 days of history are generated to match (`make_history.py`).

## Updating it

**Actions → Update demo → Run workflow** (from `main`), after a release.

- Normally: copies the new dashboard into `demo/`.
- Tick **Also make new sample data** when the engine writes something new (new numbers or cards): it runs `tools/demo/build.sh data` on the GitHub runner.

By hand: `tools/demo/build.sh page`, or `tools/demo/build.sh data` (needs `python3`, `sqlite3` and `sudo`; it installs a stand-in `/usr/sbin/unbound-control`, so not on a Pi with Unbound).
