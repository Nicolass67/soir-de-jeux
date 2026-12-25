#!/usr/bin/env python3
"""Serveur applicatif de Soir de Jeux — authentification réelle, données par compte.

Lancez avec :  python server.py
Puis ouvrez http://127.0.0.1:8000

Comptes créés au premier lancement. Les mots de passe initiaux sont lus depuis
SDJ_DEMO_PASSWORD et SDJ_CLAIRE_PASSWORD. Aucun mot de passe par défaut
n'est enregistré dans le code.

Sécurité : mots de passe PBKDF2-HMAC-SHA256 (100 000 itérations, sel unique),
sessions côté serveur dans un cookie httpOnly, blocage après 5 échecs de
connexion, en-têtes de sécurité. En production, servez ce serveur derrière
HTTPS (proxy inverse) : le cookie reçoit alors le flag Secure.
"""
import base64
import difflib
import hashlib
import hmac
import json
import os
import re
import secrets
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(ROOT, "server_data")
USERS_FILE = os.path.join(DATA_DIR, "users.json")
SESSIONS = {}  # token -> (username, expires_at)
FAILED = {}    # ip -> (count, locked_until)
MAX_FAILED = 5
LOCK_SECONDS = 30
SESSION_SECONDS = 7 * 24 * 60 * 60
START_TIME = time.time()
DEPLOYED_COMMIT = os.environ.get("RENDER_GIT_COMMIT", "").strip()
if not DEPLOYED_COMMIT:
    try:
        with open(os.path.join(ROOT, "version.txt"), encoding="utf-8") as _vf:
            DEPLOYED_COMMIT = _vf.read().strip()
    except Exception:
        DEPLOYED_COMMIT = ""


def _image_to_data_uri(url):
    """Convertit une URL d'image en data URI base64 (téléchargée au serveur).
    Retourne l'URL d'origine si le téléchargement échoue."""
    if not url or not isinstance(url, str):
        return url
    if url.startswith("data:image/"):
        return url
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "SoirDeJeux/1.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            ct = resp.headers.get_content_type() or "image/jpeg"
            if not ct.startswith("image/"):
                return url
            raw = resp.read()
            if len(raw) > 2_000_000:
                return url
            return f"data:{ct};base64," + base64.b64encode(raw).decode("ascii")
    except Exception:
        return url


def check_github_update():
    """Compare le commit déployé au dernier commit GitHub (branche master).
    Retourne True si GitHub a un commit plus récent que celui déployé."""
    try:
        req = urllib.request.Request(
            "https://api.github.com/repos/Nicolass67/soir-de-jeux/commits?per_page=1",
            headers={"User-Agent": "SoirDeJeux/1.0", "Accept": "application/vnd.github+json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if not data:
            return False, ""
        sha = data[0].get("sha", "")
        date_str = data[0].get("commit", {}).get("committer", {}).get("date", "")
        # Comparaison par SHA si disponible
        if DEPLOYED_COMMIT and sha and sha != DEPLOYED_COMMIT and not sha.startswith(DEPLOYED_COMMIT) and not DEPLOYED_COMMIT.startswith(sha):
            return True, sha
        # Comparaison par date : commit après le démarrage du serveur = nouvelle version
        if date_str:
            try:
                from datetime import datetime, timezone
                commit_time = datetime.fromisoformat(date_str.replace("Z", "+00:00")).timestamp()
                if commit_time > START_TIME:
                    return True, sha
            except Exception:
                pass
        return False, sha
    except Exception:
        return False, ""


def load_env_file():
    """Charge les deux variables depuis un .env local, si présent."""
    path = os.path.join(ROOT, ".env")
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            key, separator, value = line.strip().partition("=")
            key = key.strip()
            if separator and key in {"SDJ_DEMO_PASSWORD", "SDJ_CLAIRE_PASSWORD"}:
                os.environ.setdefault(key, value.strip())


def required_password(env_name):
    password = os.environ.get(env_name, "")
    if len(password) < 8:
        raise RuntimeError(
            f"{env_name} doit être défini avec au moins 8 caractères ; "
            "aucun mot de passe par défaut n'est utilisé."
        )
    return password


load_env_file()


def hash_password(password, salt_hex, iterations=100_000):
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), iterations)
    return digest.hex()


def make_user(password):
    salt = secrets.token_hex(16)
    return {
        "salt": salt,
        "iterations": 100_000,
        "hash": hash_password(password, salt),
    }


def check_password(password, user):
    try:
        candidate = hash_password(password, user["salt"], user["iterations"])
    except Exception:
        return False
    return hmac.compare_digest(candidate, user["hash"])


