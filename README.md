# 404Relay

**Préparez vos publications sociales, à votre rythme et sur votre propre infrastructure.**

404Relay est une application web en cours de développement, pensée comme une alternative légère à Buffer. Son premier objectif est la gestion de publications pour les profils personnels LinkedIn, avec une architecture ouverte à d’autres réseaux.

> **État du projet : développement local, étape 2.** Le calendrier, les brouillons et l’import/export fonctionnent. La connexion LinkedIn et l’envoi ne sont pas encore implémentés : aucune publication réelle n’est possible. Cette version ne doit pas être exposée sur Internet avant son durcissement.

## Ce qui fonctionne aujourd’hui

- Connexion à un compte administrateur local et déconnexion.
- Création et modification de brouillons avec date souhaitée et URL d’image facultatives.
- Calendrier mensuel à l’heure de Paris. Une date affichée ne déclenche pas de publication.
- Import JSON avec aperçu et confirmation : toutes les entrées deviennent des brouillons.
- Export JSON des brouillons datés ; l’interface indique combien de brouillons sans date ont été exclus.
- Sessions côté serveur, cookie HttpOnly et protection CSRF par origine et jeton.
- API FastAPI documentée, migrations Alembic et tests d’intégration.

## Stack

| Couche | Technologies |
| --- | --- |
| Interface | SvelteKit, TypeScript, Tailwind CSS ; génération statique |
| API | Python, FastAPI, Pydantic |
| Données | SQLAlchemy et Alembic ; SQLite en local, PostgreSQL comme cible |
| Déploiement envisagé | VPS Linux, Nginx, venv Python et systemd, sans Docker |

## Démarrer avec Laragon sous Windows

Les commandes ci-dessous correspondent aux outils disponibles sur ce poste et au dossier. Lancez-les depuis PowerShell.

### 1. Préparer l’API et le compte administrateur

```powershell
cd D:\Logiciel\laragon\www\relay404
& D:\Logiciel\laragon\bin\python\python-3.13\python.exe -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
cd backend
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m app.create_admin
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Choisissez un identifiant et un mot de passe d’au moins 12 caractères lorsque la commande le demande. Le mot de passe n’apparaît pas pendant la saisie. Relancer la commande réinitialise le compte unique et révoque les sessions existantes.

### 2. Démarrer l’interface

Dans **un second terminal** :

```powershell
cd relay404\frontend
$env:Path = "D:\Logiciel\laragon\bin\nodejs\node-v24;$env:Path"
npm.cmd install
npm.cmd run dev
```

Ouvrez [404Relay en HTTPS](https://relay404.test/) et connectez-vous. Laragon Nginx transmet `/api` à FastAPI et le reste à Vite ; HTTP est redirigé vers HTTPS. L’API interactive reste accessible localement sur [Swagger](http://127.0.0.1:8000/docs). `npm.cmd` évite la restriction PowerShell appliquée à `npm.ps1` sur ce poste.

La configuration Nginx installée sur ce poste est documentée dans [docs/laragon-nginx.conf](docs/laragon-nginx.conf). Elle remplace le virtual host automatique qui affichait le contenu du dossier. Les deux serveurs doivent être démarrés ; une réponse 502 indique généralement que l’un d’eux est arrêté. Le fichier local `backend/.env` utilise `COOKIE_SECURE=true` et `ALLOWED_ORIGINS=https://relay404.test` ; le cookie n’est donc pas envoyé sur une adresse HTTP.

### Base de données

Par défaut, le fichier SQLite `backend/relay404.db` est créé localement et exclu de Git. Pour essayer PostgreSQL, copiez `.env.example` vers `backend/.env`, renseignez `DATABASE_URL`, créez la base et exécutez la migration. Ne versionnez jamais `.env` ni les données locales. La concurrence PostgreSQL sera testée lors de l’étape du worker.

## Importer et exporter

Dans **Import / export**, choisissez un fichier JSON. Vérifiez l’aperçu, puis confirmez pour créer les brouillons. Rien n’est enregistré à l’étape de prévisualisation.

```json
[
  {
    "content": "Bonjour LinkedIn !",
    "publish_at": "2027-01-15T10:00:00+01:00",
    "image_url": "https://example.com/image.jpg"
  }
]
```

- `content` : texte non vide, 3 000 caractères maximum.
- `publish_at` : date ISO 8601 **avec fuseau ou décalage explicite**.
- `image_url` : URL HTTP ou HTTPS facultative, enregistrée sans téléchargement.
- L’interface accepte jusqu’à 500 publications et un fichier de 1 Mo. Le serveur valide aussi chaque entrée et la taille du lot.
- Un éventuel champ `status` est ignoré : chaque import reste en `draft`.

L’export produit un tableau réimportable dans le même format. Les brouillons sans date sont exclus puisque `publish_at` est obligatoire dans ce format. Les dates sont enregistrées en UTC et affichées dans le fuseau `Europe/Paris`. Le formulaire refuse une heure locale ambiguë ou inexistante au changement d’heure ; pour choisir une occurrence précise, utilisez un import avec décalage explicite.

## Tester

Depuis `backend` :

```powershell
..\.venv\Scripts\python.exe -m pytest -q
```

Depuis `frontend`, après avoir ajouté Node au `Path` comme ci-dessus :

```powershell
npm.cmd run check
npm.cmd run build
```

## Structure

```text
404relay/
├── backend/
│   ├── app/          API, modèles, schémas, sécurité, services et repositories
│   ├── alembic/      migrations de base de données
│   └── tests/        tests de l’API
├── frontend/src/     interface SvelteKit
├── docs/             architecture et feuille de route
└── .env.example      exemple de configuration sans secrets
```

Pour les choix d’architecture et les parallèles avec NestJS et Next.js, voir [docs/architecture.md](docs/architecture.md).

## Feuille de route

1. **Fondations et brouillons** — réalisé localement.
2. **Authentification, calendrier et import/export** — réalisé localement.
3. **LinkedIn** — OAuth, stockage chiffré des jetons, interface commune aux réseaux et images.
4. **Planification** — approbation explicite, worker indépendant, verrouillage PostgreSQL, historique et simulation.
5. **Mise en ligne** — revue de sécurité, documentation VPS et déploiement sans Docker après validation.

L’intégration LinkedIn utilisera les API officielles et les permissions effectivement disponibles. Les statistiques affichées seront internes ; l’accès aux statistiques ou à la lecture des publications n’est pas présumé. Une publication réelle nécessitera une validation explicite.

## Sécurité et limites actuelles

Cette version est conçue pour un usage local sur `https://relay404.test` ; FastAPI et Vite écoutent uniquement sur `127.0.0.1`. Elle n’est pas prête pour une exposition publique : limitation des tentatives de connexion, nettoyage des sessions expirées et revue de sécurité restent à réaliser. La session expire après 12 heures ; recharger une page renouvelle son jeton CSRF et invalide celui des autres onglets. Les URL d’image ne sont pas encore récupérées ni téléversées.

Pour une future installation HTTPS, `COOKIE_SECURE=true` et `ALLOWED_ORIGINS=https://votre-domaine` devront être définis dans `backend/.env`, sans slash final. Ces réglages ne constituent pas à eux seuls une procédure de déploiement.

## Licence

La licence open source reste à choisir avant publication du dépôt.
