"""Test d'intégration du serveur : lance server.py, vérifie les deux comptes."""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
import http.cookiejar

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def request(method, path, data=None, opener=None):
    req = urllib.request.Request(
        f"http://127.0.0.1:8000{path}",
        data=json.dumps(data).encode() if data is not None else None,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with opener.open(req) as response:
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read() or b"{}")


def main():
    demo_password = os.environ.get("SDJ_DEMO_PASSWORD", "")
    claire_password = os.environ.get("SDJ_CLAIRE_PASSWORD", "")
    if len(demo_password) < 8 or len(claire_password) < 8:
        raise RuntimeError(
            "SDJ_DEMO_PASSWORD et SDJ_CLAIRE_PASSWORD doivent être définis "
            "avec au moins 8 caractères."
        )
    server = subprocess.Popen([sys.executable, os.path.join(ROOT, "server.py")], cwd=ROOT)
    time.sleep(1.5)
    try:
        demo = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        status, body = request("POST", "/api/login", {"username": "demo", "password": demo_password}, demo)
        assert status == 200 and body["username"] == "demo", (status, body)
        status, state = request("GET", "/api/state", None, demo)
        assert status == 200 and len(state["customGames"]) == 2, state
        assert len(state["favorites"]) == 3 and state["hiddenIds"] == ["jeu-50"], state

        claire = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        status, body = request("POST", "/api/login", {"username": "Claire", "password": claire_password}, claire)
        assert status == 200, (status, body)
        status, state = request("GET", "/api/state", None, claire)
        # Compte vierge : aucun jeu ajouté, mais les 50 jeux de démo sont masqués.
        assert state["customGames"] == [] and state["favorites"] == [], state
        assert len(state["hiddenIds"]) == 50 and state["hiddenIds"][0] == "jeu-01", state

        anon = urllib.request.build_opener()
        status, _ = request("GET", "/api/state", None, anon)
        assert status == 401, status

        bad = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        for _ in range(5):
            status, _ = request("POST", "/api/login", {"username": "demo", "password": ""}, bad)
            assert status == 401, status
        status, _ = request("POST", "/api/login", {"username": "demo", "password": demo_password}, bad)
        assert status == 429, status
        print("server smoke OK")
    finally:
        server.terminate()


if __name__ == "__main__":
    main()
