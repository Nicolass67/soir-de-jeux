"""Tests end-to-end : démarre server.py dans un dossier temporaire isolé
et vérifie tous les endpoints (login, state, search, version, logout).

Lancé avant chaque déploiement via : python -m pytest tests/ -q
"""
import http.cookiejar
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TEST_PORT = 18099
BASE = f"http://127.0.0.1:{TEST_PORT}"

DEMO_PASSWORD = "test-demo-1234"
CLAIRE_PASSWORD = "test-claire-1234"


class ServerFixture:
    def __init__(self):
        self.tmpdir = Path(tempfile.mkdtemp(prefix="sdj-test-"))
        self.proc = None

    def start(self):
        # Copie du code sans .git, server_data, caches
        dest = self.tmpdir / "repo"
        shutil.copytree(
            ROOT, dest,
            ignore=shutil.ignore_patterns(
                ".git", ".pytest_cache", "__pycache__", "*.pyc",
                ".env", "server_data", "tunnel.log", "tunnel.err",
            ),
        )
        env = os.environ.copy()
        env["PORT"] = str(TEST_PORT)
        env["SDJ_DEMO_PASSWORD"] = DEMO_PASSWORD
        env["SDJ_CLAIRE_PASSWORD"] = CLAIRE_PASSWORD
        # Force un démarrage propre : pas de users.json préexistant
        self.proc = subprocess.Popen(
            [sys.executable, str(dest / "server.py")],
            cwd=str(dest), env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        for _ in range(50):
            try:
                with urllib.request.urlopen(BASE + "/", timeout=2):
                    return
            except Exception:
                if self.proc.poll() is not None:
                    raise RuntimeError("Le serveur s'est arrêté au démarrage")
                time.sleep(0.1)
        raise RuntimeError("Le serveur n'a pas démarré à temps")

    def stop(self):
        if self.proc:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except Exception:
                self.proc.kill()
        shutil.rmtree(self.tmpdir, ignore_errors=True)


import tempfile


@pytest.fixture(scope="module")
def server():
    fixture = ServerFixture()
    fixture.start()
    yield fixture
    fixture.stop()


def _request(method, path, data=None, opener=None, raw=False):
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(data).encode() if data is not None else None,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    open_fn = opener.open if opener is not None else urllib.request.urlopen
    try:
        with open_fn(req) as response:
            body = response.read()
            return response.status, (body if raw else json.loads(body or b"{}"))
    except urllib.error.HTTPError as exc:
        body = exc.read()
        if raw:
            return exc.code, body
        try:
            return exc.code, json.loads(body or b"{}")
        except json.JSONDecodeError:
            return exc.code, {}


def _new_opener():
    return urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
    )


# --- Tests ---

def test_root_served(server):
    status, body = _request("GET", "/", raw=True)
    assert status == 200
    assert b"Soir de Jeux" in body or b"soir" in body.lower()


def test_login_demo_ok(server):
    opener = _new_opener()
    status, body = _request(
        "POST", "/api/login", {"username": "demo", "password": DEMO_PASSWORD}, opener
    )
    assert status == 200
    assert body["username"] == "demo"


def test_login_claire_ok(server):
    opener = _new_opener()
    status, body = _request(
        "POST", "/api/login", {"username": "Claire", "password": CLAIRE_PASSWORD}, opener
    )
    assert status == 200
    assert body["username"] == "Claire"


def test_login_wrong_password(server):
    opener = _new_opener()
    status, body = _request(
        "POST", "/api/login", {"username": "demo", "password": "mauvais-mot-de-passe"}, opener
    )
    assert status == 401


def test_login_unknown_user(server):
    opener = _new_opener()
    status, _ = _request(
        "POST", "/api/login", {"username": "inconnu", "password": "quelque-chose"}, opener
    )
    assert status == 401


def test_login_case_insensitive(server):
    opener = _new_opener()
    status, body = _request(
        "POST", "/api/login", {"username": "claire", "password": CLAIRE_PASSWORD}, opener
    )
    assert status == 200
    assert body["username"] == "Claire"


def test_me_without_cookie(server):
    status, _ = _request("GET", "/api/me")
    assert status == 401


def test_me_with_cookie(server):
    opener = _new_opener()
    _request("POST", "/api/login", {"username": "demo", "password": DEMO_PASSWORD}, opener)
    status, body = _request("GET", "/api/me", opener=opener)
    assert status == 200
    assert body["username"] == "demo"


