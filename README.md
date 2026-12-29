# 404Relay

**Préparez vos publications sociales, à votre rythme et sur votre propre infrastructure.**

404Relay est une application web en cours de développement, pensée comme une alternative légère à Buffer. Son premier objectif est la gestion de publications pour les profils personnels LinkedIn, avec une architecture ouverte à d’autres réseaux.

> **État du projet : développement local, étape 4.** Les brouillons, le calendrier, l’import/export, la connexion LinkedIn, les images et le worker sont implémentés. Le worker démarre en simulation ; le mode réel est désactivé par défaut. Cette version ne doit pas être exposée sur Internet avant son durcissement.

## Ce qui fonctionne aujourd’hui

- Connexion à un compte administrateur local et déconnexion.
- Création et modification de brouillons avec date souhaitée et URL d’image facultatives.
- Calendrier mensuel à l’heure de Paris. Une date affichée ne déclenche pas de publication.
- Import JSON avec aperçu et confirmation : toutes les entrées deviennent des brouillons.
- Export JSON des brouillons datés ; l’interface indique combien de brouillons sans date ont été exclus.
- Sessions côté serveur, cookie HttpOnly et protection CSRF par origine et jeton.
- Approbation individuelle ou en lot, annulation et historique des tentatives.
- Worker indépendant, simulation par défaut et protection contre les publications en double.
- Connexion LinkedIn OAuth/OpenID Connect, jeton chiffré et alerte d’expiration.
- Images locales privées, réencodées ; transfert volontaire vers LinkedIn sans publication.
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
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload --no-access-log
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

Par défaut, le fichier SQLite `backend/relay404.db` est créé localement et exclu de Git. Pour essayer PostgreSQL, copiez `.env.example` vers `backend/.env`, renseignez `DATABASE_URL`, créez la base et exécutez la migration. Ne versionnez jamais `.env` ni les données locales. La prise en charge concurrente a été vérifiée sur une instance PostgreSQL temporaire.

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

## Configurer LinkedIn

1. Dans LinkedIn Developer, créez une application et activez les produits **Share on LinkedIn** et **Sign In with LinkedIn using OpenID Connect**. Les droits nécessaires sont `w_member_social`, `openid` et `profile` ; leur disponibilité dépend de l’approbation LinkedIn.
2. Ajoutez exactement `https://relay404.test/api/linkedin/callback` dans les URL de redirection OAuth de l’application.
3. Dans le dossier `backend`, lancez `..\.venv\Scripts\python.exe -m app.configure_linkedin`. Saisissez l’identifiant client et le secret demandé sans affichage. La commande conserve la clé de chiffrement existante ou en crée une lors de la première configuration. Ne communiquez jamais ces valeurs.
4. Redémarrez FastAPI, ouvrez **Compte LinkedIn** dans 404Relay et choisissez **Connecter LinkedIn**. Aucun post n’est publié.

La clé `TOKEN_ENCRYPTION_KEY` et le secret client sont stockés dans `backend/.env`, exclu de Git. Sauvegardez la clé hors du dépôt : sa perte rend les jetons stockés indéchiffrables. La rotation de clé n’est pas encore automatisée. Le jeton est chiffré avec Fernet avant stockage ; la clé doit rester séparée de la sauvegarde de la base. La déconnexion retire le compte de l’application mais ne révoque pas l’autorisation côté LinkedIn.

Pour ajouter une image, choisissez un JPEG, PNG ou WebP dans un brouillon (1,5 Mo maximum, 16 millions de pixels). L’image est réencodée en JPEG, sans métadonnées et stockée dans `backend/uploads`, hors de Git. Son transfert vers LinkedIn requiert le bouton explicite **Envoyer l’image à LinkedIn** et ne publie pas de post. LinkedIn traite les images de façon asynchrone et `w_member_social` ne garantit pas la lecture du statut : le succès signifie que le fichier a été transmis, pas que son traitement est terminé. La suppression des fichiers orphelins reste à ajouter.

