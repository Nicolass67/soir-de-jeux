#!/usr/bin/env python3
"""Serveur applicatif de Soir de Jeux — authentification réelle, données par compte.

Lancez avec :  python server.py
Puis ouvrez http://127.0.0.1:8000

Comptes créés au premier lancement (mot de passe changeable depuis l'interface) :
  demo   / demo2026              (données de test pré-remplies)
  Claire / Claire2026!Jeux       (compte vide, aucun jeu)

Sécurité : mots de passe PBKDF2-HMAC-SHA256 (100 000 itérations, sel unique),
sessions côté serveur dans un cookie httpOnly, blocage après 5 échecs de
connexion, en-têtes de sécurité. En production, servez ce serveur derrière
HTTPS (proxy inverse) : le cookie reçoit alors le flag Secure.
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import time
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(ROOT, "server_data")
USERS_FILE = os.path.join(DATA_DIR, "users.json")
SESSIONS = {}  # token -> (username, expires_at)
FAILED = {}    # ip -> (count, locked_until)
MAX_FAILED = 5
LOCK_SECONDS = 30
SESSION_SECONDS = 7 * 24 * 60 * 60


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
                "dureeMin": 45, "dureeMax": 75, "type": "Bluff",
                "theme": "Fantastique", "difficulte": 3, "noteMoyenne": 4.1,
                "popularite": 55, "annee": 2024, "editeur": "Démo Éditions",
            },
            {
                "id": "perso-demo-2", "titre": "Cartes du Capitaine",
                "description": "Navigation et répartitions de cartes pour trois à cinq marins.",
                "nbJoueursMin": 3, "nbJoueursMax": 5, "ageMin": 8,
                "dureeMin": 30, "dureeMax": 45, "type": "Familial",
                "theme": "Aventure", "difficulte": 2, "noteMoyenne": 3.9,
                "popularite": 48, "annee": 2023, "editeur": "Démo Éditions",
            },
        ],
        "favorites": ["jeu-01", "jeu-02", "perso-demo-1"],
        "hiddenIds": ["jeu-50"],
    }


def load_users():
    os.makedirs(DATA_DIR, exist_ok=True)
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, encoding="utf-8") as fh:
            users = json.load(fh)
        # Migration : suppression de l'ancien compte « vierge », création de Claire (vide).
        changed = False
        if "vierge" in users:
            del users["vierge"]
            changed = True
        if "Claire" not in users:
            users["Claire"] = make_user(os.environ.get("SDJ_CLAIRE_PASSWORD", "Claire2026!Jeux"))
            write_state("Claire", {"customGames": [], "favorites": [], "hiddenIds": []})
            changed = True
        if changed:
            save_users(users)
        legacy_state = state_path("vierge")
        if os.path.exists(legacy_state):
            os.remove(legacy_state)
        return users
    users = {
        "demo": make_user(os.environ.get("SDJ_DEMO_PASSWORD", "demo2026")),
        "Claire": make_user(os.environ.get("SDJ_CLAIRE_PASSWORD", "Claire2026!Jeux")),
    }
    save_users(users)
    write_state("demo", seed_demo_state())
    write_state("Claire", {"customGames": [], "favorites": [], "hiddenIds": []})
    return users


def save_users(users):
    with open(USERS_FILE, "w", encoding="utf-8") as fh:
        json.dump(users, fh, indent=2)


def state_path(username):
    return os.path.join(DATA_DIR, "state_" + username + ".json")


def read_state(username):
    path = state_path(username)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    return {"customGames": [], "favorites": [], "hiddenIds": []}


def write_state(username, state):
    with open(state_path(username), "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=2)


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


def _wiki_get(url, timeout=8):
    for attempt in range(2):
        req = urllib.request.Request(url, headers=WIKI_UA)
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 503) and attempt < 1:
                time.sleep(1.0)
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
    if "cooperative" in t or "coopératif" in t:
        typ = "Coopératif"
    elif "bluff" in t or "deception" in t:
        typ = "Bluff"
    elif "strategy" in t or "stratégie" in t:
        typ = "Stratégie"
    elif "abstract" in t or "abstrait" in t:
        typ = "Abstrait"
    elif "family" in t or "familial" in t:
        typ = "Familial"
    else:
        typ = ""
    if "science-fiction" in t or "sci-fi" in t or "science fiction" in t:
        theme = "Science-fiction"
    elif "historical" in t or "historique" in t:
        theme = "Historique"
    elif "fantasy" in t or "fantastique" in t or "magic" in t:
        theme = "Fantastique"
    elif "animal" in t:
        theme = "Animaux"
    elif "adventure" in t or "aventure" in t:
        theme = "Aventure"
    elif "abstract" in t:
        theme = "Abstrait"
    else:
        theme = ""
    return typ, theme


_SEARCH_CACHE = {}


def _is_board_game_text(text):
    t = text.lower()
    return any(k in t for k in ("board game", "jeu de société", "tabletop", "jeu de plateau"))


def _enrich_candidate(lang, title):
    """Récupère la description et l'infobox d'un article Wikipédia."""
    candidate = {"titre": title, "source": f"https://{lang}.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"}
    try:
        p2 = urllib.parse.urlencode({
            "action": "query", "prop": "extracts", "titles": title, "explaintext": "1", "exintro": "1",
            "format": "json", "formatversion": "2",
        })
        pages = _wiki_get(f"https://{lang}.wikipedia.org/w/api.php?{p2}").get("query", {}).get("pages", [])
        if pages and pages[0].get("extract"):
            candidate["description"] = pages[0]["extract"][:600]
    except Exception:
        pass
    try:
        p3 = urllib.parse.urlencode({"action": "parse", "page": title, "prop": "wikitext", "format": "json"})
        wt = _wiki_get(f"https://{lang}.wikipedia.org/w/api.php?{p3}").get("parse", {}).get("wikitext", {}).get("*", "")
        players = _infobox_field(wt, ["Players", "Nombre de joueurs", "Joueurs"])
        if players:
            lo, hi = _parse_range(players)
            if lo is not None:
                candidate["nbJoueursMin"] = lo
                candidate["nbJoueursMax"] = hi if hi is not None else lo
        duration = _infobox_field(wt, ["Playing time", "Durée", "Durée de partie"])
        if duration:
            lo, hi = _parse_range(duration)
            if lo is not None:
                candidate["dureeMin"] = lo
                candidate["dureeMax"] = hi if hi is not None else lo
        year = _infobox_field(wt, ["Year", "Année", "First published", "Première publication"])
        if year:
            m = re.search(r"(19|20)\d{2}", year)
            if m:
                candidate["annee"] = int(m.group(0))
        publisher = _infobox_field(wt, ["Publisher", "Éditeur", "Editor"])
        if publisher and not publisher.startswith("{{") and "[[" not in publisher:
            candidate["editeur"] = re.sub(r"\[\[|\]\]", "", publisher)[:80]
        if "annee" not in candidate and candidate.get("description"):
            m = re.search(r"(?:first published|published) in (19|20)\d{2}", candidate["description"], re.IGNORECASE)
            if m:
                candidate["annee"] = int(re.search(r"(19|20)\d{2}", m.group(0)).group(0))
    except Exception:
        pass
    text = (candidate.get("description", "") + " " + title).lower()
    typ, theme = _map_type_theme(text)
    if typ:
        candidate["type"] = typ
    if theme:
        candidate["theme"] = theme
    if "cooperative" in text or "coopératif" in text:
        candidate["cooperative"] = True
    if "dice" in text or "random" in text or "hasard" in text:
        candidate["hasard"] = True
    if candidate.get("dureeMin") and candidate["dureeMin"] >= 90:
        candidate["difficulte"] = 4
    elif candidate.get("dureeMin") and candidate["dureeMin"] >= 60:
        candidate["difficulte"] = 3
    return candidate



def search_board_games(query):
    """Recherche sur Internet (Wikipédia) et retourne des fiches pré-remplies."""
    key = query.strip().lower()
    cached = _SEARCH_CACHE.get(key)
    if cached and time.time() - cached[0] < 600:
        return cached[1]
    results = []
    seen = set()

    seen_bases = set()

    def add(lang, title):
        base = re.sub(r"\s*\([^)]*\)\s*$", "", title).strip().lower()
        if base in seen_bases or title in seen:
            return
        seen.add(title)
        seen_bases.add(base)
        candidate = _enrich_candidate(lang, title)
        if not candidate.get("description") or not _is_board_game_text(candidate["description"] + " " + title):
            return
        results.append(candidate)
    # 1) Titres exacts d'abord : le nom tapé, puis les variantes d'article.
    for lang, title in (("en", query), ("fr", query), ("en", query + " (board game)"), ("fr", query + " (jeu)")):
        try:
            add(lang, title)
        except Exception:
            pass
        if results:
            break
    # 2) Si aucun titre exact : recherche plein texte, triée par proximité du titre.
    if not results:
        qwords = set(re.findall(r"[a-z0-9]+", key.lower()))
        scored = []
        for lang in ("en", "fr"):
            try:
                params = urllib.parse.urlencode({
                    "action": "query", "list": "search",
                    "srsearch": query + " board game",
                    "srnamespace": "0", "srlimit": "10",
                    "format": "json", "formatversion": "2",
                })
                data = _wiki_get(f"https://{lang}.wikipedia.org/w/api.php?{params}")
                hits = data.get("query", {}).get("search", [])
            except Exception:
                continue
            for hit in hits:
                title = hit.get("title", "")
                if not title or title in seen:
                    continue
                snippet = (hit.get("snippet", "") + " " + title).lower()
                if not _is_board_game_text(snippet):
                    continue
                words = set(re.findall(r"[a-z0-9]+", title.lower()))
                score = len(qwords & words) * 2 + (10 if title.lower() == key else 0)
                scored.append((score, lang, title))
        for _, lang, title in sorted(scored, key=lambda x: -x[0])[:5 - len(results)]:
            try:
                add(lang, title)
            except Exception:
                pass
            if len(results) >= 5:
                break
    _SEARCH_CACHE[key] = (time.time(), results)
    return results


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
        write_state(username, body)
        self.send_json(200, {"ok": True})


if __name__ == "__main__":
    load_users()
    os.chdir(ROOT)
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8000"))), Handler).serve_forever()