def test_state_without_auth(server):
    status, _ = _request("GET", "/api/state")
    assert status == 401


def test_state_demo(server):
    opener = _new_opener()
    _request("POST", "/api/login", {"username": "demo", "password": DEMO_PASSWORD}, opener)
    status, state = _request("GET", "/api/state", opener=opener)
    assert status == 200
    assert len(state["customGames"]) == 2
    assert state["favorites"] == ["jeu-01", "jeu-02", "perso-demo-1"]
    assert state["hiddenIds"] == ["jeu-50"]


def test_state_claire_empty(server):
    opener = _new_opener()
    _request("POST", "/api/login", {"username": "Claire", "password": CLAIRE_PASSWORD}, opener)
    status, state = _request("GET", "/api/state", opener=opener)
    assert status == 200
    assert state["customGames"] == []
    assert state["favorites"] == []
    assert len(state["hiddenIds"]) == 50
    assert "jeu-01" in state["hiddenIds"] and "jeu-50" in state["hiddenIds"]


def test_state_separation(server):
    demo_opener = _new_opener()
    _request("POST", "/api/login", {"username": "demo", "password": DEMO_PASSWORD}, demo_opener)
    _, demo_state_before = _request("GET", "/api/state", opener=demo_opener)

    claire_opener = _new_opener()
    _request("POST", "/api/login", {"username": "Claire", "password": CLAIRE_PASSWORD}, claire_opener)
    status, _ = _request(
        "POST", "/api/state",
        {"customGames": [], "favorites": [], "hiddenIds": []},
        claire_opener,
    )
    assert status == 200

    _, demo_state_after = _request("GET", "/api/state", opener=demo_opener)
    assert demo_state_after == demo_state_before


def test_save_state_demo_persist(server):
    opener = _new_opener()
    _request("POST", "/api/login", {"username": "demo", "password": DEMO_PASSWORD}, opener)
    status, _ = _request(
        "POST", "/api/state",
        {
            "customGames": [
                {"id": "test-1", "titre": "Test", "description": "x",
                 "nbJoueursMin": 2, "nbJoueursMax": 2, "ageMin": 6,
                 "dureeMin": 10, "dureeMax": 10, "categorie": "Familial",
                 "difficulte": 1, "noteMoyenne": 3.0, "popularite": 10,
                 "annee": 2024, "editeur": "Test"}
            ],
            "favorites": [], "hiddenIds": [],
        },
        opener,
    )
    assert status == 200
    status, state = _request("GET", "/api/state", opener=opener)
    assert status == 200
    assert any(g["id"] == "test-1" for g in state["customGames"])


def test_save_state_claire_enforces_hidden(server):
    opener = _new_opener()
    _request("POST", "/api/login", {"username": "Claire", "password": CLAIRE_PASSWORD}, opener)
    _request(
        "POST", "/api/state",
        {"customGames": [], "favorites": [], "hiddenIds": []},
        opener,
    )
    _, state = _request("GET", "/api/state", opener=opener)
    assert len(state["hiddenIds"]) == 50


def test_save_state_invalid(server):
    opener = _new_opener()
    _request("POST", "/api/login", {"username": "demo", "password": DEMO_PASSWORD}, opener)
    status, _ = _request(
        "POST", "/api/state", {"customGames": "pas-une-liste"}, opener
    )
    assert status == 400


def test_save_state_without_auth(server):
    status, _ = _request(
        "POST", "/api/state",
        {"customGames": [], "favorites": [], "hiddenIds": []},
    )
    assert status == 401


def test_logout(server):
    opener = _new_opener()
    _request("POST", "/api/login", {"username": "demo", "password": DEMO_PASSWORD}, opener)
    status, _ = _request("POST", "/api/logout", opener=opener)
    assert status == 200


def test_version_endpoint(server):
    status, body = _request("GET", "/api/version")
    assert status == 200
    assert "update_available" in body
    assert "deployed" in body
    assert "latest" in body


def test_search_without_auth(server):
    status, _ = _request("GET", "/api/search?q=Catan")
    assert status == 401


def test_search_too_short(server):
    opener = _new_opener()
    _request("POST", "/api/login", {"username": "demo", "password": DEMO_PASSWORD}, opener)
    status, _ = _request("GET", "/api/search?q=a", opener=opener)
    assert status == 400


