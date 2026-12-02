#!/bin/sh
# Garde d'espace disque du VPS LPRDS — lancé par cron, en root.
#
# POURQUOI. Le 02/12/2026, le disque du VPS a atteint 100 % (98 Go sur 98).
# Le démon Docker a alors refusé de démarrer, les treize conteneurs des deux
# environnements sont tombés, et nginx — seul rescapé parce que déjà en
# mémoire — a renvoyé 502 sur la préprod comme sur la production. Personne ne
# l'a su avant qu'un parent ne puisse plus se connecter.
#
# ⚠️ Ce script ne PRÉVIENT personne : il PRÉVIENT la panne. Au-dessus du seuil
# il fait le ménage sûr et trace dans syslog. Une alerte qui atteint un humain
# ne peut pas vivre ici — cette machine n'a pas de MTA — elle reste à poser
# hors dépôt (cf. ops/README.md).

set -eu

SEUIL_PCT="${SEUIL_PCT:-85}"
JOURNAL_MAX="${JOURNAL_MAX:-200M}"

occupation() {
  df -P / | awk 'NR==2 {gsub(/%/,"",$5); print $5}'
}

avant="$(occupation)"
logger -t lprds-disk-guard "occupation de / : ${avant}% (seuil ${SEUIL_PCT}%)"

if [ "$avant" -lt "$SEUIL_PCT" ]; then
  exit 0
fi

logger -t lprds-disk-guard "seuil franchi — ménage en cours"

journalctl --vacuum-size="$JOURNAL_MAX" >/dev/null 2>&1 || true

# ⚠️ JAMAIS `--volumes` : il effacerait les volumes Postgres ET les médias
# téléversés — les deux bases et toutes les photos d'enfants. Et jamais `-a`
# sur les images : une image encore référencée par un conteneur arrêté serait
# supprimée, et le prochain démarrage devrait la RECONSTRUIRE, sur un disque
# déjà saturé. Sans `-a`, seules partent les images devenues orphelines.
docker image prune -f >/dev/null 2>&1 || true
docker builder prune -f >/dev/null 2>&1 || true

apres="$(occupation)"
logger -t lprds-disk-guard "après ménage : ${apres}%"

if [ "$apres" -ge "$SEUIL_PCT" ]; then
  logger -t lprds-disk-guard \
    "ATTENTION : toujours à ${apres}% après ménage — intervention humaine requise"
fi

# ⚠️ Le `exit 0` est EXPLICITE, et les tests sont des `if` plutôt que des
# `[ ... ] && commande`. Sous `set -e`, un test FAUX en DERNIÈRE commande d'un
# script lui donne le code de sortie 1 (vérifié : 1 quand le `&&` termine le
# script, 0 dès que du code suit). Cron enverrait alors un échec quotidien sur
# une machine parfaitement saine — on apprendrait à l'ignorer, donc on
# n'apprendrait rien le jour où il a quelque chose à dire. C'est le chemin du
# disque SAIN, celui qui s'exécute 364 jours sur 365, donc celui qu'un test
# occasionnel ne regarde jamais.
exit 0
