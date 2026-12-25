import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

ALLOWED_CATEGORIES = {
    "Stratégie", "Familial", "Abstrait", "Ambiance", "Coopératif",
    "Bluff", "Fantastique", "Science-fiction", "Historique",
    "Animaux", "Aventure",
}
HTML_IDS = [
    "search-input", "joueurs-input", "age-input", "duree-input",
    "difficulte-input", "categories-filter", "sort-select",
    "reset-filters", "results-grid", "results-count",
    "empty-state", "favorites-count",
]
ADD_GAME_IDS = [
    "add-game-form", "game-titre", "game-description", "game-joueurs-min",
    "game-joueurs-max", "game-age-min", "game-duree-min", "game-duree-max",
    "game-difficulte", "game-note", "game-popularite", "game-annee",
    "game-editeur", "game-categorie", "form-error", "form-success",
    "add-game-submit", "total-games-count", "custom-games-count",
    "filters-toggle", "filters-body",
]
CSS_CLASSES = [
    "layout", "app-header", "header-subtitle", "filters-panel",
    "filter-group", "filter-label", "results-section", "results-grid",
    "game-card", "badge", "meta", "favorite-btn",
    "btn", "empty-state", "chip", "add-game-section",
    "form-row", "form-field", "delete-btn", "own-badge", "header-stats",
]

HARNESS = r"""
const fs = require('fs');
const vm = require('vm');
const sandbox = { console };
sandbox.window = sandbox;
vm.createContext(sandbox);
for (const f of ['assets/js/data.js', 'assets/js/filters.js']) {
  vm.runInContext(fs.readFileSync(f, 'utf8'), sandbox, { filename: f });
}
const req = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const out = req.map((r) => {
  const games = r.games || sandbox.GAMES_DATA;
  if (r.fn === 'games') return sandbox.GAMES_DATA;
  if (r.fn === 'filterGames') return sandbox.GameFilters.filterGames(games, r.criteria);
  if (r.fn === 'recommendGames') return sandbox.GameFilters.recommendGames(games, r.answers, r.excludeIds || []);
  throw new Error('unknown fn ' + r.fn);
});
fs.writeFileSync(process.argv[3], JSON.stringify(out));
"""


def empty_criteria(**overrides):
    criteria = {
        "search": None, "joueurs": None, "age": None, "dureeMax": None,
        "categories": [], "difficulteMax": None, "tri": None,
    }
    criteria.update(overrides)
    return criteria


def game(**overrides):
    base = {
        "id": "jeu-01", "titre": "Les Gardiens du Donjon",
        "description": "Protégé le donjon contre les assaillants.",
        "nbJoueursMin": 2, "nbJoueursMax": 4, "ageMin": 10,
        "dureeMin": 30, "dureeMax": 60, "categorie": "Coopératif",
        "difficulte": 3, "noteMoyenne": 4.2,
        "popularite": 82, "annee": 2021, "editeur": "Hexagone Jeux",
    }
    base.update(overrides)
    return base


class JsHelper:
    @classmethod
    def run(cls, calls):
        with tempfile.TemporaryDirectory() as tmp:
            harness = Path(tmp) / "harness.js"
            harness.write_text(HARNESS, encoding="utf-8")
            req = Path(tmp) / "req.json"
            req.write_text(json.dumps(calls), encoding="utf-8")
            out = Path(tmp) / "out.json"
            result = subprocess.run(
                ["node", str(harness), str(req), str(out)],
                cwd=str(ROOT), capture_output=True, text=True, timeout=30,
            )
            if result.returncode != 0:
                raise AssertionError(f"Node harness failed: {result.stderr}")
            return json.loads(out.read_text(encoding="utf-8"))

    @classmethod
    def filter_games(cls, games, criteria):
        return cls.run([{"fn": "filterGames", "games": games, "criteria": criteria}])[0]

    @classmethod
    def load_games(cls):
        return cls.run([{"fn": "games"}])[0]