La version `LINKEDIN_API_VERSION` est configurable. Vérifiez qu’elle est encore prise en charge avant toute utilisation réelle. Les tests automatisés simulent LinkedIn et n’envoient aucun jeton ni image au réseau.

## Approbation et planificateur

Une publication reste un brouillon tant qu’elle n’est pas approuvée explicitement. Dans le tableau de bord, attribuez-lui une date puis choisissez **Approuver**. Les cases permettent aussi d’approuver plusieurs brouillons en une opération atomique. Un brouillon ou une publication approuvée peut être annulé ; les statuts `publishing`, `published`, `cancelled` et `failed` ne sont pas modifiables depuis l’interface.

Pour tester le planificateur **sans publication**, depuis `backend` :

```powershell
..\.venv\Scripts\python.exe -m app.worker
```

Cette commande s’exécute une fois et enregistre dans l’historique une tentative de simulation pour chaque publication approuvée dont l’échéance est passée (100 maximum par passage). Elle ne contacte pas LinkedIn et conserve le statut `approved`. Chaque exécution ajoute une entrée de simulation. Aucun service périodique n’est activé automatiquement.

Le mode réel est protégé par deux conditions : `PUBLISHING_ENABLED=true` dans `backend/.env`, puis l’option `--live` au lancement du worker. Ne les activez qu’après validation explicite et vérification de la configuration LinkedIn. Un éventuel cron ou timer devra appeler le worker depuis le dossier `backend` avec le bon environnement ; sa mise en place attend le déploiement.

Pour éviter les doublons, le worker prend une publication échue par une mise à jour atomique `approved → publishing` et enregistre une tentative avant l’appel réseau. Seule une réponse LinkedIn `201` avec identifiant mène à `published`. En cas de réponse incertaine, le statut devient `failed` et l’historique indique `uncertain`. Si le processus s’interrompt, la publication peut rester `publishing` avec une tentative `pending`. **Aucun de ces cas n’est relancé automatiquement** : vérifiez manuellement LinkedIn avant toute intervention. L’interface ne propose pas de remise en file de ces publications.

Le mode réel refuse une URL d’image non téléversée et une image qui n’a pas été envoyée au compte LinkedIn actuellement connecté. Le traitement distant d’une image reste non vérifiable avec les seules permissions demandées.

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
3. **LinkedIn** — OAuth, stockage chiffré des jetons, interface commune aux réseaux et images : implémenté et testé avec réponses simulées ; validation réelle conditionnée aux accès LinkedIn.
4. **Planification** — approbation explicite, worker indépendant, prise en charge atomique, historique et simulation : implémenté et testé localement avec SQLite, un PostgreSQL temporaire et des réponses LinkedIn simulées.
5. **Mise en ligne** — revue de sécurité, documentation VPS et déploiement sans Docker après validation.

L’intégration LinkedIn utilisera les API officielles et les permissions effectivement disponibles. Les statistiques affichées seront internes ; l’accès aux statistiques ou à la lecture des publications n’est pas présumé. Une publication réelle nécessitera une validation explicite.

## Sécurité et limites actuelles

Cette version est conçue pour un usage local sur `https://relay404.test` ; FastAPI et Vite écoutent uniquement sur `127.0.0.1`. Elle n’est pas prête pour une exposition publique : limitation des tentatives de connexion, nettoyage des sessions expirées et revue de sécurité restent à réaliser. La session expire après 12 heures ; recharger une page renouvelle son jeton CSRF et invalide celui des autres onglets. Les URL d’image importées ne sont pas récupérées : le téléversement LinkedIn concerne les images ajoutées comme fichiers locaux.

Pour une future installation HTTPS, `COOKIE_SECURE=true` et `ALLOWED_ORIGINS=https://votre-domaine` devront être définis dans `backend/.env`, sans slash final. Ces réglages ne constituent pas à eux seuls une procédure de déploiement.

## Licence

La licence open source reste à choisir avant publication du dépôt.
