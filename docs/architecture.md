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
3. Abstraction SocialProvider, OAuth LinkedIn, chiffrement serveur des jetons et images : implémenté, tests simulés.
4. Statuts, approbation explicite, worker séparé avec prise en charge atomique, historique, mode simulation et gestion des résultats incertains sans nouvelle tentative automatique : implémenté et vérifié sur PostgreSQL temporaire.
5. Tests approfondis, durcissement, documentation VPS et configuration Nginx/systemd après validation.

Les statistiques seront internes : le droit LinkedIn `w_member_social` ne donne pas accès aux statistiques ou à la lecture des posts. L’identification du membre nécessite également l’accès OpenID Connect adapté. Les endpoints et versions seront vérifiés lors de l’intégration.

## Repères pour apprendre

FastAPI associe les fonctions Python aux routes et valide automatiquement les entrées avec Pydantic, comme des contrôleurs et DTO NestJS. `Depends` fournit la session à la manière de l’injection de dépendances. SQLAlchemy représente les tables en classes, et Alembic versionne leurs évolutions. Le repository centralise l’accès aux données ; le service porte les règles métier.

SvelteKit utilise des fichiers `+page.svelte` pour les routes, comme Next.js App Router. Les composants compilent la réactivité côté client ; `$state` déclare un état réactif. L’adaptateur statique produit des fichiers servis par Nginx, avec `/api` redirigé vers FastAPI.

Le prototype emploie SQLite par défaut pour faciliter le premier démarrage local ; PostgreSQL reste la cible pour la concurrence et le déploiement. Les dates souhaitées sont stockées en UTC et affichées en Europe/Paris ; elles ne déclenchent aucune publication à ce stade.

## Authentification

Le compte administrateur unique est créé par une commande locale ; son mot de passe est dérivé avec scrypt. Un cookie HttpOnly et SameSite=Strict contient un identifiant de session aléatoire : seule son empreinte est conservée en base. Les requêtes modifiant des données exigent une origine autorisée et un jeton CSRF associé à la session. Le cookie Secure est activable pour HTTPS. Prévoir limitation des tentatives, nettoyage des sessions expirées et revue de sécurité avant toute exposition réseau.

## LinkedIn et images

`SocialProvider` définit le contrat du connecteur ; `LinkedInProvider` gère les échanges officiels. Le bouton de connexion crée un `state` à usage unique et un cookie temporaire SameSite=Lax lié à la session administrateur, afin de valider le retour intersite sans assouplir le cookie de session. L’échange de code et `/v2/userinfo` identifient le membre sans lire ses publications. Le jeton est chiffré avant son stockage et n’est jamais renvoyé au navigateur. La fin de validité est affichée, avec alerte 14 jours avant ; la reconnexion relance OAuth.

L’upload local vérifie le format et les dimensions, réencode sans métadonnées et utilise un nom aléatoire. Le fichier privé peut ensuite être transmis explicitement à l’API Images LinkedIn. Les URL de transfert sont limitées aux domaines LinkedIn attendus et les redirections ne sont pas suivies. La permission d’écriture ne garantit pas la lecture de l’état de traitement. Aucune API de publication n’est implémentée à cette étape.

Le callback OAuth transporte un code temporaire dans son URL : son journal d’accès Nginx est désactivé et FastAPI filtre cette route dans les journaux Uvicorn. Toute future infrastructure doit maintenir cette protection et éviter les journaux contenant des en-têtes Authorization.

## Worker et approbation

Le worker est une commande indépendante, lancée une seule fois. La simulation n’envoie rien et ne change pas les statuts ; le mode réel exige à la fois un indicateur de configuration et un argument de ligne de commande. Une mise à jour conditionnelle en base prend possession d’une publication approuvée et échue ; l’état `publishing` et une tentative `pending` sont validés avant tout appel réseau. Les autres workers ne peuvent plus prendre cette ligne. Les modifications et annulations sont elles aussi conditionnées par le statut, pour éviter les courses avec l’approbation et le worker.

Un succès requiert un `201` et l’identifiant LinkedIn. Un échec avant réseau est enregistré comme `failed` ; une réponse ou exception dont le résultat n’est pas certain est enregistrée `uncertain` avec le post `failed`. Une interruption peut laisser `publishing` / `pending`. Il n’existe aucune relance automatique ou action de réapprobation pour ces états. La prise en charge concurrente a été testée sur SQLite et PostgreSQL temporaire ; des tests complémentaires restent nécessaires avant déploiement.
