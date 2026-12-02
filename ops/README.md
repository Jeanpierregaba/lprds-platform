# Exploitation du VPS — ce qui ne vit pas dans un conteneur

Les deux fichiers de ce dossier se posent **sur le VPS**, pas dans une image.
Ils sont ici pour la même raison que le `client_max_body_size` de nginx est
documenté dans `claude.md` : un réglage serveur qu'aucun fichier du dépôt ne
rappelle est un réglage qu'une réinstallation perd sans le moindre signal.

## Contexte — la panne du 02/12/2026

Le disque du VPS a atteint **100 % (98 Go sur 98)**. Le démon Docker a refusé
de démarrer, les treize conteneurs des deux environnements sont tombés, et
nginx — seul rescapé, déjà en mémoire — a renvoyé **502** sur la préprod comme
sur la production. Vu du parent, c'était « impossible de joindre le serveur »
à la connexion : le service worker servait la page depuis son cache, et c'est
l'appel à l'API qui prenait le 502.

Ce qui avait rempli le disque, par ordre de taille :

| Poste | Taille | Cause |
|---|---|---|
| couche d'écriture de `lprds-prod-libretranslate-1` | **83,3 Go** | conteneur jamais recréé depuis une version du compose antérieure au volume et à `LT_LOAD_ONLY` |
| cache de build Docker | 10,9 Go | aucun ménage après les `--build` de déploiement |
| journaux systemd | 1,8 Go | aucun plafond |

⚠️ Le premier poste est le plus instructif : `libretranslate` porte
`profiles: ["translate"]`, et **un `docker compose up -d` de déploiement ignore
les services sous profil**. Ce conteneur n'a donc jamais été recréé depuis le
jour où il a été lancé à la main. Le volume et la limitation à deux langues
ajoutés depuis au compose ne l'ont jamais atteint : il téléchargeait tous les
couples de langues dans sa propre couche, et chaque redémarrage reprenait le
téléchargement en accumulant.

## 1. Plafonner les journaux de conteneurs

Par défaut, Docker laisse grossir les journaux de chaque conteneur **sans
aucune limite**. Ils ne pesaient « que » 424 Mo au moment de la panne, mais
rien ne les bornait — c'est une seconde bombe à retardement, indépendante de
la première.

```bash
sudo cp ops/docker-daemon.json /etc/docker/daemon.json
sudo systemctl restart docker
```

⚠️ **Le redémarrage du démon coupe tous les conteneurs** quelques secondes —
à faire hors des heures d'affluence.

⚠️ **Le plafond ne vaut que pour les conteneurs CRÉÉS ENSUITE.** Ceux qui
tournent déjà gardent leur configuration de journal jusqu'à leur prochaine
recréation. Pour les journaux déjà sur le disque :

```bash
sudo find /var/lib/docker/containers -name '*-json.log' -exec truncate -s 0 {} +
```

⚠️ Si un `daemon.json` existe déjà, **le fusionner à la main** au lieu de
l'écraser : il porterait d'autres réglages du démon.

## 2. La garde d'espace disque

`disk-guard.sh` ne prévient personne : il prévient la panne. Au-dessus de
85 % il purge les journaux systemd et le cache de build, et trace dans syslog.

```bash
sudo install -m 755 ops/disk-guard.sh /usr/local/sbin/lprds-disk-guard
sudo sh -c 'echo "17 3 * * * /usr/local/sbin/lprds-disk-guard" > /etc/cron.d/lprds-disk-guard'
sudo chmod 644 /etc/cron.d/lprds-disk-guard
```

Vérifier qu'il tourne, et ce qu'il dit :

```bash
sudo /usr/local/sbin/lprds-disk-guard && journalctl -t lprds-disk-guard -n 20
```

Seuil et taille de journal ajustables par `SEUIL_PCT` et `JOURNAL_MAX`.

## 3. ⚠️ Ce qui reste à poser HORS dépôt — l'alerte

Les points 1 et 2 réduisent la probabilité de la panne ; **aucun des deux ne
prévient un humain**. Cette machine n'a pas de MTA, et une trace dans syslog
n'atteint personne. Sans une surveillance externe, le prochain incident se
découvrira exactement comme celui-ci : par un établissement qui ne peut plus
se connecter.

Le minimum utile est un moniteur externe gratuit (UptimeRobot, Healthchecks.io
ou l'équivalent chez l'hébergeur) qui interroge toutes les cinq minutes :

```
https://lespetitsrayonsdesoleil.net/health/ready
https://preprod.lespetitsrayonsdesoleil.net/health/ready
```

Ces deux URL sont les bonnes et pas la racine du site : elles vérifient la
base **et** Redis (`{"status":"ready","checks":{"database":"ok","redis":"ok"}}`),
là où la page d'accueil peut encore être servie depuis un cache alors que
l'API est à terre — ce qui est précisément ce qui s'est passé le 02/12.