def seed_demo_state():
    return {
        "customGames": [
            {
                "id": "perso-demo-1", "titre": "La Nuit des Lunes",
                "description": "Un jeu de bluff sous les étoiles, ajouté par le compte de démonstration.",
                "nbJoueursMin": 3, "nbJoueursMax": 6, "ageMin": 10,
                "dureeMin": 45, "dureeMax": 75, "categorie": "Bluff", "difficulte": 3, "noteMoyenne": 4.1,
                "popularite": 55, "annee": 2024, "editeur": "Démo Éditions",
            },
            {
                "id": "perso-demo-2", "titre": "Cartes du Capitaine",
                "description": "Navigation et répartitions de cartes pour trois à cinq marins.",
                "nbJoueursMin": 3, "nbJoueursMax": 5, "ageMin": 8,
                "dureeMin": 30, "dureeMax": 45, "categorie": "Familial", "difficulte": 2, "noteMoyenne": 3.9,
                "popularite": 48, "annee": 2023, "editeur": "Démo Éditions",
            },
        ],
        "favorites": ["jeu-01", "jeu-02", "perso-demo-1"],
        "hiddenIds": ["jeu-50"],
    }


def load_users():
    os.makedirs(DATA_DIR, exist_ok=True)
    demo_password = required_password("SDJ_DEMO_PASSWORD")
    claire_password = required_password("SDJ_CLAIRE_PASSWORD")
    if os.path.exists(USERS_FILE):
        try:
            with open(USERS_FILE, encoding="utf-8") as fh:
                users = json.load(fh)
            if not isinstance(users, dict):
                users = {}
        except (OSError, ValueError):
            if os.path.exists(USERS_FILE):
                os.replace(USERS_FILE, USERS_FILE + ".bak")
            users = {}
        changed = False
        if "demo" not in users:
            users["demo"] = make_user(demo_password)
            changed = True
        if "Claire" not in users:
            users["Claire"] = make_user(claire_password)
            changed = True
        if changed:
            with open(USERS_FILE, "w", encoding="utf-8") as fh:
                json.dump(users, fh, ensure_ascii=False, indent=2)
        # Si les fichiers d'état ont disparu (ex : après un déploiement),
        # on les recrée sans toucher aux données existantes.
        if not os.path.exists(state_path("demo")):
            write_state("demo", seed_demo_state())
        if not os.path.exists(state_path("Claire")):
            write_state("Claire", {"customGames": [], "favorites": [], "hiddenIds": []})
        try:
            _sync_states_from_github()
        except Exception:
            pass
        return users
    users = {
        "demo": make_user(demo_password),
        "Claire": make_user(claire_password),
    }
    with open(USERS_FILE, "w", encoding="utf-8") as fh:
        json.dump(users, fh, ensure_ascii=False, indent=2)
    # Initialisation des fichiers d'état : la démo reçoit ses jeux de test,
    # Claire démarre vide. Les deux fichiers sont distincts.
    if not os.path.exists(state_path("demo")):
        write_state("demo", seed_demo_state())
    if not os.path.exists(state_path("Claire")):
        write_state("Claire", {"customGames": [], "favorites": [], "hiddenIds": []})
    # Restaure les états depuis GitHub (survit aux déploiements)
    try:
        _sync_states_from_github()
    except Exception:
        pass
    return users


def save_users(users):
    with open(USERS_FILE, "w", encoding="utf-8") as fh:
        json.dump(users, fh, indent=2)


def state_path(username):
    return os.path.join(DATA_DIR, "state_" + username + ".json")


# --- Persistance GitHub : les états sont sauvegardés sur la branche « data » ---
# Le filesystem de Render est éphémère : chaque déploiement réinitialise /app.
# On pousse donc les fichiers d'état sur GitHub à chaque modification, et on
# les restaure au démarrage. Cela évite la perte du catalogue après deploy.
_GITHUB_REPO = "Nicolass67/soir-de-jeux"
_GITHUB_BRANCH = "data"
_GITHUB_STATE_FILE = "states.json"