class TestDataInvariants(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.games = JsHelper.load_games()

    def test_exactly_50_games(self):
        self.assertEqual(len(self.games), 50)

    def test_unique_ids_sequential(self):
        ids = [g["id"] for g in self.games]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(ids), {f"jeu-{i:02d}" for i in range(1, 51)})

    def test_example_jeu_01(self):
        jeu = next(g for g in self.games if g["id"] == "jeu-01")
        self.assertEqual(jeu["titre"], "Les Gardiens du Donjon")
        self.assertEqual(jeu["description"], "Protégez le donjon contre les assaillants.")
        self.assertEqual((jeu["nbJoueursMin"], jeu["nbJoueursMax"]), (2, 4))
        self.assertEqual(jeu["ageMin"], 10)
        self.assertEqual((jeu["dureeMin"], jeu["dureeMax"]), (30, 60))

    def test_field_bounds_and_types(self):
        required = {
            "id", "titre", "description", "nbJoueursMin", "nbJoueursMax",
            "ageMin", "dureeMin", "dureeMax", "categorie", "difficulte",
            "noteMoyenne", "popularite", "annee", "editeur",
        }
        for g in self.games:
            with self.subTest(id=g.get("id")):
                self.assertEqual(set(g), required)
                self.assertLessEqual(g["nbJoueursMin"], g["nbJoueursMax"])
                self.assertLessEqual(g["dureeMin"], g["dureeMax"])
                self.assertGreaterEqual(g["nbJoueursMin"], 1)
                self.assertGreaterEqual(g["ageMin"], 0)
                self.assertGreaterEqual(g["dureeMin"], 1)
                self.assertIn(g["categorie"], ALLOWED_CATEGORIES)
                self.assertTrue(1 <= g["difficulte"] <= 5)
                self.assertTrue(0 <= g["noteMoyenne"] <= 5)
                self.assertTrue(0 <= g["popularite"] <= 100)
                self.assertTrue(1900 <= g["annee"] <= 2100)
                self.assertTrue(g["titre"].strip())
                self.assertTrue(g["description"].strip())
                self.assertTrue(g["editeur"].strip())

    def test_no_obsolete_fields(self):
        for g in self.games:
            for obsolete in ("type", "theme", "cooperative", "hasard"):
                self.assertNotIn(obsolete, g)


