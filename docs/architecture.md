# Architecture et feuille de route

## Arborescence cible

```text
backend/
  app/         API, schémas, modèles, services, repositories
  alembic/     migrations de base de données
  tests/       tests unitaires et d’intégration
frontend/src/  routes et composants SvelteKit
docs/          architecture et exploitation
```

1. Fondations : brouillons persistés, API documentée, interface locale et première migration (réalisé).
2. Authentification privée locale, CSRF, calendrier, modification et import/export avec aperçu ; tous les imports restent en brouillon (réalisé localement).
3. Abstraction SocialProvider, OAuth LinkedIn, chiffrement serveur des jetons et images.
4. Statuts, approbation explicite, worker séparé avec verrouillage PostgreSQL, historique, mode simulation et gestion des résultats incertains sans nouvelle tentative automatique.
5. Tests approfondis, durcissement, documentation VPS et configuration Nginx/systemd après validation.

Les statistiques seront internes : le droit LinkedIn `w_member_social` ne donne pas accès aux statistiques ou à la lecture des posts. L’identification du membre nécessite également l’accès OpenID Connect adapté. Les endpoints et versions seront vérifiés lors de l’intégration.

## Repères pour apprendre

FastAPI associe les fonctions Python aux routes et valide automatiquement les entrées avec Pydantic, comme des contrôleurs et DTO NestJS. `Depends` fournit la session à la manière de l’injection de dépendances. SQLAlchemy représente les tables en classes, et Alembic versionne leurs évolutions. Le repository centralise l’accès aux données ; le service porte les règles métier.

SvelteKit utilise des fichiers `+page.svelte` pour les routes, comme Next.js App Router. Les composants compilent la réactivité côté client ; `$state` déclare un état réactif. L’adaptateur statique produit des fichiers servis par Nginx, avec `/api` redirigé vers FastAPI.

Le prototype emploie SQLite par défaut pour faciliter le premier démarrage local ; PostgreSQL reste la cible pour la concurrence et le déploiement. Les dates souhaitées sont stockées en UTC et affichées en Europe/Paris ; elles ne déclenchent aucune publication à ce stade.

## Authentification

Le compte administrateur unique est créé par une commande locale ; son mot de passe est dérivé avec scrypt. Un cookie HttpOnly et SameSite=Strict contient un identifiant de session aléatoire : seule son empreinte est conservée en base. Les requêtes modifiant des données exigent une origine autorisée et un jeton CSRF associé à la session. Le cookie Secure est activable pour HTTPS. Prévoir limitation des tentatives, nettoyage des sessions expirées et revue de sécurité avant toute exposition réseau.
