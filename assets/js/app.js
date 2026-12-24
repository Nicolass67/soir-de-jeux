(function () {
  'use strict';

  var FAVORITES_KEY = 'jeuxFavoris';
  var selectedId = null;

  function getElement(id) {
    return document.getElementById(id);
  }

  function parseInteger(value) {
    if (value === null || value === undefined || value === '') {
      return null;
    }
    var parsed = parseInt(value, 10);
    return isNaN(parsed) ? null : parsed;
  }

  function collectChips(containerId) {
    var container = getElement(containerId);
    if (!container) {
      return [];
    }
    var values = [];
    var chips = container.querySelectorAll('.chip--active');
    for (var i = 0; i < chips.length; i++) {
      var value = chips[i].getAttribute('data-value');
      if (value) {
        values.push(value);
      }
    }
    return values;
  }

  function getCriteria() {
    var searchInput = getElement('search-input');
    var search = searchInput ? String(searchInput.value || '').trim() : '';
    var sortSelect = getElement('sort-select');
    var tri = sortSelect ? sortSelect.value : '';
    return {
      search: search === '' ? null : search,
      joueurs: parseInteger(getElement('joueurs-input') ? getElement('joueurs-input').value : ''),
      age: parseInteger(getElement('age-input') ? getElement('age-input').value : ''),
      dureeMax: parseInteger(getElement('duree-input') ? getElement('duree-input').value : ''),
      types: collectChips('types-filter'),
      themes: collectChips('themes-filter'),
      difficulteMax: parseInteger(getElement('difficulte-input') ? getElement('difficulte-input').value : ''),
      tri: tri === '' ? null : tri
    };
  }

  function loadFavorites() {
    try {
      var raw = localStorage.getItem(FAVORITES_KEY);
      if (!raw) {
        return [];
      }
      var parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? parsed : [];
    } catch (e) {
      return [];
    }
  }

  function saveFavorites(favorites) {
    try {
      localStorage.setItem(FAVORITES_KEY, JSON.stringify(favorites));
    } catch (e) {
      // Storage unavailable: favorites remain in memory only.
    }
  }

  function updateFavoritesCount(favorites) {
    var count = getElement('favorites-count');
    if (count) {
      count.textContent = String(favorites.length);
    }
  }

  function createMetaItem(text) {
    var item = document.createElement('span');
    item.className = 'meta-item';
    item.textContent = text;
    return item;
  }

  function createCard(game, favorites) {
    var card = document.createElement('article');
    card.className = 'game-card';
    if (selectedId !== null && game.id === selectedId) {
      card.classList.add('game-card--selected');
    }
    card.setAttribute('data-id', game.id);

    var title = document.createElement('h3');
    title.textContent = game.titre || '';

    var description = document.createElement('p');
    description.textContent = game.description || '';

    var badges = document.createElement('div');
    var typeBadge = document.createElement('span');
    typeBadge.className = 'badge badge--type';
    typeBadge.textContent = game.type || '';
    var themeBadge = document.createElement('span');
    themeBadge.className = 'badge badge--theme';
    themeBadge.textContent = game.theme || '';
    badges.appendChild(typeBadge);
    badges.appendChild(themeBadge);

    var meta = document.createElement('div');
    meta.className = 'meta';
    meta.appendChild(createMetaItem(game.nbJoueursMin + '-' + game.nbJoueursMax + ' joueurs'));
    meta.appendChild(createMetaItem('Dès ' + game.ageMin + ' ans'));
    meta.appendChild(createMetaItem(game.dureeMin + '-' + game.dureeMax + ' min'));
    meta.appendChild(createMetaItem('Note ' + game.noteMoyenne + '/5'));
    meta.appendChild(createMetaItem('Difficulté ' + game.difficulte + '/5'));
    meta.appendChild(createMetaItem(game.annee + ' · ' + game.editeur));

    var favoriteBtn = document.createElement('button');
    favoriteBtn.type = 'button';
    favoriteBtn.className = 'favorite-btn';
    var isFavorite = favorites.indexOf(game.id) !== -1;
    if (isFavorite) {
      favoriteBtn.classList.add('favorite-btn--active');
    }
    favoriteBtn.setAttribute('aria-label', isFavorite ? 'Retirer des favoris' : 'Ajouter aux favoris');
    favoriteBtn.setAttribute('aria-pressed', isFavorite ? 'true' : 'false');
    favoriteBtn.textContent = isFavorite ? '♥ Favori' : '♡ Favori';
    favoriteBtn.setAttribute('data-id', game.id);

    card.appendChild(title);
    card.appendChild(description);
    card.appendChild(badges);
    card.appendChild(meta);
    card.appendChild(favoriteBtn);
    return card;
  }

  function render() {
    var grid = getElement('results-grid');
    var count = getElement('results-count');
    var emptyState = getElement('empty-state');
    if (!grid) {
      return;
    }
    var games = Array.isArray(window.GAMES_DATA) ? window.GAMES_DATA : [];
    var criteria = getCriteria();
    var results = window.GameFilters
      ? window.GameFilters.filterGames(games, criteria)
      : games.slice();

    grid.innerHTML = '';
    var favorites = loadFavorites();
    for (var i = 0; i < results.length; i++) {
      grid.appendChild(createCard(results[i], favorites));
    }

    if (count) {
      count.textContent = results.length + ' jeu(s) trouvé(s)';
    }
    if (emptyState) {
      if (results.length === 0) {
        emptyState.removeAttribute('hidden');
      } else {
        emptyState.setAttribute('hidden', '');
      }
    }
    updateFavoritesCount(favorites);
  }

  function toggleFavorite(id) {
    if (!id) {
      return;
    }
    var favorites = loadFavorites();
    var index = favorites.indexOf(id);
    if (index === -1) {
      favorites.push(id);
    } else {
      favorites.splice(index, 1);
    }
    saveFavorites(favorites);
    render();
  }

  function resetFilters() {
    selectedId = null;
    ['search-input', 'joueurs-input', 'age-input', 'duree-input'].forEach(function (id) {
      var el = getElement(id);
      if (el) {
        el.value = '';
      }
    });
    ['difficulte-input', 'sort-select'].forEach(function (id) {
      var el = getElement(id);
      if (el) {
        el.value = '';
      }
    });
    ['types-filter', 'themes-filter'].forEach(function (id) {
      var container = getElement(id);
      if (container) {
        var chips = container.querySelectorAll('.chip--active');
        for (var i = 0; i < chips.length; i++) {
          chips[i].classList.remove('chip--active');
        }
      }
    });
    render();
  }

  function handleRandomPick() {
    var games = Array.isArray(window.GAMES_DATA) ? window.GAMES_DATA : [];
    if (!window.GameFilters) {
      return;
    }
    var picked = window.GameFilters.randomPick(games, getCriteria());
    if (!picked) {
      selectedId = null;
      render();
      return;
    }
    selectedId = picked.id;
    render();
  }

  function bindChips(containerId) {
    var container = getElement(containerId);
    if (!container) {
      return;
    }
    container.addEventListener('click', function (event) {
      var target = event.target;
      var chip = target && target.closest ? target.closest('.chip') : null;
      if (!chip || !container.contains(chip)) {
        return;
      }
      if (chip.classList.contains('chip--active')) {
        chip.classList.remove('chip--active');
      } else {
        chip.classList.add('chip--active');
      }
      render();
    });
  }

  function bindInput(id) {
    var el = getElement(id);
    if (!el) {
      return;
    }
    el.addEventListener('input', render);
    el.addEventListener('change', render);
  }

  function init() {
    bindInput('search-input');
    bindInput('joueurs-input');
    bindInput('age-input');
    bindInput('duree-input');
    bindInput('difficulte-input');
    bindInput('sort-select');
    bindChips('types-filter');
    bindChips('themes-filter');

    var resetBtn = getElement('reset-filters');
    if (resetBtn) {
      resetBtn.addEventListener('click', resetFilters);
    }

    var randomBtn = getElement('random-pick');
    if (randomBtn) {
      randomBtn.addEventListener('click', handleRandomPick);
    }

    var grid = getElement('results-grid');
    if (grid) {
      grid.addEventListener('click', function (event) {
        var target = event.target;
        var btn = target && target.closest ? target.closest('.favorite-btn') : null;
        if (btn) {
          toggleFavorite(btn.getAttribute('data-id'));
        }
      });
    }

    render();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }

  window.GameApp = {
    init: init,
    render: render,
    getCriteria: getCriteria,
    resetFilters: resetFilters,
    randomPick: handleRandomPick,
    toggleFavorite: toggleFavorite
  };
})();