class TestFilters(unittest.TestCase):
    def test_joueurs_boundaries(self):
        games = [game(), game(id="jeu-02", nbJoueursMin=3, nbJoueursMax=6)]
        ids = [g["id"] for g in JsHelper.filter_games(games, empty_criteria(joueurs=2))]
        self.assertIn("jeu-01", ids)
        self.assertNotIn("jeu-02", ids)
        ids = [g["id"] for g in JsHelper.filter_games(games, empty_criteria(joueurs=4))]
        self.assertIn("jeu-01", ids)
        self.assertIn("jeu-02", ids)

    def test_age_boundaries(self):
        games = [game(), game(id="jeu-02", ageMin=18)]
        ids = [g["id"] for g in JsHelper.filter_games(games, empty_criteria(age=10))]
        self.assertIn("jeu-01", ids)
        self.assertNotIn("jeu-02", ids)
        self.assertEqual(JsHelper.filter_games(games, empty_criteria(age=9)), [])

    def test_duree_max_boundaries(self):
        games = [game(), game(id="jeu-02", dureeMin=90, dureeMax=90)]
        ids = [g["id"] for g in JsHelper.filter_games(games, empty_criteria(dureeMax=60))]
        self.assertIn("jeu-01", ids)
        self.assertNotIn("jeu-02", ids)

    def test_search_case_insensitive_titre_and_description(self):
        games = [game(), game(id="jeu-02", titre="Autre", description="Un dragon mystérieux")]
        self.assertIn("jeu-01", [g["id"] for g in JsHelper.filter_games(
            games, empty_criteria(search="DONJON"))])
        self.assertIn("jeu-01", [g["id"] for g in JsHelper.filter_games(
            games, empty_criteria(search="donjon"))])
        self.assertIn("jeu-02", [g["id"] for g in JsHelper.filter_games(
            games, empty_criteria(search="DRAGON"))])
        self.assertNotIn("jeu-02", [g["id"] for g in JsHelper.filter_games(
            games, empty_criteria(search="donjon"))])

    def test_categories(self):
        games = [game(), game(id="jeu-02", categorie="Bluff")]
        self.assertEqual(len(JsHelper.filter_games(games, empty_criteria(categories=[]))), 2)
        ids = [g["id"] for g in JsHelper.filter_games(
            games, empty_criteria(categories=["Bluff"]))]
        self.assertEqual(ids, ["jeu-02"])
        ids = [g["id"] for g in JsHelper.filter_games(
            games, empty_criteria(categories=["Coopératif", "Bluff"]))]
        self.assertEqual(sorted(ids), ["jeu-01", "jeu-02"])

    def test_difficulte_max(self):
        games = [game(), game(id="jeu-02", difficulte=5)]
        ids = [g["id"] for g in JsHelper.filter_games(
            games, empty_criteria(difficulteMax=3))]
        self.assertIn("jeu-01", ids)
        self.assertNotIn("jeu-02", ids)

    def test_combined_and(self):
        games = [game(), game(id="jeu-02", ageMin=14, dureeMax=90,
                              categorie="Bluff", difficulte=5)]
        result = JsHelper.filter_games(games, empty_criteria(
            joueurs=3, age=12, dureeMax=60, categories=["Coopératif"],
            difficulteMax=3, search="donjon"))
        self.assertEqual([g["id"] for g in result], ["jeu-01"])

    def test_empty_result(self):
        self.assertEqual(JsHelper.filter_games(
            [game()], empty_criteria(search="inexistant-xyz")), [])
        self.assertEqual(JsHelper.filter_games(
            JsHelper.load_games(), empty_criteria(joueurs=99)), [])

    def test_sorts(self):
        games = [
            game(id="jeu-01", titre="Beta", popularite=10, noteMoyenne=3.0, dureeMin=50),
            game(id="jeu-02", titre="Alpha", popularite=90, noteMoyenne=4.5, dureeMin=10),
            game(id="jeu-03", titre="Gamma", popularite=50, noteMoyenne=4.0, dureeMin=30),
        ]
        by_pop = [g["id"] for g in JsHelper.filter_games(games, empty_criteria(tri="popularite"))]
        self.assertEqual(by_pop, ["jeu-02", "jeu-03", "jeu-01"])
        by_note = [g["id"] for g in JsHelper.filter_games(games, empty_criteria(tri="note"))]
        self.assertEqual(by_note, ["jeu-02", "jeu-03", "jeu-01"])
        by_duree = [g["id"] for g in JsHelper.filter_games(games, empty_criteria(tri="duree"))]
        self.assertEqual(by_duree, ["jeu-02", "jeu-03", "jeu-01"])
        by_titre = [g["id"] for g in JsHelper.filter_games(games, empty_criteria(tri="titre"))]
        self.assertEqual(by_titre, ["jeu-02", "jeu-01", "jeu-03"])

    def test_recommend_games_scores_and_excludes(self):
        games = [
            game(id="jeu-01", categorie="Stratégie", nbJoueursMin=2, nbJoueursMax=4, ageMin=10, dureeMax=60, difficulte=3, popularite=50),
            game(id="jeu-02", categorie="Bluff", nbJoueursMin=3, nbJoueursMax=6, ageMin=14, dureeMax=90, difficulte=5, popularite=90),
            game(id="jeu-03", categorie="Stratégie", nbJoueursMin=2, nbJoueursMax=4, ageMin=8, dureeMax=45, difficulte=2, popularite=30),
        ]
        answers = {"joueurs": 3, "age": 12, "dureeMax": 60, "categories": ["Stratégie"], "difficulteMax": 3}
        result = JsHelper.run([{"fn": "recommendGames", "games": games, "answers": answers}])[0]
        self.assertEqual([g["id"] for g in result], ["jeu-01", "jeu-03", "jeu-02"])
        excluded = JsHelper.run([{"fn": "recommendGames", "games": games, "answers": answers, "excludeIds": ["jeu-01"]}])[0]
        self.assertEqual(excluded[0]["id"], "jeu-03")

    def test_no_random_pick_exported(self):
        filters_js = (ROOT / "assets" / "js" / "filters.js").read_text(encoding="utf-8")
        self.assertNotIn("randomPick", filters_js)
        self.assertNotIn("Math.random", filters_js)


