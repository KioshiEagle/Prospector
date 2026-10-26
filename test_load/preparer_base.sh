#!/bin/bash
# Crée une base neuve au profil demandé (demo, ecole, regional, national) et en garde une copie de référence.
#
# Usage, depuis la racine du projet, SERVEUR ARRÊTÉ :
#     bash test_load/preparer_base.sh national          crée la base (sauvegarde l'actuelle avant)
#     bash test_load/preparer_base.sh national --remettre   remet la copie de référence (avant chaque test)
#
# Comptes créés : loadtest0..N@test.fr et loadadmin0..1@test.fr, mot de passe password123.
set -euo pipefail
cd "$(dirname "$0")/.."

PROFIL=${1:?"Profil manquant : demo, ecole, regional, national, national_x10 ou national_x100"}
REFERENCE="instance/reference_${PROFIL}.db"

case "$PROFIL" in
    demo) COMPTES=50 ;;
    ecole) COMPTES=50 ;;
    regional) COMPTES=500 ;;
    national) COMPTES=2000 ;;
    national_x10) COMPTES=20000 ;;
    national_x100) COMPTES=200000 ;;
    *) echo "Profil inconnu : $PROFIL" >&2; exit 1 ;;
esac

# Un serveur lancé depuis CE dossier utiliserait la base pendant qu'on la remplace
for pid in $(pgrep -f "gunicorn.*app:app|granian.*app:app|python3? app.py" || true); do
    if [ "$(lsof -a -p "$pid" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p')" = "$PWD" ]; then
        echo "Un serveur tourne encore dans ce dossier (PID $pid) : arrêtez-le d'abord." >&2
        exit 1
    fi
done

# En mode WAL, la base est faite de trois fichiers : on les remplace toujours ensemble
supprimer_base() { rm -f instance/database.db instance/database.db-wal instance/database.db-shm; }

if [ "${2:-}" = "--remettre" ]; then
    [ -f "$REFERENCE" ] || { echo "Pas de copie de référence $REFERENCE : lancer d'abord sans --remettre." >&2; exit 1; }
    supprimer_base
    cp "$REFERENCE" instance/database.db
    echo "Base remise à l'état de référence « $PROFIL »."
    exit 0
fi

mkdir -p instance
if [ -f instance/database.db ]; then
    SAUVEGARDE="instance/sauvegarde_$(date +%Y%m%d_%H%M%S).db"
    python -c "import sqlite3; s = sqlite3.connect('instance/database.db'); s.execute('VACUUM INTO \"$SAUVEGARDE\"')"
    echo "Base actuelle sauvegardée dans $SAUVEGARDE"
fi
supprimer_base

python -c "import app" > /dev/null          # crée les tables et importe init_bdd.sql (données de démo)
python test_load/seed_users.py "$COMPTES" --admins 2
[ "$PROFIL" = "demo" ] || python test_load/seed_volume.py "$PROFIL"

# Copie de référence : on la remet avant chaque test pour comparer des mesures à données identiques
python -c "import sqlite3; s = sqlite3.connect('instance/database.db'); s.execute('VACUUM INTO \"$REFERENCE.tmp\"')"
mv "$REFERENCE.tmp" "$REFERENCE"
echo "Base « $PROFIL » prête. Copie de référence : $REFERENCE"
