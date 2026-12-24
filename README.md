# Site web jeu de société

## Authentification

Lancez `python server.py`, puis ouvrez http://127.0.0.1:8000.
Le serveur exige les variables d'environnement `SDJ_DEMO_PASSWORD` et
`SDJ_CLAIRE_PASSWORD`, chacune avec au moins 8 caractères. Pour une utilisation
locale, un fichier `.env` contenant ces deux variables peut être utilisé ; il est
ignoré par Git et ne doit jamais être publié.

## Déploiement permanent (Render)

Le code est sur GitHub : https://github.com/Nicolass67/soir-de-jeux

Déployé le 24/12/2026 sur Render (plan gratuit, Docker, auto-deploy) :
**https://soir-de-jeux.onrender.com** — service `srv-dcmlup68bjmc738n4ai0`.
Les mots de passe ne sont pas enregistrés dans `render.yaml`. Ce fichier référence
`SDJ_DEMO_PASSWORD` et `SDJ_CLAIRE_PASSWORD` ; configurez leurs valeurs dans les
paramètres du service Render. Chaque push sur `master` redéploie automatiquement.
Le plan gratuit se met en veille après inactivité ; la première visite réveille le service.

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

- `demo` — compte de test pré-rempli (2 jeux personnels, 3 favoris, 1 suppression).
- `Claire` — compte Claire (vide), aucune donnée.

Les mots de passe initiaux sont fournis par les variables d'environnement. Pour un
compte existant, utilisez « Changer le mot de passe » depuis l'écran de connexion.

Sécurité réelle côté serveur : mots de passe PBKDF2-HMAC-SHA256 (100 000 itérations,
sel unique), sessions stockées côté serveur dans un cookie `httpOnly`, blocage après
5 échecs de connexion, en-têtes de sécurité (CSP, nosniff). Le mot de passe se change
depuis l'écran de connexion (mot de passe actuel requis).

**Les anciennes valeurs ayant été publiées dans l'historique Git doivent être révoquées
et remplacées ; ne les réutilisez pas.**

Pour un vrai domaine : déployez `server.py` derrière HTTPS (proxy inverse) — le cookie
devient alors `Secure`. Les données vivent dans `server_data/` (créé au premier lancement).