def _github_token():
    return os.environ.get("SDJ_GITHUB_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""


def _load_states_from_github():
    """Retourne dict {username: state} depuis GitHub, ou None si indispo."""
    token = _github_token()
    if not token:
        return None
    try:
        req = urllib.request.Request(
            f"https://api.github.com/repos/{_GITHUB_REPO}/contents/{_GITHUB_STATE_FILE}?ref={_GITHUB_BRANCH}",
            headers={"Authorization": f"Bearer {token}", "User-Agent": "SoirDeJeux/1.0", "Accept": "application/vnd.github+json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        import base64 as _b64
        content = _b64.b64decode(data["content"]).decode("utf-8")
        return json.loads(content)
    except Exception:
        return None


def _save_states_to_github(states):
    """Pousse states.json sur GitHub (branch data). Silencieux si erreur."""
    token = _github_token()
    if not token:
        return
    try:
        import base64 as _b64
        payload = {
            "branch": _GITHUB_BRANCH,
            "message": "Mise à jour des états (auto)",
            "content": _b64.b64encode(json.dumps(states, ensure_ascii=False, indent=2).encode("utf-8")).decode("ascii"),
        }
        # Vérifie si le fichier existe pour passer le sha
        try:
            req_get = urllib.request.Request(
                f"https://api.github.com/repos/{_GITHUB_REPO}/contents/{_GITHUB_STATE_FILE}?ref={_GITHUB_BRANCH}",
                headers={"Authorization": f"Bearer {token}", "User-Agent": "SoirDeJeux/1.0", "Accept": "application/vnd.github+json"},
            )
            with urllib.request.urlopen(req_get, timeout=5) as r:
                existing = json.loads(r.read().decode("utf-8"))
                payload["sha"] = existing["sha"]
        except Exception:
            pass
        req = urllib.request.Request(
            f"https://api.github.com/repos/{_GITHUB_REPO}/contents/{_GITHUB_STATE_FILE}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": f"Bearer {token}", "User-Agent": "SoirDeJeux/1.0", "Accept": "application/vnd.github+json", "Content-Type": "application/json"},
            method="PUT",
        )
        urllib.request.urlopen(req, timeout=5).read()
    except Exception:
        pass


def _sync_states_from_github():
    """Restaure les états locaux depuis GitHub au démarrage (si dispo).
    Retourne True si un état a été restauré."""
    states = _load_states_from_github()
    if not states or not isinstance(states, dict):
        return False
    restored = False
    for username, state in states.items():
        if username not in ("demo", "Claire"):
            continue
        try:
            write_state(username, state)
            restored = True
        except Exception:
            pass
    return restored


SEED_IDS = [f"jeu-{i:02d}" for i in range(1, 51)]


def enforce_claire_state(state):
    """Le compte Claire est vierge : aucun jeu de démo n'y apparaît."""
    hidden = list(state.get("hiddenIds") or [])
    for game_id in SEED_IDS:
        if game_id not in hidden:
            hidden.append(game_id)
    return {"customGames": state.get("customGames") or [], "favorites": state.get("favorites") or [], "hiddenIds": hidden}


def read_state(username):
    path = state_path(username)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            state = json.load(fh)
    else:
        state = {"customGames": [], "favorites": [], "hiddenIds": []}
    if username.lower() == "claire":
        return enforce_claire_state(state)
    return state


def write_state(username, state):
    with open(state_path(username), "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=2)
    # Pousse sur GitHub pour survivre aux déploiements
    try:
        import threading
        def _push():
            states = {}
            for u in ("demo", "Claire"):
                p = state_path(u)
                if os.path.exists(p):
                    try:
                        with open(p, encoding="utf-8") as fh:
                            states[u] = json.load(fh)
                    except Exception:
                        pass
            _save_states_to_github(states)
        threading.Thread(target=_push, daemon=True).start()
    except Exception:
        pass


def client_ip(handler):
    return handler.client_address[0]


def is_locked(ip):
    entry = FAILED.get(ip)
    return bool(entry and time.time() < entry[1])


def record_failure(ip):
    count, _ = FAILED.get(ip, (0, 0))
    count += 1
    if count >= MAX_FAILED:
        FAILED[ip] = (0, time.time() + LOCK_SECONDS)
    else:
        FAILED[ip] = (count, 0)


def cookie_token(handler):
    raw = handler.headers.get("Cookie", "")
    for part in raw.split(";"):
        if part.strip().startswith("sdj_session="):
            return part.strip()[len("sdj_session="):]
    return None


def session_user(handler):
    token = cookie_token(handler)
    if not token or token not in SESSIONS:
        return None
    username, expires = SESSIONS[token]
    if time.time() >= expires:
        SESSIONS.pop(token, None)
        return None
    return username


WIKI_UA = {"User-Agent": "SoirDeJeux/1.0 (contact: local)"}


_WIKI_LAST_CALL = [0.0]


def _wiki_get(url, timeout=8):
    """GET JSON Wikipédia avec retries sur 429/503 (backoff exponentiel).

    Un délai minimal de 0,4 s entre appels évite les blocages 429.
    """
    for attempt in range(4):
        # Respect du délai minimal entre appels Wikipédia.
        elapsed = time.time() - _WIKI_LAST_CALL[0]
        if elapsed < 0.4:
            time.sleep(0.4 - elapsed)
        _WIKI_LAST_CALL[0] = time.time()
        req = urllib.request.Request(url, headers=WIKI_UA)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 503) and attempt < 3:
                retry_after = exc.headers.get("Retry-After")
                try:
                    delay = min(float(retry_after), 6.0) if retry_after else 2.0 * (attempt + 1)
                except ValueError:
                    delay = 2.0 * (attempt + 1)
                time.sleep(delay)
                continue
            raise
    raise RuntimeError("Wikipédia indisponible")


def _parse_range(text):
    if not text:
        return None, None
    nums = re.findall(r"\d+", text.replace(",", "."))
    if not nums:
        return None, None
    vals = [int(n) for n in nums if int(n) <= 2000]
    if not vals:
        return None, None
    return min(vals), max(vals)


def _infobox_field(wikitext, labels):
    for label in labels:
        m = re.search(
            r"\|\s*" + re.escape(label) + r"\s*=\s*([^\n\r|]+)",
            wikitext, re.IGNORECASE,
        )
        if m:
            return m.group(1).strip().strip("[]").strip()
    return None


def _map_type_theme(text):
    t = text.lower()
    if "bluff" in t or "deception" in t:
        return "Bluff"
    if "cooperative" in t or "coopératif" in t:
        return "Coopératif"
    if "party" in t or "ambiance" in t or "social" in t:
        return "Ambiance"
    if "strategy" in t or "stratégie" in t or "wargame" in t or "military" in t or "tactics" in t or "economic" in t or "civilization" in t:
        return "Stratégie"
    if "family" in t or "familial" in t:
        return "Familial"
    if "fantasy" in t or "fantastique" in t or "magic" in t:
        return "Fantastique"
    if "science-fiction" in t or "sci-fi" in t or "science fiction" in t or "science" in t:
        return "Science-fiction"
    if "historical" in t or "history" in t or "historique" in t:
        return "Historique"
    if "animal" in t or "zoo" in t:
        return "Animaux"
    if "adventure" in t or "aventure" in t:
        return "Aventure"
    if "abstract" in t or "abstrait" in t:
        return "Abstrait"
    return ""


_SEARCH_CACHE = {}


def _is_board_game_text(text):
    t = text.lower()
    return any(k in t for k in ("board game", "jeu de société", "tabletop", "jeu de plateau"))


def _enrich_candidate(lang, title):
    """Récupère la description et l'infobox d'un article Wikipédia.

    Retourne (candidate, score) : le score mesure à quel point l'article
    ressemble à un jeu de société (infobox joueurs/durée, mots-clés).
    """
    candidate = {"titre": title, "source": f"https://{lang}.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"}
    score = 0
    wt = ""
    try:
        # Un seul appel : extrait + wikitext (infobox) dans la même réponse.
        p2 = urllib.parse.urlencode({
            "action": "query", "prop": "extracts|revisions", "titles": title,
            "explaintext": "1", "exintro": "1", "rvprop": "content", "rvslots": "main",
            "format": "json", "formatversion": "2",
        })
        pages = _wiki_get(f"https://{lang}.wikipedia.org/w/api.php?{p2}").get("query", {}).get("pages", [])
        if pages:
            if pages[0].get("extract"):
                candidate["description"] = pages[0]["extract"][:600]
            revisions = pages[0].get("revisions", [])
            if revisions:
                wt = revisions[0].get("*", "")
                if not wt:
                    wt = revisions[0].get("slots", {}).get("main", {}).get("content", "")
    except Exception:
        pass
    try:
        # Joueurs : champ unique (« 3-4 ») ou champs séparés (joueurs mini/maxi).
        players_min = _infobox_field(wt, ["joueurs mini", "Nombre de joueurs (min)", "joueurs minimum", "Min. joueurs"])
        players_max = _infobox_field(wt, ["joueurs maxi", "Nombre de joueurs (max)", "joueurs maximum", "Max. joueurs"])
        if players_min or players_max:
            lo = _parse_range(players_min)[0] if players_min else None
            hi = _parse_range(players_max)[0] if players_max else None
            if lo is not None or hi is not None:
                candidate["nbJoueursMin"] = lo if lo is not None else hi
                candidate["nbJoueursMax"] = hi if hi is not None else lo
                score += 2
        else:
            players = _infobox_field(wt, ["Players", "Nombre de joueurs", "Joueurs", "joueurs", "nombre_joueurs", "Nombre de joueurs (base)"])
            if players:
                lo, hi = _parse_range(players)
                if lo is not None:
                    candidate["nbJoueursMin"] = lo
                    candidate["nbJoueursMax"] = hi if hi is not None else lo
                    score += 2
        duration = _infobox_field(wt, ["Playing time", "Durée", "Durée de partie", "duree", "Durée (minutes)", "Temps de jeu"])
        if duration:
            lo, hi = _parse_range(duration)
            if lo is not None:
                candidate["dureeMin"] = lo
                candidate["dureeMax"] = hi if hi is not None else lo
                score += 2
        year = _infobox_field(wt, ["Year", "Année", "First published", "Première publication", "Année de parution", "Publication", "Année"])
        if year:
            m = re.search(r"(19|20)\d{2}", year)
            if m:
                candidate["annee"] = int(m.group(0))
        publisher = _infobox_field(wt, ["Publisher", "Éditeur", "Editor"])
        if publisher and not publisher.startswith("{{") and "[[" not in publisher:
            candidate["editeur"] = re.sub(r"\[\[|\]\]", "", publisher)[:80]
        if "annee" not in candidate and candidate.get("description"):
            m = re.search(
                r"(?:first published|published|cré[ée] en|cré[ée]é en|sorti en|mis en vente en|paru en|cré[ée]e en) (19|20)\d{2}",
                candidate["description"], re.IGNORECASE,
            )
            if m:
                candidate["annee"] = int(re.search(r"(19|20)\d{2}", m.group(0)).group(0))
    except Exception:
        pass
    text = (candidate.get("description", "") + " " + title).lower()
    if _is_board_game_text(text):
        score += 2
    cat = _map_type_theme(text)
    if cat:
        candidate["categorie"] = cat
    if candidate.get("dureeMin") and candidate["dureeMin"] >= 90:
        candidate["difficulte"] = 4
    elif candidate.get("dureeMin") and candidate["dureeMin"] >= 60:
        candidate["difficulte"] = 3
    return candidate, score



def _bgg_fetch(url, attempts=2):
    """GET XML BoardGameGeek (API officielle xmlapi2).

    La clé API (gratuite sur boardgamegeek.com/using_the_xml_api) se
    configure via la variable d'environnement BGG_API_KEY ; sans clé,
    l'API répond 401 et la recherche bascule sur Wikipédia.
    """
    headers = {
        "User-Agent": "SoirDeJeux/1.0 (contact: local)",
        "Accept": "application/xml, text/xml",
    }
    if os.environ.get("BGG_API_KEY"):
        headers["X-API-Key"] = os.environ["BGG_API_KEY"]
    req = urllib.request.Request(url, headers=headers)
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return ET.fromstring(resp.read().decode("utf-8", "replace"))
        except Exception:
            if attempt + 1 < attempts:
                time.sleep(1.5)
            else:
                raise


def _bgg_text(elem):
    return (elem.text or "").strip() if elem is not None else ""


def _bgg_search(query):
    """Recherche fiable sur BoardGameGeek (base mondiale de jeux de société).

    Retourne des fiches pré-remplies classées par popularité (meilleur rang
    BGG en premier). [] si BGG est injoignable ou ne trouve rien.
    """
    try:
        root = _bgg_fetch(
            "https://boardgamegeek.com/xmlapi2/search?query="
            + urllib.parse.quote_plus(query)
            + "&type=boardgame&exact=0"
        )
    except Exception:
        return []
    ids = []
    for game in root.iter("boardgame"):
        gid = game.get("id")
        if gid and gid not in ids:
            ids.append(gid)
    if not ids:
        return []
    try:
        detail = _bgg_fetch(
            "https://boardgamegeek.com/xmlapi2/thing?id="
            + ",".join(ids[:8])
            + "&stats=1&verbose=1"
        )
    except Exception:
        return []
    candidates = []
    for game in detail.iter("game"):
        names = [n for n in game.iter("name") if n.get("sortprimary") == "1"]
        name = _bgg_text(names[0]) if names else _bgg_text(next(iter(game.iter("name")), None))
        if not name:
            continue
        candidate = {"titre": name, "source": "https://boardgamegeek.com/boardgame/" + str(game.get("id"))}
        for tag, key in (("minplayers", "nbJoueursMin"), ("maxplayers", "nbJoueursMax"),
                         ("minplaytime", "dureeMin"), ("maxplaytime", "dureeMax")):
            value = _bgg_text(next(game.iter(tag), None))
            if value.isdigit():
                candidate[key] = int(value)
        year = _bgg_text(next(game.iter("yearpublished"), None))
        if year.isdigit():
            candidate["annee"] = int(year)
        desc = _bgg_text(next(game.iter("description"), None))
        if desc:
            candidate["description"] = re.sub(r"<[^>]+>", " ", desc)[:600]
        image = _bgg_text(next(game.iter("image"), None))
        if image:
            candidate["image"] = image
        categories = [c.get("value", "") for c in game.iter("category")]
        mechanics = [m.get("value", "") for m in game.iter("mechanic")]
        if categories or mechanics:
            cat = _map_type_theme(" ".join(categories + mechanics))
            if cat:
                candidate["categorie"] = cat
        publisher = next(
            (p.get("value", "") for p in game.iter("link") if p.get("type") == "publisher"),
            "",
        )
        if publisher:
            candidate["editeur"] = publisher[:80]
        if candidate.get("dureeMin") and candidate["dureeMin"] >= 90:
            candidate["difficulte"] = 4
        elif candidate.get("dureeMin") and candidate["dureeMin"] >= 60:
            candidate["difficulte"] = 3
        # Tri par rang BGG (plus populaire d'abord), 9999 = sans rang.
        rank = 9999
        for rank_elem in game.iter("rank"):
            if rank_elem.get("type") == "boardgame":
                value = rank_elem.get("value")
                if value and value.isdigit():
                    rank = int(value)
                break
        candidates.append((rank, candidate))
    candidates.sort(key=lambda pair: pair[0])
    return [candidate for _, candidate in candidates[:5]]


def search_board_games(query):
    """Recherche via The Board Game Database.

    Utilise https://api.theboardgamedb.com/v1/search puis /v1/games/ID.
    Les réponses sont mises en cache sur disque (server_data/tbgdb_cache.json)
    pour ne pas dépasser la limite de 250 req/semaine.
    """
    key = query.strip().lower()
    cached = _SEARCH_CACHE.get(key)
    if cached and time.time() - cached[0] < 600:
        return cached[1]
    cache_file = os.path.join(DATA_DIR, "tbgdb_cache.json")
    os.makedirs(DATA_DIR, exist_ok=True)
    def _load_disk():
        try:
            with open(cache_file, encoding="utf-8") as fh:
                return json.load(fh)
        except Exception:
            return {}
    def _save_disk(d):
        try:
            tmp = cache_file + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(d, fh)
            os.replace(tmp, cache_file)
        except Exception:
            pass
    def _fetch(url):
        disk = _load_disk()
        if url in disk:
            return disk[url]
        req = urllib.request.Request(url, headers={"User-Agent": "SoirDeJeux/1.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        disk[url] = data
        _save_disk(disk)
        return data
    try:
        search_url = "https://api.theboardgamedb.com/v1/search?q=" + urllib.parse.quote(query.strip()) + "&lang=fr"
        payload = _fetch(search_url)
    except Exception:
        _SEARCH_CACHE[key] = (time.time(), [])
        return []
    entries = payload.get("data") or []
    if not entries:
        _SEARCH_CACHE[key] = (time.time(), [])
        return []
    chosen = None
    for e in entries:
        if e.get("kind") == "expansion":
            continue
        nm = (e.get("name") or "").strip().lower()
        onm = (e.get("originalName") or "").strip().lower()
        if nm == key or onm == key:
            chosen = e
            break
    if chosen is None:
        for e in entries:
            if e.get("kind") != "expansion":
                chosen = e
                break
    if chosen is None:
        _SEARCH_CACHE[key] = (time.time(), [])
        return []
    gid = chosen.get("id")
    if not gid:
        _SEARCH_CACHE[key] = (time.time(), [])
        return []
    try:
        detail = _fetch(f"https://api.theboardgamedb.com/v1/games/{gid}?lang=fr")
        d = detail.get("data") or {}
    except Exception:
        d = None
    if not d:
        cand = {"titre": chosen.get("name") or chosen.get("originalName") or query.strip(), "source": "https://theboardgamedb.com/fr"}
        if isinstance(chosen.get("yearPublished"), int):
            cand["annee"] = chosen["yearPublished"]
        pl = chosen.get("players") or {}
        if isinstance(pl.get("min"), int):
            cand["nbJoueursMin"] = pl["min"]
        if isinstance(pl.get("max"), int):
            cand["nbJoueursMax"] = pl["max"]
        if isinstance(chosen.get("image"), str) and chosen["image"].strip():
            img = chosen["image"].strip()
            if img.startswith("/"):
                img = "https://api.theboardgamedb.com" + img
            cand["image"] = _image_to_data_uri(img)
        r = chosen.get("rating") or {}
        if isinstance(r, dict) and isinstance(r.get("average"), (int, float)):
            cand["noteMoyenne"] = round(r["average"] / 2.0, 1)
        if isinstance(chosen.get("overallRank"), int):
            rank = chosen["overallRank"]
            if rank <= 10:
                cand["popularite"] = 100
            elif rank <= 50:
                cand["popularite"] = 90
            elif rank <= 100:
                cand["popularite"] = 80
            elif rank <= 500:
                cand["popularite"] = 60
            elif rank <= 1000:
                cand["popularite"] = 40
            else:
                cand["popularite"] = 20
        _SEARCH_CACHE[key] = (time.time(), [cand])
        return [cand]
    cand = {"titre": d.get("name") or d.get("originalName") or chosen.get("name") or query.strip(), "source": "https://theboardgamedb.com/fr"}
    if isinstance(d.get("yearPublished"), int):
        cand["annee"] = d["yearPublished"]
    pl = d.get("players") or {}
    if isinstance(pl.get("min"), int):
        cand["nbJoueursMin"] = pl["min"]
    if isinstance(pl.get("max"), int):
        cand["nbJoueursMax"] = pl["max"]
    desc = None
    for k in ("description", "descriptionFr", "description_fr"):
        v = d.get(k)
        if isinstance(v, str) and v.strip():
            desc = v.strip()
            break
    if desc:
        cleaned = "".join(ch for ch in desc if ch not in "\x00\x01\x02\x03\x04\x05\x06\x07\x08\x0b\x0c\x0e\x0f\x10\x11\x12\x13\x14\x15\x16\x17\x18\x19\x1a\x1b\x1c\x1d\x1e\x1f" and ord(ch) not in (0x200b, 0x200c, 0x200d, 0x200e, 0x200f, 0x2028, 0x2029, 0xfeff) and not (0xfe00 <= ord(ch) <= 0xfe0f))
        cleaned = cleaned.replace("\r", " ").replace("\n", " ").strip()
        cleaned = re.sub(r"\s+", " ", cleaned)
        if cleaned:
            cand["description"] = cleaned[:600]
    pt = d.get("playtime") or {}
    if isinstance(pt, dict):
        if isinstance(pt.get("min"), int) and pt["min"] > 0:
            cand["dureeMin"] = pt["min"]
        if isinstance(pt.get("max"), int) and pt["max"] > 0:
            cand["dureeMax"] = pt["max"]
        if "dureeMin" not in cand and "dureeMax" not in cand:
            pass
        elif "dureeMin" in cand and "dureeMax" not in cand:
            cand["dureeMax"] = cand["dureeMin"]
        elif "dureeMax" in cand and "dureeMin" not in cand:
            cand["dureeMin"] = cand["dureeMax"]
    if isinstance(d.get("minAge"), int) and d["minAge"] >= 0:
        cand["ageMin"] = d["minAge"]
    r = d.get("rating") or {}
    if isinstance(r, dict) and isinstance(r.get("average"), (int, float)):
        cand["noteMoyenne"] = round(r["average"] / 2.0, 1)
    if isinstance(d.get("overallRank"), int):
        rank = d["overallRank"]
        if rank <= 10:
            cand["popularite"] = 100
        elif rank <= 50:
            cand["popularite"] = 90
        elif rank <= 100:
            cand["popularite"] = 80
        elif rank <= 500:
            cand["popularite"] = 60
        elif rank <= 1000:
            cand["popularite"] = 40
        else:
            cand["popularite"] = 20
    elif isinstance(r, dict) and isinstance(r.get("count"), int):
        cnt = r["count"]
        if cnt >= 100:
            cand["popularite"] = 90
        elif cnt >= 50:
            cand["popularite"] = 70
        elif cnt >= 10:
            cand["popularite"] = 50
        else:
            cand["popularite"] = 30
    if isinstance(d.get("image"), str) and d["image"].strip():
        img = d["image"].strip()
        if img.startswith("/"):
            img = "https://api.theboardgamedb.com" + img
        cand["image"] = _image_to_data_uri(img)
    op = d.get("originalPublisher")
    if isinstance(op, dict) and isinstance(op.get("name"), str) and op["name"].strip():
        cand["editeur"] = op["name"].strip()
    else:
        credits_tmp = d.get("credits") or {}
        pubs = credits_tmp.get("publishers") or []
        if pubs and isinstance(pubs[0], dict) and isinstance(pubs[0].get("name"), str) and pubs[0]["name"].strip():
            cand["editeur"] = pubs[0]["name"].strip()
    try:
        comp = d.get("complexity") or {}
        avg = comp.get("average") if isinstance(comp, dict) else None
        if isinstance(avg, (int, float)):
            if avg >= 4.0:
                cand["difficulte"] = 5
            elif avg >= 3.0:
                cand["difficulte"] = 4
            elif avg >= 2.0:
                cand["difficulte"] = 3
            else:
                cand["difficulte"] = 2
    except Exception:
        pass
    credits = d.get("credits") or {}
    cat_slugs = []
    mech_slugs = []
    if isinstance(credits, dict):
        for item in credits.get("categories") or []:
            if isinstance(item, dict) and isinstance(item.get("slug"), str):
                cat_slugs.append(item["slug"].lower())
        for item in credits.get("mechanics") or []:
            if isinstance(item, dict) and isinstance(item.get("slug"), str):
                mech_slugs.append(item["slug"].lower())
    all_slugs = cat_slugs + mech_slugs
    is_coop = any("cooperative" in s or "coop" in s for s in all_slugs)
    # Catégorie unique : priorité Bluff > Coopératif > Ambiance > Stratégie > Familial > Fantastique > Science-fiction > Historique > Animaux > Aventure > Abstrait > Familial (par défaut)
    if any("bluff" in s or "deception" in s for s in cat_slugs):
        cand["categorie"] = "Bluff"
    elif is_coop:
        cand["categorie"] = "Coopératif"
    elif any("party" in s or "social" in s or "ambiance" in s or "cereal-games" in s for s in cat_slugs):
        cand["categorie"] = "Ambiance"
    elif any("strategy" in s or "wargame" in s or "military" in s or "tactics" in s or "economic" in s or "civilization" in s for s in cat_slugs):
        cand["categorie"] = "Stratégie"
    elif any("family" in s or "card-game" in s or "word-game" in s or "roll-and-move" in s or "traditional-game" in s or "mind-game" in s or "video-game-theme" in s or "german-style" in s or "anime" in s or "comic" in s or "care-bears" in s or "movies-tv" in s or "murder-mystery" in s or "mystery" in s or "investigation" in s or s in ("number", "card", "word") for s in cat_slugs):
        cand["categorie"] = "Familial"
    elif any("fantasy" in s or "magic" in s or "fantastique" in s for s in cat_slugs):
        cand["categorie"] = "Fantastique"
    elif any("sci-fi" in s or "science-fiction" in s or "science" in s for s in cat_slugs):
        cand["categorie"] = "Science-fiction"
    elif any("historical" in s or "history" in s or "historique" in s for s in cat_slugs):
        cand["categorie"] = "Historique"
    elif any("animal" in s or "zoo" in s for s in cat_slugs):
        cand["categorie"] = "Animaux"
    elif any("adventure" in s or "aventure" in s for s in cat_slugs):
        cand["categorie"] = "Aventure"
    elif any("abstract" in s or s in ("abstract", "abstract-game", "pure-abstract") for s in cat_slugs):
        cand["categorie"] = "Abstrait"
    else:
        cand["categorie"] = "Familial"
    _SEARCH_CACHE[key] = (time.time(), [cand])
    return [cand]



class Handler(SimpleHTTPRequestHandler):
    server_version = "SoirDeJeux/1.0"

    def log_message(self, *args):  # noqa: silence
        pass

    def send_json(self, status, payload, extra_headers=None):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'self'",
        )
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def read_json_body(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            return json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
        except Exception:
            return {}

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        if path == "/api/login":
            return self.handle_login()
        if path == "/api/logout":
            return self.handle_logout()
        if path == "/api/change-password":
            return self.handle_change_password()
        if path == "/api/state":
            return self.handle_save_state()
        self.send_json(404, {"error": "Introuvable"})

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path == "/api/me":
            username = session_user(self)
            if username:
                self.send_json(200, {"username": username})
            else:
                self.send_json(401, {"error": "Non authentifié"})
            return
        if path == "/api/version":
            updated, latest_sha = check_github_update()
            self.send_json(200, {"deployed": DEPLOYED_COMMIT or None, "latest": latest_sha or None, "update_available": updated})
            return
        if path == "/api/state":
            username = session_user(self)
            if not username:
                self.send_json(401, {"error": "Non authentifié"})
                return
            self.send_json(200, read_state(username))
            return
        if path == "/api/search":
            if not session_user(self):
                self.send_json(401, {"error": "Non authentifié"})
                return
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("q", [""])[0].strip()
            if len(query) < 2:
                self.send_json(400, {"error": "Nom de jeu trop court."})
                return
            try:
                results = search_board_games(query)
            except Exception:
                results = []
            self.send_json(200, {"query": query, "results": results})
            return
        return super().do_GET()

    def handle_login(self):
        ip = client_ip(self)
        if is_locked(ip):
            self.send_json(429, {"error": "Trop d'essais, réessayez dans quelques secondes."})
            return
        body = self.read_json_body()
        username = str(body.get("username", "")).strip()
        password = str(body.get("password", ""))
        users = load_users()
        # Nom d'utilisateur insensible à la casse : « claire » et « Claire » sont le même compte.
        canonical = next((key for key in users if key.lower() == username.lower()), None)
        if not canonical or not check_password(password, users[canonical]):
            record_failure(ip)
            self.send_json(401, {"error": "Identifiant ou mot de passe incorrect."})
            return
        username = canonical
        FAILED.pop(ip, None)
        token = secrets.token_urlsafe(32)
        SESSIONS[token] = (username, time.time() + SESSION_SECONDS)
        secure = "; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else ""
        self.send_json(
            200,
            {"username": username},
            {"Set-Cookie": f"sdj_session={token}; HttpOnly; Path=/; SameSite=Lax; Max-Age={SESSION_SECONDS}{secure}"},
        )

    def handle_logout(self):
        token = cookie_token(self)
        if token:
            SESSIONS.pop(token, None)
        self.send_json(200, {"ok": True}, {"Set-Cookie": "sdj_session=; HttpOnly; Path=/; SameSite=Lax; Max-Age=0"})

    def handle_change_password(self):
        username = session_user(self)
        if not username:
            self.send_json(401, {"error": "Non authentifié"})
            return
        body = self.read_json_body()
        current = str(body.get("currentPassword", ""))
        new_password = str(body.get("newPassword", ""))
        if len(new_password) < 8:
            self.send_json(400, {"error": "Le nouveau mot de passe doit contenir au moins 8 caractères."})
            return
        users = load_users()
        if not check_password(current, users[username]):
            self.send_json(401, {"error": "Mot de passe actuel incorrect."})
            return
        users[username] = make_user(new_password)
        save_users(users)
        self.send_json(200, {"ok": True})

    def handle_save_state(self):
        username = session_user(self)
        if not username:
            self.send_json(401, {"error": "Non authentifié"})
            return
        body = self.read_json_body()
        if not isinstance(body.get("customGames"), list) \
                or not isinstance(body.get("favorites"), list) \
                or not isinstance(body.get("hiddenIds"), list):
            self.send_json(400, {"error": "État invalide."})
            return
        if username.lower() == "claire":
            body = enforce_claire_state(body)
        write_state(username, body)
        self.send_json(200, {"ok": True})


if __name__ == "__main__":
    load_users()
    os.chdir(ROOT)
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8000"))), Handler).serve_forever()
