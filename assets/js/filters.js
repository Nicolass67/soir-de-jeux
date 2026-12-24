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

  function randomPick(games, criteria) {
    var filtered = filterGames(games, criteria);
    if (filtered.length === 0) {
      return null;
    }
    var index = Math.floor(Math.random() * filtered.length);
    return filtered[index];
  }

  window.GameFilters = {
    filterGames: filterGames,
    randomPick: randomPick
  };
})();
