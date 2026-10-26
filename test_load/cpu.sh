#!/bin/bash
# CPU d'un processus sur 5 s, séparé en temps utilisateur (Python + C) et système (noyau : threads, verrous, réseau).
# Usage : bash test_load/cpu.sh <PID>
# Trouver le PID du worker :  ps -Ao pid,ppid,%cpu,command | grep -E "app.py|gunicorn|granian" | grep -v grep
#   → prendre le processus qui consomme du CPU (le worker, pas le processus parent)
PID=$1
ps -p "$PID" >/dev/null 2>&1 || { echo "Processus $PID introuvable"; exit 1; }
secondes() { ps -o "$1=" -p "$PID" | awk -F'[:.]' '{print $1 * 60 + $2 + $3 / 100}'; }
u1=$(secondes utime); s1=$(secondes stime)
sleep 5
u2=$(secondes utime); s2=$(secondes stime)
threads=$(ps -M -p "$PID" | tail -n +2 | wc -l | tr -d ' ')
awk -v u="$(echo "$u2 - $u1" | bc)" -v s="$(echo "$s2 - $s1" | bc)" -v t="$threads" 'BEGIN {
  printf "utilisateur %4.0f %%   système %4.0f %%   total %4.0f %%   threads %s\n", u / 5 * 100, s / 5 * 100, (u + s) / 5 * 100, t }'
