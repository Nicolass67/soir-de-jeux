# Site web jeu de société

## Authentification

Lancez `python server.py`, puis ouvrez http://127.0.0.1:8000.

## Déploiement permanent (Render)

Le code est sur GitHub : https://github.com/Nicolass67/soir-de-jeux

Déploiement Render (gratuit, hors PC, URL permanente `https://soir-de-jeux.onrender.com`) :
1. Crée un compte gratuit sur https://render.com (email + mot de passe).
2. Dashboard → **New** → **Blueprint** → choisis le dépôt `soir-de-jeux` → Render lit
   `render.yaml` (Docker, plan free) → **Apply**.
3. Le service démarre sur `https://soir-de-jeux.onrender.com` avec les comptes
   `demo` / `demo2026` et `vierge` / `vierge2026` (variables d'environnement du blueprint).

Alternative sans cliquer : donne la clé API Render (Account Settings → API Key) et le
service est créé par API. Le plan gratuit se met en veille après inactivité ; le
redémarrage est automatique à la première visite.

## Hébergement sur Internet (tunnel Cloudflare — temporaire)

`powershell -ExecutionPolicy Bypass -File lancer-tunnel.ps1` démarre le serveur puis un
tunnel Cloudflare gratuit (sans compte) et affiche l'URL publique
`https://....trycloudflare.com`. L'URL est aléatoire et temporaire : elle disparaît dès
que l'ordinateur ou le script est arrêté. Pour un vrai nom de domaine, il faudra un
tunnel nommé Cloudflare (compte gratuit) ou un hébergement permanent — voir
`lancer-tunnel.ps1`. Ngrok n'a pas été utilisé : sa configuration locale est rejetée
par la version installée (erreur « unknown version '3' »).

Deux comptes, chacun avec ses propres données (jeux ajoutés, favoris, suppressions) :

- `demo` / `demo2026` — compte de test pré-rempli (2 jeux personnels, 3 favoris, 1 suppression).
- `vierge` / `vierge2026` — compte vierge, aucune donnée.

Sécurité réelle côté serveur : mots de passe PBKDF2-HMAC-SHA256 (100 000 itérations,
sel unique), sessions stockées côté serveur dans un cookie `httpOnly`, blocage après
5 échecs de connexion, en-têtes de sécurité (CSP, nosniff). Le mot de passe se change
depuis l'écran de connexion (mot de passe actuel requis).

Pour un vrai domaine : déployez `server.py` derrière HTTPS (proxy inverse) — le cookie
devient alors `Secure`. Les données vivent dans `server_data/` (créé au premier lancement).
