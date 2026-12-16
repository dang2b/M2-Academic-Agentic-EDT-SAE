# Déploiement continu

L'API de production tourne sur **https://sae.wadd.fr** (documentation interactive : `/docs`, santé : `/health`).

## Chaîne de déploiement

```
push sur main ─> CI (tests) ─OK─> Deploy : build arm64 ─> GHCR ─> SSH sur le VPS ─> docker compose up --wait ─> curl /health
```

- `.github/workflows/deploy.yml` démarre quand la CI a réussi sur un **push** vers `main`, c'est-à-dire après la fusion d'une PR `dev` → `main`. Une PR ne déploie jamais, même depuis un fork.
- L'image est construite pour `linux/arm64` sur un runner ARM natif (le VPS est un Oracle Ampere A1, en `aarch64`), puis poussée sur `ghcr.io/dang2b/m2-academic-agentic-edt-sae-backend` avec deux tags : `sha-<commit>` et `latest`.
- Sur le VPS, `docker compose pull` puis `up -d --wait` : le job échoue si un healthcheck ne passe pas dans les 180 s, et affiche alors l'état et les logs des conteneurs. Les migrations Alembic s'appliquent au démarrage du backend.
- Dernière étape : un appel à `https://sae.wadd.fr/health` depuis GitHub, qui vérifie toute la chaîne Cloudflare → Traefik → API → base.
- Le déploiement apparaît dans l'environnement GitHub `production`.

## Architecture sur le VPS

```
Navigateur ─HTTPS─> Cloudflare ─HTTPS─> Traefik (:443) ─réseau proxy─> backend :8000 ─réseau internal─> db :5432
```

- **Traefik** est le reverse proxy commun à toutes les applications du VPS. Il route `sae.wadd.fr` vers le backend d'après les labels de `docker-compose.prod.yml`. Aucun port n'est publié sur l'hôte.
- **TLS** : certificat d'origine Cloudflare. Traefik refuse toute requête qui ne passe pas par Cloudflare (403), et HTTP est redirigé vers HTTPS.
- **PostgreSQL** n'est que sur le réseau `internal` : ni Traefik ni les autres applications ne peuvent l'atteindre.
- **Backend durci** : système de fichiers en lecture seule, aucune capacité Linux, `no-new-privileges`, utilisateur non root (`Dockerfile`).
- Pas de compte de démo en production : `seed.py` n'est pas lancé.

Fichiers sur le serveur, dans `/mnt/stockage/www/sae/` :

| Fichier | Rôle |
| :--- | :--- |
| `docker-compose.prod.yml` | Copié par le workflow à chaque déploiement, ne pas modifier sur place |
| `.env` (mode 600) | `POSTGRES_USER`, `POSTGRES_PASSWORD` (aléatoire, 64 caractères hexadécimaux), `POSTGRES_DB`. Jamais dans le dépôt |
| `.docker/` | Identifiants GHCR propres à ce déploiement, supprimés après chaque `pull` |

## Secrets et variables du dépôt

| Nom | Usage |
| :--- | :--- |
| `SERVER_IP`, `SERVER_USER`, `SSH_PRIVATE_KEY` | Connexion SSH au VPS |
| `SSH_KNOWN_HOSTS` | Empreinte du serveur : vérification stricte, pas de confiance au premier contact |
| `GHCR_USERNAME`, `GHCR_PAT` | Téléchargement de l'image par le serveur (PAT classique, droit `read:packages`) |
| `DEPLOY_PATH` (variable, facultative) | Dossier de déploiement, `/mnt/stockage/www/sae` par défaut |

L'image est poussée avec le `GITHUB_TOKEN` du workflow, sans secret supplémentaire.

## Opérations courantes

Redéployer la tête de `main` : *Actions → Deploy → Run workflow*.

Revenir à une version précédente : relancer (*Re-run all jobs*) un ancien run de *Deploy* réussi. Il redéploie l'image `sha-<commit>` de ce run. Attention : une migration déjà appliquée n'est pas annulée par ce retour en arrière. Il faut alors lancer `alembic downgrade` à la main.

Sur le serveur, dans `/mnt/stockage/www/sae/` :

```bash
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml logs --tail=100 backend
docker compose -f docker-compose.prod.yml exec db psql -U sae sae
```

**Ne jamais lancer `docker compose down -v` en production** : `-v` supprime le volume `sae_pgdata`, donc la base.

## Données générées en production

La base de production contient les données générées (`data/genere_*.csv`), chargées le 2026-12-15 : 5 570 comptes, 888 groupes, 207 salles, 9 926 affectations d'enseignement. Les comptes sont fictifs (adresses en `exemple.test`) et ne peuvent pas se connecter (`password_hash` à `!`).

`load_generated.py` ne remplit qu'une base vide : il s'arrête sans rien écrire si une table est déjà remplie. L'image de production ne contient ni le script ni les CSV, il faut donc d'abord copier ceux de `main` sur le serveur, depuis sa machine :

```bash
git archive origin/main backend/load_generated.py \
    $(git ls-tree --name-only origin/main data/ | grep '^data/genere_.*\.csv$' | grep -v controle) \
  | ssh <serveur> 'd=$(mktemp -d /tmp/sae-load.XXXXXX) && tar -xf - -C "$d" && chmod -R a+rX "$d" && echo "$d"'
```

Puis on lance sur le serveur, dans `/mnt/stockage/www/sae/`, un conteneur ponctuel avec l'image déployée, sur le réseau interne et sans labels Traefik. `DATABASE_URL` passe par l'environnement, jamais par la ligne de commande :

```bash
d=/tmp/sae-load.XXXXXX   # dossier affiché par la commande précédente
img=$(docker inspect sae-backend-1 --format '{{.Config.Image}}')
set -a; . ./.env; set +a
export DATABASE_URL="postgresql+psycopg://$POSTGRES_USER:$POSTGRES_PASSWORD@db:5432/$POSTGRES_DB"
docker run --rm --network sae_internal --read-only --cap-drop ALL --security-opt no-new-privileges:true \
  -e DATABASE_URL -v "$d/data:/data:ro" -v "$d/backend/load_generated.py:/app/load_generated.py:ro" \
  "$img" python -m load_generated
rm -rf "$d"
```

## Ajouter le front

Quand le front existera : une seconde image construite par le même workflow (`strategy.matrix`), un service `frontend` dans `docker-compose.prod.yml` avec le routeur `` Host(`sae.wadd.fr`) ``, et le routeur du backend restreint à `` Host(`sae.wadd.fr`) && PathPrefix(`/api`) ``, routes de l'API montées sous `/api` ou préfixe retiré par un middleware `stripprefix`. Le front appelle alors des URL relatives (`/api/...`), sans CORS. Les noms de routeurs Traefik sont globaux au VPS : toujours les préfixer par `sae`.

Le guide complet du VPS est dans `/mnt/stockage/projects/vps-proxy/docs/deploying-an-app.md`.

## Reste à faire

- Sauvegardes planifiées de la base (`pg_dump`).
- Secret JWT dans `.env` quand l'authentification sera en place.
- Vérifier après le premier déploiement que `GHCR_PAT` peut télécharger le package ghcr.
- Actions GitHub épinglées par tag (`@v4`, `@v3`, `@v6`) et non par SHA : risque mineur de chaîne d'approvisionnement.
- `FORWARDED_ALLOW_IPS: "*"` : le backend fait confiance aux en-têtes de n'importe quel conteneur du réseau partagé `proxy`. Acceptable si seul Traefik y accède, mais d'autres applications du VPS sont sur ce réseau.
