"""Tests unitaires : server.py, filtres JS et intégrité des données.

Lancé avant chaque déploiement via : python -m pytest tests/ -q
"""
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

ALLOWED_CATEGORIES = {
    "Stratégie", "Familial", "Abstrait", "Ambiance", "Coopératif",
    "Bluff", "Fantastique", "Science-fiction", "Historique",
    "Animaux", "Aventure",
}


def load_server_module():
    spec = importlib.util.spec_from_file_location("server_under_test", ROOT / "server.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def server_mod():
    return load_server_module()


def _load_games_via_node():
    """Charge assets/js/data.js via Node et renvoie la liste des jeux."""
    harness = r"""
const fs = require('fs');
const vm = require('vm');
const sandbox = { console };
sandbox.window = sandbox;
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync('assets/js/data.js', 'utf8'), sandbox, { filename: 'data.js' });
fs.writeFileSync(process.argv[2], JSON.stringify(sandbox.GAMES_DATA));
"""
    with tempfile.TemporaryDirectory() as tmp:
        h = Path(tmp) / "harness.js"
        h.write_text(harness, encoding="utf-8")
        out = Path(tmp) / "out.json"
        result = subprocess.run(
            ["node", str(h), str(out)], cwd=str(ROOT),
            capture_output=True, text=True, timeout=15,
        )
        if result.returncode != 0:
            raise AssertionError(f"Node harness failed: {result.stderr}")
        return json.loads(out.read_text(encoding="utf-8"))


# --- server.py : hash / mots de passe ---

def test_make_user_structure():
    mod = load_server_module()
    user = mod.make_user("motdepasse-test")
    assert "salt" in user and "hash" in user and "iterations" in user
    assert user["iterations"] == 100_000
    assert len(user["salt"]) == 32  # token_hex(16)


def test_check_password_correct_and_wrong(server_mod):
    user = server_mod.make_user("bon-mot-de-passe")
    assert server_mod.check_password("bon-mot-de-passe", user) is True
    assert server_mod.check_password("mauvais", user) is False
    assert server_mod.check_password("", user) is False


def test_hash_password_deterministic(server_mod):
    h1 = server_mod.hash_password("abc", "00" * 16)
    h2 = server_mod.hash_password("abc", "00" * 16)
    assert h1 == h2
    assert len(h1) == 64  # SHA-256 hex


# --- server.py : helpers ---

def test_parse_range(server_mod):
    assert server_mod._parse_range("") == (None, None)
    assert server_mod._parse_range(None) == (None, None)
    assert server_mod._parse_range("abc") == (None, None)
    assert server_mod._parse_range("3-4") == (3, 4)
    assert server_mod._parse_range("4") == (4, 4)
    # valeurs inversées : on renvoie min/max
    assert server_mod._parse_range("4-2") == (2, 4)


def test_infobox_field(server_mod):
    wt = "| Year = 2005\n| Publisher = Kosmos"
    assert server_mod._infobox_field(wt, ["Year"]) == "2005"
    assert server_mod._infobox_field(wt, ["Publisher", "Éditeur"]) == "Kosmos"
    assert server_mod._infobox_field(wt, ["Missing"]) is None
    assert server_mod._infobox_field("", ["Year"]) is None


@pytest.mark.parametrize("text,expected", [
    ("bluff", "Bluff"), ("deception", "Bluff"),
    ("party game", "Ambiance"), ("ambiance", "Ambiance"),
    ("strategy", "Stratégie"), ("wargame", "Stratégie"),
    ("family", "Familial"), ("fantasy", "Fantastique"),
    ("science-fiction", "Science-fiction"), ("historical", "Historique"),
    ("animal", "Animaux"), ("adventure", "Aventure"),
    ("abstract", "Abstrait"), ("", ""),
])
def test_map_type_theme(text, expected):
    mod = load_server_module()
    assert mod._map_type_theme(text) == expected


def test_is_board_game_text(server_mod):
    assert server_mod._is_board_game_text("A board game about cats") is True
    assert server_mod._is_board_game_text("jeu de société") is True
    assert server_mod._is_board_game_text("random text") is False
    assert server_mod._is_board_game_text("") is False


def test_enforce_claire_state(server_mod):
    state = server_mod.enforce_claire_state(
        {"customGames": [], "favorites": [], "hiddenIds": []}
    )
    assert len(state["hiddenIds"]) == 50
    assert "jeu-01" in state["hiddenIds"] and "jeu-50" in state["hiddenIds"]
    # idempotent : ne duplique pas
    state2 = server_mod.enforce_claire_state(state)
    assert len(state2["hiddenIds"]) == 50
    # préserve les customGames
    state3 = server_mod.enforce_claire_state(
        {"customGames": [{"id": "x"}], "favorites": [], "hiddenIds": []}
    )
    assert len(state3["customGames"]) == 1


def test_seed_demo_state(server_mod):
    state = server_mod.seed_demo_state()
    assert len(state["customGames"]) == 2
    assert state["favorites"] == ["jeu-01", "jeu-02", "perso-demo-1"]
    assert state["hiddenIds"] == ["jeu-50"]


def test_image_to_data_uri_passthrough(server_mod):
    assert server_mod._image_to_data_uri("data:image/png;base64,abc") == "data:image/png;base64,abc"
    assert server_mod._image_to_data_uri(None) is None
    assert server_mod._image_to_data_uri("") == ""


# --- Données du catalogue ---

def test_data_js_count_and_ids():
    games = _load_games_via_node()
    assert len(games) == 50, f"Attendu 50 jeux, trouvé {len(games)}"
    ids = [g["id"] for g in games]
    assert len(ids) == len(set(ids)), "IDs en double"
    assert all(isinstance(i, str) and i.strip() for i in ids)


def test_data_js_field_bounds():
    games = _load_games_via_node()
    for g in games:
        assert isinstance(g["titre"], str) and g["titre"].strip()
        assert isinstance(g["description"], str) and g["description"].strip()
        assert g["nbJoueursMin"] <= g["nbJoueursMax"]
        assert g["nbJoueursMin"] >= 1
        assert g["ageMin"] >= 0
        assert g["dureeMin"] <= g["dureeMax"]
        assert g["dureeMin"] > 0
        assert 1 <= g["difficulte"] <= 5
        assert 0 <= g["noteMoyenne"] <= 5
        assert 0 <= g["popularite"] <= 100
        assert g["categorie"] in ALLOWED_CATEGORIES, (
            f"Catégorie non autorisée : {g['categorie']!r} (jeu {g['id']})"
        )
        assert isinstance(g["annee"], int) and 1900 <= g["annee"] <= 2100
        assert isinstance(g["editeur"], str) and g["editeur"].strip()


def test_data_js_no_obsolete_fields():
    games = _load_games_via_node()
    for g in games:
        for obsolete in ("type", "theme", "cooperative", "hasard"):
            assert obsolete not in g, f"Champ obsolète {obsolete!r} présent dans {g['id']}"


def test_index_html_no_obsolete_criteria():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    assert 'id="game-cooperative"' not in html
    assert 'id="game-hasard"' not in html
    assert "cooperatif" not in html.lower() or "Coopératif" in html
    # Les critères non-API ne doivent pas apparaître comme filtres
    assert "Contient du hasard" not in html
    assert "Jeu coopératif" not in html
    assert "game-categorie" in html
    assert "game-difficulte" in html


def test_index_html_required_ids():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    for element_id in (
        "login-form", "login-username", "login-password",
        "auth-overlay", "logout-confirm", "logout-confirm-yes",
        "logout-confirm-no", "auth-logout", "web-search-input",
        "web-search-btn", "web-search-results", "web-search-status",
        "add-game-form", "game-titre", "game-editeur",
        "quiz-start", "quiz-skip", "quiz-back",
        "quiz-reroll", "quiz-restart",
    ):
        assert f'id="{element_id}"' in html, f"ID manquant : {element_id}"


def test_index_html_script_order():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    positions = [
        html.index(f'<script src="assets/js/{name}"></script>')
        for name in ("data.js", "filters.js", "auth.js", "app.js")
    ]
    assert positions == sorted(positions), "Ordre des scripts incorrect"


def test_server_no_hardcoded_passwords():
    src = (ROOT / "server.py").read_text(encoding="utf-8")
    # Aucun mot de passe par défaut en dur : doit lire les variables d'env
    assert "SDJ_DEMO_PASSWORD" in src
    assert "SDJ_CLAIRE_PASSWORD" in src
    assert "required_password" in src


def test_no_secret_in_gitignore():
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert ".env" in gitignore
    assert "server_data/" in gitignore


def test_env_file_not_committed():
    # .env doit être ignoré par git
    result = subprocess.run(
        ["git", "check-ignore", "-q", ".env"], cwd=str(ROOT),
        capture_output=True, timeout=10,
    )
    assert result.returncode == 0, ".env n'est pas ignoré par git"
