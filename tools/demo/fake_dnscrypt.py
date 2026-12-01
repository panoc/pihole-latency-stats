#!/usr/bin/env python3
"""Stand-in for dnscrypt-proxy's monitoring UI (/api/metrics), for the PHLS demo data.
   fake_dnscrypt.py <port>   (serves until killed)"""
import json, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
port = int(sys.argv[1]) if len(sys.argv) > 1 else 18181
total, hits = 182364, 109418
def r(name, proto, ms, status, n, ok=1.0, failed=0):
    return {"name": name, "proto": proto, "avg_response_ms": ms, "status": status, "total_queries": n,
            "success_rate": ok, "failed_queries": failed, "score": 0.97 if status == "healthy" else 0.8}
METRICS = {
    "avg_response_time": 13.62, "blocked_queries": 0, "queries_per_second": 0.48,
    "cache_hit_ratio": hits / total, "cache_hits": hits, "cache_misses": total - hits,
    "cache_stats": {"enabled": True, "entries": 3127, "capacity": 4096, "configured_size": 4096,
                    "cache_hits": hits, "cache_misses": total - hits, "min_ttl": 60, "max_ttl": 86400},
    "total_queries": total, "uptime_seconds": 4 * 86400 + 6 * 3600 + 1210,
    "resolver_health": [
        r("cloudflare-security", "DoH", 12.71, "healthy", 214),
        r("cloudflare-security-ipv6", "DoH", 13.08, "healthy", 167),
        r("quad9-doh-ip4-port443-filter-pri", "DoH", 18.42, "healthy", 96),
        r("mullvad-doh", "DoH", 24.9, "idle", 0),
        r("adguard-dns-doh", "DoH", 31.6, "warming", 0),
        r("dnscry.pt-amsterdam-ipv4", "DNSCrypt", 41.3, "degraded", 38, 0.94, 2),
    ],
    "sources": [{"name": "public-resolvers", "status": "ok"}],
}
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path != "/api/metrics": self.send_response(404); self.end_headers(); return
        b = json.dumps(METRICS).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(b)
HTTPServer(("127.0.0.1", port), H).serve_forever()
