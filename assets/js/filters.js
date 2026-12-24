(function () {
  'use strict';

  function matchesCriteria(game, criteria) {
    if (!criteria) {
      return true;
    }

    if (criteria.search !== null && criteria.search !== undefined) {
      var search = String(criteria.search).trim().toLowerCase();
      if (search !== '') {
        var titre = String(game.titre || '').toLowerCase();
        var description = String(game.description || '').toLowerCase();
        if (titre.indexOf(search) === -1 && description.indexOf(search) === -1) {
          return false;
        }
      }
    }

    if (criteria.joueurs !== null && criteria.joueurs !== undefined) {
      if (!(game.nbJoueursMin <= criteria.joueurs && criteria.joueurs <= game.nbJoueursMax)) {
        return false;
      }
    }

    if (criteria.age !== null && criteria.age !== undefined) {
      if (!(game.ageMin <= criteria.age)) {
        return false;
      }
    }

    if (criteria.dureeMax !== null && criteria.dureeMax !== undefined) {
      if (!(game.dureeMax <= criteria.dureeMax)) {
        return false;
      }
    }

    if (Array.isArray(criteria.types) && criteria.types.length > 0) {
      if (criteria.types.indexOf(game.type) === -1) {
        return false;
      }
    }

    if (Array.isArray(criteria.themes) && criteria.themes.length > 0) {
      if (criteria.themes.indexOf(game.theme) === -1) {
        return false;
      }
    }

    if (criteria.difficulteMax !== null && criteria.difficulteMax !== undefined) {
      if (!(game.difficulte <= criteria.difficulteMax)) {
        return false;
      }
    }

    return true;
  }

  function filterGames(games, criteria) {
    if (!Array.isArray(games)) {
      return [];
    }

    var safeCriteria = criteria || {};

    var filtered = games.filter(function (game) {
      return matchesCriteria(game, safeCriteria);
    });

    var tri = safeCriteria.tri;
    if (tri === 'popularite') {
      filtered.sort(function (a, b) {
        return (b.popularite || 0) - (a.popularite || 0);
      });
    } else if (tri === 'note') {
      filtered.sort(function (a, b) {
        return (b.noteMoyenne || 0) - (a.noteMoyenne || 0);
      });
    } else if (tri === 'duree') {
      filtered.sort(function (a, b) {
        return (a.dureeMin || 0) - (b.dureeMin || 0);
      });
    } else if (tri === 'titre') {
      filtered.sort(function (a, b) {
        return String(a.titre || '').localeCompare(String(b.titre || ''));
      });
    }

    return filtered;
  }

  function scoreGame(game, answers) {
    var a = answers || {};
    var score = 0;
    var answered = 0;
    if (a.joueurs !== null && a.joueurs !== undefined) {
      answered++;
      if (game.nbJoueursMin <= a.joueurs && a.joueurs <= game.nbJoueursMax) { score++; }
    }
    if (a.age !== null && a.age !== undefined) {
      answered++;
      if (game.ageMin <= a.age) { score++; }
    }
    if (a.dureeMax !== null && a.dureeMax !== undefined) {
      answered++;
      if (game.dureeMax <= a.dureeMax) { score++; }
    }
    if (a.types && a.types.length > 0) {
      answered++;
      if (a.types.indexOf(game.type) !== -1) { score++; }
    }
    if (a.themes && a.themes.length > 0) {
      answered++;
      if (a.themes.indexOf(game.theme) !== -1) { score++; }
    }
    if (a.difficulteMax !== null && a.difficulteMax !== undefined) {
      answered++;
      if (game.difficulte <= a.difficulteMax) { score++; }
    }
    return { score: score, answered: answered };
  }

  function recommendGames(games, answers, excludeIds) {
    if (!Array.isArray(games)) {
      return [];
    }
    var excluded = Array.isArray(excludeIds) ? excludeIds : [];
    var scored = games.map(function (game) {
      var s = scoreGame(game, answers);
      return { game: game, score: s.score, answered: s.answered };
    }).filter(function (entry) {
      return excluded.indexOf(entry.game.id) === -1;
    });
    scored.sort(function (a, b) {
      if (b.score !== a.score) { return b.score - a.score; }
      if ((b.game.popularite || 0) !== (a.game.popularite || 0)) {
        return (b.game.popularite || 0) - (a.game.popularite || 0);
      }
      return (b.game.noteMoyenne || 0) - (a.game.noteMoyenne || 0);
    });
    return scored.map(function (entry) { return entry.game; });
  }

  window.GameFilters = {
    filterGames: filterGames,
    recommendGames: recommendGames
  };
})();
