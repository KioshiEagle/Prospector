#!/bin/bash
# Lance Locust en paliers de N utilisateurs (45 s chacun) et affiche un résumé par palier.
# Usage, depuis la racine du projet :  bash test_load/paliers.sh <label> <port> 25 50 100 200
# NOWAIT=1 bash test_load/paliers.sh ...  pour mesurer le débit maximal (sans pause).
DIR=$(dirname "$0")
L=$1; P=$2; shift 2
mkdir -p "$DIR/resultats"
for u in "$@"; do
  locust -f "$DIR/locustfile.py" --headless -u "$u" -r $((u/5+1)) -t 45s -H "http://127.0.0.1:$P" \
    --csv "$DIR/resultats/${L}_$u" --only-summary >/dev/null 2>&1
  awk -F, -v u="$u" -v l="$L" '$2=="Aggregated"{printf "%s users=%-4s req/s=%-7.1f med=%-6s p95=%-6s p99=%-6s max=%-7.0f fails=%s/%s\n", l,u,$10,$5,$17,$19,$8,$4,$3}' \
    "$DIR/resultats/${L}_${u}_stats.csv"
done
