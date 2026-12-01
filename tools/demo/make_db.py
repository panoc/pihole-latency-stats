#!/usr/bin/env python3
"""Make a simulated Pi-hole FTL database for the PHLS demo.

    make_db.py <db file> <profile: unbound | dnscrypt | multi> [days] [queries per day]

Same tables as Pi-hole v6 (query_storage, *_by_id and the queries view), with a day/night
traffic pattern, Pi-hole's cache, blocked queries and upstream servers with their own speeds.
Everything is random but repeatable (fixed seed), and ends "now".
"""
import math, os, random, sqlite3, sys, time

db, profile = sys.argv[1], sys.argv[2]
days = int(sys.argv[3]) if len(sys.argv) > 3 else 30
per_day = int(sys.argv[4]) if len(sys.argv) > 4 else 18000
now = int(os.environ.get("PHLS_DEMO_NOW", time.time()))
random.seed(f"phls-demo-{profile}")

SCHEMA = """
CREATE TABLE query_storage (id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp INTEGER NOT NULL, type INTEGER NOT NULL, status INTEGER NOT NULL, domain INTEGER NOT NULL, client INTEGER NOT NULL, forward INTEGER, additional_info INTEGER, reply_type INTEGER, reply_time REAL, dnssec INTEGER, list_id INTEGER, ede INTEGER);
CREATE INDEX idx_queries_timestamps ON query_storage (timestamp);
CREATE TABLE domain_by_id (id INTEGER PRIMARY KEY, domain TEXT NOT NULL);
CREATE UNIQUE INDEX domain_by_id_domain_idx ON domain_by_id(domain);
CREATE TABLE client_by_id (id INTEGER PRIMARY KEY, ip TEXT NOT NULL, name TEXT);
CREATE UNIQUE INDEX client_by_id_client_idx ON client_by_id(ip,name);
CREATE TABLE forward_by_id (id INTEGER PRIMARY KEY, forward TEXT NOT NULL);
CREATE UNIQUE INDEX forward_by_id_forward_idx ON forward_by_id(forward);
CREATE TABLE addinfo_by_id (id INTEGER PRIMARY KEY, type INTEGER NOT NULL, content NOT NULL);
CREATE UNIQUE INDEX addinfo_by_id_idx ON addinfo_by_id(type,content);
CREATE VIEW queries AS SELECT q.id, q.timestamp, q.type, q.status, COALESCE(d.domain, q.domain) AS domain, COALESCE(c.ip, q.client) AS client, COALESCE(f.forward, q.forward) AS forward, COALESCE(a.content, q.additional_info) AS additional_info, q.reply_type, q.reply_time, q.dnssec, q.list_id, q.ede FROM query_storage q LEFT JOIN domain_by_id d ON q.domain = d.id LEFT JOIN client_by_id c ON q.client = c.id LEFT JOIN forward_by_id f ON q.forward = f.id LEFT JOIN addinfo_by_id a ON q.additional_info = a.id;
"""

def logn(median_ms, sigma):
    return math.exp(random.gauss(math.log(median_ms), sigma)) / 1000.0

# Upstream servers: (Pi-hole's name for it, share of forwarded queries, reply time in seconds)
def unbound_reply():
    r = random.random()
    if r < 0.42: return logn(0.25, 0.6)                       # Unbound's own cache (under the 4 ms local limit)
    if r < 0.985: return logn(38, 0.75)                       # recursive lookups
    return random.uniform(0.25, 1.6)                          # a slow authoritative server now and then
def dnscrypt_reply():
    r = random.random()
    if r < 0.993: return logn(13, 0.35)
    return random.uniform(0.15, 1.2)                          # first query after a resolver went idle
def public(median, sigma, slow):
    def f():
        return random.uniform(0.2, 1.5) if random.random() < slow else logn(median, sigma)
    return f

