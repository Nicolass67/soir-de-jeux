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
    server = subprocess.Popen([sys.executable, os.path.join(ROOT, "server.py")], cwd=ROOT)
    time.sleep(1.5)
    try:
        demo = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        status, body = request("POST", "/api/login", {"username": "demo", "password": "demo2026"}, demo)
        assert status == 200 and body["username"] == "demo", (status, body)
        status, state = request("GET", "/api/state", None, demo)
        assert status == 200 and len(state["customGames"]) == 2, state
        assert len(state["favorites"]) == 3 and state["hiddenIds"] == ["jeu-50"], state

        claire = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        status, body = request("POST", "/api/login", {"username": "Claire", "password": "Claire2026!Jeux"}, claire)
        assert status == 200, (status, body)
        status, state = request("GET", "/api/state", None, claire)
        assert state == {"customGames": [], "favorites": [], "hiddenIds": []}, state

        anon = urllib.request.build_opener()
        status, _ = request("GET", "/api/state", None, anon)
        assert status == 401, status

        bad = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        for _ in range(5):
            status, _ = request("POST", "/api/login", {"username": "demo", "password": "mauvais"}, bad)
            assert status == 401, status
        status, _ = request("POST", "/api/login", {"username": "demo", "password": "demo2026"}, bad)
        assert status == 429, status
        print("server smoke OK")
    finally:
        server.terminate()


if __name__ == "__main__":
    main()
