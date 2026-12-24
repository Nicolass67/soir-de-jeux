#!/usr/bin/env python3
"""Serveur applicatif de Soir de Jeux — authentification réelle, données par compte.

Lancez avec :  python server.py
Puis ouvrez http://127.0.0.1:8000

Comptes créés au premier lancement (mot de passe changeable depuis l'interface) :
  demo   / demo2026    (données de test pré-remplies)
  vierge / vierge2026  (compte vide)

Sécurité : mots de passe PBKDF2-HMAC-SHA256 (100 000 itérations, sel unique),
sessions côté serveur dans un cookie httpOnly, blocage après 5 échecs de
connexion, en-têtes de sécurité. En production, servez ce serveur derrière
HTTPS (proxy inverse) : le cookie reçoit alors le flag Secure.
"""
import hashlib
import hmac
import json
import os
import secrets
import time
import urllib.parse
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
            return json.load(fh)
    users = {
        "demo": make_user(os.environ.get("SDJ_DEMO_PASSWORD", "demo2026")),
        "vierge": make_user(os.environ.get("SDJ_VIERGE_PASSWORD", "vierge2026")),
    }
    save_users(users)
    write_state("demo", seed_demo_state())
    write_state("vierge", {"customGames": [], "favorites": [], "hiddenIds": []})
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
        if username not in users or not check_password(password, users[username]):
            record_failure(ip)
            self.send_json(401, {"error": "Identifiant ou mot de passe incorrect."})
            return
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
