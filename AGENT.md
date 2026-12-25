# AGENT.md — Règles pour les agents travaillant sur ce projet

## Projet
Site web « Soir de Jeux » — catalogue de jeux de société.
- Backend : `server.py` (Python, `http.server`), port par défaut 8000 (variable `PORT`).
- Frontend : `index.html`, `assets/js/` (data.js, filters.js, auth.js, app.js), `assets/css/style.css`.
- Hébergement : Render (web service, plan gratuit), repo GitHub `nicolazer/Site-web-jeu-de-societe`.
- Données utilisateurs persistées dans `server_data/` (ignoré par git, synchronisé via GitHub API au démarrage).

## RÈGLE OBLIGATOIRE : tests avant chaque déploiement
**Ne jamais déployer sans avoir lancé la suite de tests et vu qu'elle passe.**
```powershell
python -m pytest tests/ -q
```
Doit retourner `0` (tous les tests passent). Si un test échoue, corriger le code (pas le test, sauf si le test est manifestement faux) et relancer jusqu'au vert.
La suite couvre :
- `tests/test_contract.py` : invariants des données, filtres, HTML/CSS, intégrité.
- `tests/test_unit.py` : fonctions de `server.py`, hash des mots de passe, helpers.
- `tests/test_e2e.py` : démarre un serveur isolé (port 18099) et teste login, state, search, logout, version.

## Déploiement
1. Lancer les tests → doivent passer.
2. Commit + push sur `main` (pas de branche séparée).
3. Déployer sur Render via API (`POST https://api.render.com/v1/services/{id}/deploy`) ou en redémarrant le service.
4. Vérifier que le site répond (HTTP 200) après déploiement.

## Autres règles
- Ne pas modifier les mots de passe en dur : ils sont dans les variables d'environnement `SDJ_DEMO_PASSWORD` et `SDJ_CLAIRE_PASSWORD` (pas dans le code).
- Ne jamais committer `.env`, `server_data/`, `tunnel.log`, `tunnel.err`, `__pycache__/`.
- Les utilisateurs sont séparés : `demo` et `Claire` ont chacun leur propre `server_data/` isolé.
- Les jeux de démonstration (50 jeux) sont dans `assets/js/data.js` et ne doivent pas être modifiés sans accord explicite.
- Les catégories valides sont : Stratégie, Familial, Abstrait, Ambiance, Coopératif, Bluff, Fantastique, Science-fiction, Historique, Animaux, Aventure.
- Ne pas ajouter de champs `type`, `theme`, `cooperative`, `hasard` — ils ont été supprimés.
- La recherche externe utilise l'API The Board Game Database (quota 250 req/sem). Ne pas dépasser ce quota en tests.
- Le fichier `AGENT.md` doit être mis à jour si les règles changent.
