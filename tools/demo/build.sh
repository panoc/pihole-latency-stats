#!/bin/bash
# Builds the PHLS demo (https://panoc.github.io/pihole-latency-stats/demo/).
#
#   tools/demo/build.sh page   the page only: demo/index.html = phls_assets/dash.html + demo.js
#   tools/demo/build.sh data   the sample data too (needs python3, sqlite3 and sudo, see below)
#
# The sample data comes from the real engine (phls_assets/pihole_stats.sh) run on simulated
# Pi-hole databases, with stand-ins for Unbound and dnscrypt-proxy. The history (30 days) is
# generated to match. demo.js moves every time so the newest run is always "just now".
#
# "data" installs tools/demo/unbound-control as /usr/sbin/unbound-control (with sudo) if that
# is free: the engine calls it by that path. Run it on a throwaway machine or a GitHub runner,
# not on a Pi with Unbound.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
HERE="$ROOT/tools/demo"; OUT="$ROOT/demo"
mkdir -p "$OUT/data"

build_page() {
    # the released dashboard, with demo.js loaded before anything else
    sed 's|<head>|<head>\n    <script src="demo.js"></script>|' "$ROOT/phls_assets/dash.html" > "$OUT/index.html"
    grep -q 'src="demo.js"' "$OUT/index.html" || { echo "could not add demo.js to the page" >&2; exit 1; }
    cp "$HERE/demo.js" "$OUT/demo.js"
    local vals="$OUT/data/values.json"; [ -s "$vals" ] || echo '{}' > "$vals"
    bash "$HERE/settings_json.sh" "$ROOT/phls_assets/lib/settings.sh" | python3 -c '
import json, sys
d = json.load(sys.stdin); d["values"] = json.load(open(sys.argv[1])); print(json.dumps(d, separators=(",", ":")))' "$vals" > "$OUT/data/settings.json"
    cp "$ROOT/phls_assets/favicon.png" "$OUT/favicon.png" 2>/dev/null || true
    echo "page: $OUT/index.html"
}

build_data() {
    command -v sqlite3 >/dev/null || { echo "sqlite3 is needed" >&2; exit 1; }
    W=$(mktemp -d); trap 'kill ${DCPID:-} 2>/dev/null || true; rm -rf "$W"' EXIT
    local ENGINE="$ROOT/phls_assets/pihole_stats.sh" now; now=$(date +%s)
    export PHLS_DEMO_NOW="$now"

    # Unbound stand-in (the engine runs it as /usr/sbin/unbound-control, through sudo when not root)
    cp "$HERE/unbound_stats.txt" /tmp/phls_demo_unbound.txt
    if [ ! -e /usr/sbin/unbound-control ]; then
        sudo install -m 755 "$HERE/unbound-control" /usr/sbin/unbound-control
    elif ! grep -q 'PHLS demo' /usr/sbin/unbound-control 2>/dev/null; then
        echo "/usr/sbin/unbound-control exists and is not the demo's: not touching it" >&2; exit 1
    fi
    # dnscrypt-proxy stand-in: its monitoring UI on 127.0.0.1:18181
    python3 "$HERE/fake_dnscrypt.py" 18181 & DCPID=$!
    printf '#!/bin/sh\necho 2.1.21\n' > "$W/dnscrypt-proxy"; chmod +x "$W/dnscrypt-proxy"
    printf "server_names = ['cloudflare-security']\nlisten_addresses = ['127.0.0.1:5053']\ncache = true\n\n[monitoring_ui]\nenabled = true\nlisten_address = \"127.0.0.1:18181\"\n" > "$W/dnscrypt-proxy.toml"
    mkdir -p "$W/unbound" "$W/no-unbound"; printf 'server:\n    port: 5335\n' > "$W/unbound/unbound.conf"   # Unbound's port, so its replies are recognised
    sleep 1

    # without Unbound on the PATH, the other profiles don't show an "Unbound not running" state
    local NOUB_PATH; NOUB_PATH=$(printf '%s' "$PATH" | tr ':' '\n' | grep -v -x -e /usr/sbin -e /sbin -e /usr/local/sbin | paste -sd: -)

    local p ups enable
    for p in unbound dnscrypt-proxy multi-upstream; do
        case $p in
            unbound)        ups='"127.0.0.1#5335"'; enable=true ;;
            dnscrypt-proxy) ups='"127.0.0.1#5053"'; enable=auto ;;
            multi-upstream) ups='"1.1.1.1", "1.0.0.1", "9.9.9.9", "149.112.112.112", "8.8.8.8"'; enable=false ;;
        esac
        python3 "$HERE/make_db.py" "$W/$p.db" "${p%%-*}" 30 18000
        printf '[dns]\n  upstreams = [ %s ]\n' "$ups" > "$W/$p.pihole.toml"
        bash "$ENGINE" -mc "$W/$p.conf" >/dev/null 2>&1 || true
        sed -i "s|^DBfile=.*|DBfile=\"$W/$p.db\"|; s|^DASH_DIR=.*|DASH_DIR=\"$W/out\"|; s|^ENABLE_UNBOUND=.*|ENABLE_UNBOUND=\"$enable\"|; s|^MAX_DB_DAYS=.*|MAX_DB_DAYS=\"30\"|; s|^RUN_EVERY=.*|RUN_EVERY=\"10\"|" "$W/$p.conf"; grep -q "^RUN_EVERY=" "$W/$p.conf" || echo "RUN_EVERY=\"10\"" >> "$W/$p.conf"
        mkdir -p "$W/out"
        local env=(PHLS_PIHOLE_TOML="$W/$p.pihole.toml" PHLS_UNBOUND_DIR="$W/no-unbound")
        [ "$p" = unbound ] && env=(PHLS_PIHOLE_TOML="$W/$p.pihole.toml" PHLS_UNBOUND_DIR="$W/unbound")
        [ "$p" = dnscrypt-proxy ] && env+=(PHLS_DNSCRYPT_TOML="$W/dnscrypt-proxy.toml" PHLS_DNSCRYPT_BIN="$W/dnscrypt-proxy")
        if [ "$p" = unbound ]; then env "${env[@]}" bash "$ENGINE" -c "$W/$p.conf" -dash "$p" >/dev/null
        else env "${env[@]}" PATH="$NOUB_PATH" bash "$ENGINE" -c "$W/$p.conf" -dash "$p" >/dev/null; fi
        python3 "$HERE/make_history.py" "$W/out/dash_$p.json" "$W/out/dash_$p.h.json" "$p"
        cp "$W/out/dash_$p.json" "$W/out/dash_$p.h.json" "$OUT/data/"
        echo "data: $p"
    done
    # each profile's settings, for the demo's Manage window
    bash "$HERE/settings_json.sh" "$ROOT/phls_assets/lib/settings.sh" unbound="$W/unbound.conf" dnscrypt-proxy="$W/dnscrypt-proxy.conf" multi-upstream="$W/multi-upstream.conf" \
        | python3 -c 'import json, sys; print(json.dumps(json.load(sys.stdin)["values"], separators=(",", ":")))' > "$OUT/data/values.json"
}

case "${1:-page}" in
    page) build_page ;;
    data) build_data; build_page ;;
    *) echo "usage: $0 page|data" >&2; exit 2 ;;
esac
