#!/bin/bash
# settings_json.sh <lib/settings.sh> [<name>=<profile conf> ...]
# Prints the settings form's data for the demo: {"schema": [...], "values": {"<name>": {...}}}
set -eo pipefail
LIB="$1"; shift
# shellcheck disable=SC1090
source "$LIB"
{
    for l in "${PHLS_SCHEMA[@]}"; do key="${l%%|*}"; printf 'S\t%s\t%s\n' "$(phls_scope "$key")" "$l"; done
    for pc in "$@"; do
        name="${pc%%=*}"; conf="${pc#*=}"
        for l in "${PHLS_SCHEMA[@]}"; do key="${l%%|*}"; printf 'V\t%s\t%s\t%s\n' "$name" "$key" "$(phls_value "$conf" "$key")"; done
    done
} | python3 -c '
import json, sys
schema, values = [], {}
for line in sys.stdin:
    t = line.rstrip("\n").split("\t", 3)
    if t[0] == "S":
        key, typ, mn, mx, group, label, help_ = (t[2].split("|", 6) + [""] * 7)[:7]
        schema.append({"key": key, "type": typ, "min": mn, "max": mx, "group": group, "label": label, "help": help_, "scope": t[1]})
    else:
        values.setdefault(t[1], {})[t[2]] = t[3] if len(t) > 3 else ""
print(json.dumps({"schema": schema, "values": values}, separators=(",", ":")))'