SERVERS = {
    "unbound":  [("127.0.0.1#5335", 1.0, unbound_reply)],
    "dnscrypt": [("127.0.0.1#5053", 1.0, dnscrypt_reply)],
    "multi":    [("1.1.1.1#53", 0.30, public(11, 0.35, 0.002)), ("1.0.0.1#53", 0.22, public(12, 0.4, 0.003)),
                 ("9.9.9.9#53", 0.20, public(19, 0.35, 0.004)), ("149.112.112.112#53", 0.14, public(23, 0.4, 0.004)),
                 ("8.8.8.8#53", 0.14, public(16, 0.45, 0.006))],
}[profile]
DOMAINS = ["www.google.com", "www.youtube.com", "i.ytimg.com", "googlevideo.com", "api.github.com", "github.com",
           "www.netflix.com", "nflxvideo.net", "en.wikipedia.org", "www.reddit.com", "open.spotify.com",
           "time.android.com", "connectivitycheck.gstatic.com", "ocsp.digicert.com", "api.weather.com",
           "doubleclick.net", "ads.example-ads.com", "telemetry.example.com", "graph.facebook.com", "www.bbc.co.uk"]
CLIENTS = [("192.168.1.20", "laptop"), ("192.168.1.21", "phone"), ("192.168.1.30", "tv"), ("192.168.1.40", "tablet")]
# Pi-hole statuses: 2 forwarded, 3 cache, 17 stale cache, 1/4/5/9 blocked, 6-8 blocked upstream, 12 retried, 16 special
STATUS = [(2, 36), (3, 33), (17, 3), (1, 17), (4, 3), (5, 1), (9, 2), (6, 0.3), (7, 0.3), (12, 0.8), (16, 0.5), (0, 0.4)]
STATUS_POP = [s for s, w in STATUS for _ in range(int(w * 10))]
FWD_POP = [i for i, (_, share, _) in enumerate(SERVERS) for _ in range(int(share * 100))]
TYPES = [1] * 52 + [2] * 30 + [16] * 10 + [6] * 6 + [3] * 2       # A, AAAA, HTTPS, PTR, ANY

if os.path.exists(db): os.remove(db)
c = sqlite3.connect(db); c.executescript(SCHEMA)
c.executemany("INSERT INTO domain_by_id VALUES(?,?)", [(i + 1, d) for i, d in enumerate(DOMAINS)])
c.executemany("INSERT INTO client_by_id VALUES(?,?,?)", [(i + 1, ip, n) for i, (ip, n) in enumerate(CLIENTS)])
c.executemany("INSERT INTO forward_by_id VALUES(?,?)", [(i + 1, s[0]) for i, s in enumerate(SERVERS)])

rows, start = [], now - days * 86400
for day in range(days):
    d0 = start + day * 86400
    weekend = time.localtime(d0).tm_wday >= 5
    for hour in range(24):
        # quiet at night, busy in the evening
        w = 0.25 + 0.75 * max(0.0, math.sin((hour - 6) / 24 * 2 * math.pi)) + (0.35 if 18 <= hour <= 23 else 0)
        n = int(per_day / 24 * w * (1.15 if weekend else 1.0) * random.uniform(0.85, 1.15))
        for _ in range(n):
            ts = d0 + hour * 3600 + random.random() * 3600
            if ts > now: continue
            st, fwd, rt = random.choice(STATUS_POP), None, None
            if st == 2:
                k = random.choice(FWD_POP); fwd = k + 1; rt = SERVERS[k][2]()
            elif st in (3, 17): rt = logn(0.04, 0.5)
            elif st in (1, 4, 5, 9, 16): rt = logn(0.03, 0.4)
            elif st in (6, 7, 12): fwd = random.choice(FWD_POP) + 1; rt = logn(25, 0.6)
            if random.random() < 0.004: rt = None                # no reply recorded
            dom = random.randint(1, len(DOMAINS))
            if st in (1, 4, 5, 9): dom = random.choice([16, 17, 18])
            rows.append((round(ts, 6), random.choice(TYPES), st, dom, random.randint(1, len(CLIENTS)), fwd,
                         None if rt is None else round(rt, 6)))
rows.sort()
c.executemany("INSERT INTO query_storage(timestamp,type,status,domain,client,forward,reply_time) VALUES(?,?,?,?,?,?,?)", rows)
c.commit()
print(f"{db}: {len(rows)} queries over {days} days, {len(SERVERS)} upstream server(s)")