class TestHtmlAndCss(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "index.html").read_text(encoding="utf-8")
        cls.css = (ROOT / "assets" / "css" / "style.css").read_text(encoding="utf-8")

    def test_html_contains_required_ids(self):
        for element_id in HTML_IDS:
            with self.subTest(id=element_id):
                self.assertIn(f'id="{element_id}"', self.html)

    def test_html_views_and_quiz_ids(self):
        for element_id in ("featured-grid", "quiz-step", "quiz-question", "quiz-options",
                           "quiz-skip", "quiz-back", "quiz-results", "quiz-results-grid",
                           "quiz-reroll", "quiz-restart", "quiz-start", "quiz-progress"):
            with self.subTest(id=element_id):
                self.assertIn(f'id="{element_id}"', self.html)
        for view in ("home", "search", "add", "catalog"):
            with self.subTest(view=view):
                self.assertIn(f'data-view-panel="{view}"', self.html)
                self.assertIn(f'data-view="{view}"', self.html)

    def test_html_script_order(self):
        pos = [self.html.index(f'<script src="assets/js/{name}"></script>')
               for name in ("data.js", "filters.js", "auth.js", "app.js")]
        self.assertEqual(pos, sorted(pos))

    def test_css_contains_required_classes(self):
        for cls in CSS_CLASSES:
            with self.subTest(cls=cls):
                self.assertRegex(self.css, rf"\.{re.escape(cls)}\b")

    def test_css_responsive_layout(self):
        self.assertRegex(self.css, r"@media\s*\(\s*min-width:\s*900px\s*\)")
        self.assertRegex(self.css, r"@media\s*\(\s*(?:max-width:\s*899px|max-width:\s*900px)\s*\)")
        self.assertIn("width: 320px", self.css)
        self.assertIn("grid-template-columns: repeat(3, 1fr)", self.css)
        self.assertIn("flex-direction: row", self.css)
        self.assertIn("flex-direction: column", self.css)
        self.assertRegex(self.css, r"\.header-subtitle\s*\{[^}]*display:\s*none")


class TestCustomGames(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "index.html").read_text(encoding="utf-8")
        cls.app_js = (ROOT / "assets" / "js" / "app.js").read_text(encoding="utf-8")

    def test_html_contains_add_game_ids(self):
        for element_id in ADD_GAME_IDS:
            with self.subTest(id=element_id):
                self.assertIn(f'id="{element_id}"', self.html)

    def test_no_random_feature_in_html_or_app(self):
        self.assertNotIn('id="random-pick"', self.html)
        self.assertNotIn("Jeu au hasard", self.html)
        self.assertNotIn("randomPick", self.app_js)
        self.assertNotIn("handleRandomPick", self.app_js)

    def test_add_game_form_is_submitted(self):
        self.assertIn('id="add-game-form"', self.html)
        self.assertIn("addEventListener('submit'", self.app_js)

    def test_web_search_prefills_form(self):
        self.assertIn('id="web-search-input"', self.html)
        self.assertIn('/api/search', self.app_js)
        self.assertIn('prefillFromWeb', self.app_js)


if __name__ == "__main__":
    unittest.main()