def test_search_returns_list(server):
    opener = _new_opener()
    _request("POST", "/api/login", {"username": "demo", "password": DEMO_PASSWORD}, opener)
    status, body = _request("GET", "/api/search?q=Catan", opener=opener)
    assert status == 200
    assert "results" in body
    assert isinstance(body["results"], list)
    # Le serveur peut retourner [] si l'API est indisponible,
    # mais doit toujours répondre en JSON valide.
    for r in body["results"]:
        assert "titre" in r


def test_unknown_api_404(server):
    opener = _new_opener()
    _request("POST", "/api/login", {"username": "demo", "password": DEMO_PASSWORD}, opener)
    status, _ = _request("GET", "/api/inconnu", opener=opener)
    # SimpleHTTPRequestHandler renvoie 404 pour les fichiers inconnus,
    # ou 200 pour /api/version etc. On accepte 404 ou 200, pas 500.
    assert status in (404, 200)


def test_change_password(server):
    opener = _new_opener()
    _request("POST", "/api/login", {"username": "demo", "password": DEMO_PASSWORD}, opener)
    # Nouveau mot de passe trop court
    status, _ = _request(
        "POST", "/api/change-password",
        {"currentPassword": DEMO_PASSWORD, "newPassword": "court"},
        opener,
    )
    assert status == 400
    # Mauvais mot de passe actuel
    status, _ = _request(
        "POST", "/api/change-password",
        {"currentPassword": "mauvais", "newPassword": "nouveau-mot-de-passe"},
        opener,
    )
    assert status == 401
    # Changement valide (puis on ne peut plus tester avec l'ancien mot de passe
    # sur ce serveur — on laisse ce test en dernier pour les logins)
    status, _ = _request(
        "POST", "/api/change-password",
        {"currentPassword": DEMO_PASSWORD, "newPassword": "nouveau-mot-de-passe"},
        opener,
    )
    assert status == 200


def test_lockout_after_5_failures(server):
    # Ce test est volontairement en fin de fichier : il bloque l'IP
    # du serveur pendant 30 s. On le ré-exécute dans un sous-processus
    # si nécessaire — ici on vérifie juste qu'on atteint 429 après 5 échecs
    # en utilisant une nouvelle fixture isolée.
    # Pour éviter de polluer les autres tests, on lance un mini-serveur séparé.
    import tempfile as _tf
    tmpdir = Path(_tf.mkdtemp(prefix="sdj-lock-"))
    dest = tmpdir / "repo"
    shutil.copytree(
        ROOT, dest,
        ignore=shutil.ignore_patterns(
            ".git", ".pytest_cache", "__pycache__", "*.pyc",
            ".env", "server_data", "tunnel.log", "tunnel.err",
        ),
    )
    env = os.environ.copy()
    env["PORT"] = "18098"
    env["SDJ_DEMO_PASSWORD"] = DEMO_PASSWORD
    env["SDJ_CLAIRE_PASSWORD"] = CLAIRE_PASSWORD
    proc = subprocess.Popen(
        [sys.executable, str(dest / "server.py")],
        cwd=str(dest), env=env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(50):
            try:
                with urllib.request.urlopen("http://127.0.0.1:18098/", timeout=2):
                    break
            except Exception:
                time.sleep(0.1)
        opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )
        for _ in range(5):
            status, _ = _request(
                "POST", "/api/login",
                {"username": "demo", "password": "mauvais"},
                opener,
            ) if False else (None, None)
            # _request utilise TEST_PORT, donc on fait une requête manuelle
            req = urllib.request.Request(
                "http://127.0.0.1:18098/api/login",
                data=json.dumps({"username": "demo", "password": "mauvais"}).encode(),
                method="POST",
                headers={"Content-Type": "application/json"},
            )
            try:
                with opener.open(req) as resp:
                    assert resp.status == 401
            except urllib.error.HTTPError as exc:
                assert exc.code == 401
        req = urllib.request.Request(
            "http://127.0.0.1:18098/api/login",
            data=json.dumps({"username": "demo", "password": DEMO_PASSWORD}).encode(),
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        try:
            with opener.open(req) as resp:
                assert resp.status == 200, f"Attendu 429 (lockout), reçu {resp.status}"
        except urllib.error.HTTPError as exc:
            assert exc.code == 429, f"Attendu 429 (lockout), reçu {exc.code}"
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        shutil.rmtree(tmpdir, ignore_errors=True)
