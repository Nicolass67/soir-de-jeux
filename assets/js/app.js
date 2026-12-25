(function () {
  'use strict';

  var FAVORITES_KEY = 'jeuxFavoris';
  var CUSTOM_KEY = 'jeuxPersos';
  var HIDDEN_KEY = 'jeuxSupprimes';

  function setUserKeys(username) {
    if (username) {
      FAVORITES_KEY = 'jeuxFavoris:' + username;
      CUSTOM_KEY = 'jeuxPersos:' + username;
      HIDDEN_KEY = 'jeuxSupprimes:' + username;
    }
  }

  function syncStateFromServer() {
    fetch('/api/state', { credentials: 'same-origin' })
      .then(function (response) {
        if (!response.ok) {
          throw new Error('state');
        }
        return response.json();
      })
      .then(function (data) {
        saveCustomGames(Array.isArray(data.customGames) ? data.customGames : []);
        saveFavorites(Array.isArray(data.favorites) ? data.favorites : []);
        saveHiddenIds(Array.isArray(data.hiddenIds) ? data.hiddenIds : []);
        render();
      })
      .catch(function () {
        // Serveur indisponible : on garde le cache local du navigateur.
      });
  }

  function pushStateToServer() {
    fetch('/api/state', {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        customGames: loadCustomGames(),
        favorites: loadFavorites(),
        hiddenIds: loadHiddenIds()
      })
    }).catch(function () {
      // Le cache local reste la source de repli.
    });
  }
  var TYPES = ['Stratégie', 'Familial', 'Abstrait', 'Ambiance', 'Coopératif', 'Bluff'];
  var THEMES = ['Fantastique', 'Science-fiction', 'Historique', 'Animaux', 'Aventure', 'Abstrait'];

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

  function parseNumber(value) {
    if (value === null || value === undefined || value === '') {
      return null;
    }
    var parsed = parseFloat(value);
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

  /* ---------- Persistance ---------- */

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
      // Stockage indisponible : les favoris restent en mémoire.
    }
  }

  function isValidCustomGame(game) {
    return game && typeof game === 'object'
      && typeof game.id === 'string' && game.id !== ''
      && typeof game.titre === 'string' && game.titre.trim() !== ''
      && typeof game.description === 'string' && game.description.trim() !== ''
      && typeof game.nbJoueursMin === 'number' && typeof game.nbJoueursMax === 'number'
      && typeof game.ageMin === 'number'
      && typeof game.dureeMin === 'number' && typeof game.dureeMax === 'number'
      && typeof game.type === 'string' && typeof game.theme === 'string'
      && typeof game.difficulte === 'number'
      && typeof game.noteMoyenne === 'number' && typeof game.popularite === 'number'
      && typeof game.annee === 'number' && typeof game.editeur === 'string';
  }

  function loadCustomGames() {
    try {
      var raw = localStorage.getItem(CUSTOM_KEY);
      if (!raw) {
        return [];
      }
      var parsed = JSON.parse(raw);
      if (!Array.isArray(parsed)) {
        return [];
      }
      return parsed.filter(isValidCustomGame);
    } catch (e) {
      return [];
    }
  }

  function saveCustomGames(games) {
    try {
      localStorage.setItem(CUSTOM_KEY, JSON.stringify(games));
    } catch (e) {
      // Stockage indisponible : les jeux ajoutés restent en mémoire.
    }
  }

  function loadHiddenIds() {
    try {
      var raw = localStorage.getItem(HIDDEN_KEY);
      if (!raw) {
        return [];
      }
      var parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? parsed.filter(function (id) { return typeof id === 'string'; }) : [];
    } catch (e) {
      return [];
    }
  }

  function saveHiddenIds(ids) {
    try {
      localStorage.setItem(HIDDEN_KEY, JSON.stringify(ids));
    } catch (e) {
      // Stockage indisponible : les suppressions restent en mémoire.
    }
  }

  function getAllGames() {
    var catalog = Array.isArray(window.GAMES_DATA) ? window.GAMES_DATA : [];
    var hidden = loadHiddenIds();
    var visible = catalog.filter(function (game) {
      return hidden.indexOf(game.id) === -1;
    });
    return visible.concat(loadCustomGames());
  }

  function isCustomGame(id) {
    return typeof id === 'string' && id.indexOf('perso-') === 0;
  }

  /* ---------- Rendu ---------- */

  function updateStats(allGames, favorites) {
    var total = getElement('total-games-count');
    if (total) {
      total.textContent = String(allGames.length);
    }
    var customCount = getElement('custom-games-count');
    if (customCount) {
      customCount.textContent = String(loadCustomGames().length);
    }
    var favCount = getElement('favorites-count');
    if (favCount) {
      favCount.textContent = String(favorites.length);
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
    card.setAttribute('data-id', game.id);
    if (game.type) {
      card.setAttribute('data-type', game.type);
    }

    var top = document.createElement('div');
    top.className = 'game-card__top';

    var initial = document.createElement('span');
    initial.className = 'game-card__initial';
    initial.setAttribute('aria-hidden', 'true');
    initial.textContent = (game.titre || '?').charAt(0).toUpperCase();

    var badges = document.createElement('div');
    badges.className = 'game-card__badges';
    var typeBadge = document.createElement('span');
    typeBadge.className = 'badge badge--type';
    typeBadge.textContent = game.type || '';
    var themeBadge = document.createElement('span');
    themeBadge.className = 'badge badge--theme';
    themeBadge.textContent = game.theme || '';
    badges.appendChild(typeBadge);
    badges.appendChild(themeBadge);
    top.appendChild(initial);
    top.appendChild(badges);

    var title = document.createElement('h3');
    title.textContent = game.titre || '';
    if (game.image) {
      var img = document.createElement('img');
      img.src = game.image;
      img.alt = game.titre || '';
      img.className = 'game-card__img';
      img.loading = 'lazy';
      img.onerror = function () { this.remove(); };
      card.appendChild(img);
    }

    var description = document.createElement('p');
    description.textContent = game.description || '';

    var meta = document.createElement('div');
    meta.className = 'meta';
    meta.appendChild(createMetaItem(game.nbJoueursMin + '-' + game.nbJoueursMax + ' joueurs'));
    meta.appendChild(createMetaItem(game.dureeMin + '-' + game.dureeMax + ' min'));
    meta.appendChild(createMetaItem('Dès ' + game.ageMin + ' ans'));
    meta.appendChild(createMetaItem(game.noteMoyenne + '/5'));
    meta.appendChild(createMetaItem('Difficulté ' + game.difficulte + '/5'));
    meta.appendChild(createMetaItem(game.annee + ' · ' + game.editeur));

    var foot = document.createElement('div');
    foot.className = 'game-card__foot';

    if (isCustomGame(game.id)) {
      var ownBadge = document.createElement('span');
      ownBadge.className = 'own-badge';
      ownBadge.textContent = 'Mon jeu';
      foot.appendChild(ownBadge);
    }

    var favoriteBtn = document.createElement('button');
    favoriteBtn.type = 'button';
    favoriteBtn.className = 'favorite-btn';
    var isFavorite = favorites.indexOf(game.id) !== -1;
    if (isFavorite) {
      favoriteBtn.classList.add('favorite-btn--active');
    }
    favoriteBtn.setAttribute('aria-label', isFavorite ? 'Retirer des favoris' : 'Ajouter aux favoris');
    favoriteBtn.setAttribute('aria-pressed', isFavorite ? 'true' : 'false');
    favoriteBtn.textContent = 'Favori';
    favoriteBtn.setAttribute('data-id', game.id);
    foot.appendChild(favoriteBtn);

    var editBtn = document.createElement('button');
    editBtn.type = 'button';
    editBtn.className = 'edit-btn';
    editBtn.setAttribute('aria-label', 'Modifier ' + (game.titre || 'ce jeu'));
    editBtn.textContent = 'Modifier';
    editBtn.setAttribute('data-id', game.id);
    foot.appendChild(editBtn);

    var deleteBtn = document.createElement('button');
    deleteBtn.type = 'button';
    deleteBtn.className = 'delete-btn';
    deleteBtn.setAttribute('aria-label', 'Supprimer ' + (game.titre || 'ce jeu'));
    deleteBtn.textContent = 'Supprimer';
    deleteBtn.setAttribute('data-id', game.id);
    foot.appendChild(deleteBtn);

    card.appendChild(top);
    card.appendChild(title);
    card.appendChild(description);
    card.appendChild(meta);
    card.appendChild(foot);
    return card;
  }

  function render() {
    var grid = getElement('results-grid');
    var count = getElement('results-count');
    var emptyState = getElement('empty-state');
    if (!grid) {
      return;
    }
    var allGames = getAllGames();
    var criteria = getCriteria();
    var results = window.GameFilters
      ? window.GameFilters.filterGames(allGames, criteria)
      : allGames.slice();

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
    updateStats(allGames, favorites);
    renderFeatured();
  }

  /* ---------- Favoris ---------- */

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
    pushStateToServer();
    render();
  }

  /* ---------- Filtres ---------- */

  function resetFilters() {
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

  function toggleFiltersPanel() {
    var panel = getElement('filtres');
    var toggle = getElement('filters-toggle');
    var body = getElement('filters-body');
    if (!panel || !toggle || !body) {
      return;
    }
    var collapsed = panel.classList.toggle('filters-collapsed');
    toggle.setAttribute('aria-expanded', collapsed ? 'false' : 'true');
    toggle.textContent = collapsed ? 'Afficher' : 'Masquer';
  }

  /* ---------- Jeux personnels ---------- */

  function fieldValue(id) {
    var el = getElement(id);
    return el ? String(el.value || '').trim() : '';
  }

  function fieldNumber(id, fallback) {
    var parsed = parseNumber(fieldValue(id));
    return parsed === null ? fallback : parsed;
  }

  function fieldInteger(id, fallback) {
    var parsed = parseInteger(fieldValue(id));
    return parsed === null ? fallback : parsed;
  }

  function showFormMessage(kind, message) {
    var error = getElement('form-error');
    var success = getElement('form-success');
    if (error) {
      if (kind === 'error') {
        error.textContent = message;
        error.removeAttribute('hidden');
      } else {
        error.setAttribute('hidden', '');
      }
    }
    if (success) {
      if (kind === 'success') {
        success.textContent = message;
        success.removeAttribute('hidden');
      } else {
        success.setAttribute('hidden', '');
      }
    }
  }

  var editingId = null;

  function validateCustomGame(values) {
    if (values.nbJoueursMin < 1) {
      return 'Le nombre minimum de joueurs doit être d’au moins 1.';
    }
    if (values.nbJoueursMax < values.nbJoueursMin) {
      return 'Le nombre maximum de joueurs doit être supérieur ou égal au minimum.';
    }
    if (values.ageMin < 0) {
      return 'L’âge minimum doit être de 0 ou plus.';
    }
    if (values.dureeMin < 1) {
      return 'La durée minimale doit être d’au moins 1 minute.';
    }
    if (values.dureeMax < values.dureeMin) {
      return 'La durée maximale doit être supérieure ou égale à la durée minimale.';
    }
    if (values.difficulte < 1 || values.difficulte > 5) {
      return 'La difficulté doit être comprise entre 1 et 5.';
    }
    if (values.noteMoyenne < 0 || values.noteMoyenne > 5) {
      return 'La note moyenne doit être comprise entre 0 et 5.';
    }
    if (values.popularite < 0 || values.popularite > 100) {
      return 'La popularité doit être comprise entre 0 et 100.';
    }
    if (values.annee < 1900 || values.annee > 2100) {
      return 'L’année doit être comprise entre 1900 et 2100.';
    }
    return null;
  }

  function addGame() {
    var values = {
      titre: fieldValue('game-titre') || 'Jeu sans titre',
      description: fieldValue('game-description') || 'Aucune description.',
      editeur: fieldValue('game-editeur') || 'Mes jeux',
      nbJoueursMin: fieldInteger('game-joueurs-min', 2),
      nbJoueursMax: fieldInteger('game-joueurs-max', 4),
      ageMin: fieldInteger('game-age-min', 6),
      dureeMin: fieldInteger('game-duree-min', 30),
      dureeMax: fieldInteger('game-duree-max', 60),
      annee: fieldInteger('game-annee', new Date().getFullYear()),
      type: fieldValue('game-type') || 'Familial',
      theme: fieldValue('game-theme') || 'Aventure',
      difficulte: fieldInteger('game-difficulte', 3),
      noteMoyenne: fieldNumber('game-note', 4.0),
      popularite: fieldInteger('game-popularite', 50),
      cooperative: !!getElement('game-cooperative') && getElement('game-cooperative').checked,
      hasard: !!getElement('game-hasard') && getElement('game-hasard').checked
    };

    var error = validateCustomGame(values);
    if (error) {
      showFormMessage('error', error);
      return null;
    }

    var rawImage = fieldValue('game-image');
    if (!rawImage && editingId && isCustomGame(editingId)) {
      var existingGames = loadCustomGames();
      for (var e = 0; e < existingGames.length; e++) {
        if (existingGames[e].id === editingId && existingGames[e].image) { rawImage = existingGames[e].image; }
      }
    }
    var game = {
      id: editingId && isCustomGame(editingId) ? editingId : 'perso-' + Date.now().toString(36),
      titre: values.titre,
      description: values.description,
      nbJoueursMin: values.nbJoueursMin,
      nbJoueursMax: values.nbJoueursMax,
      ageMin: values.ageMin,
      dureeMin: values.dureeMin,
      dureeMax: values.dureeMax,
      type: values.type,
      theme: values.theme,
      difficulte: values.difficulte,
      noteMoyenne: values.noteMoyenne,
      popularite: values.popularite,
      cooperative: values.cooperative,
      hasard: values.hasard,
      annee: values.annee,
      editeur: values.editeur
    };
    if (rawImage) { game.image = rawImage; }

    var customGames = loadCustomGames();
    if (editingId && isCustomGame(editingId)) {
      for (var i = 0; i < customGames.length; i++) {
        if (customGames[i].id === editingId) {
          customGames[i] = game;
        }
      }
    } else {
      if (editingId) {
        var hidden = loadHiddenIds();
        if (hidden.indexOf(editingId) === -1) {
          hidden.push(editingId);
          saveHiddenIds(hidden);
        }
      }
      customGames.push(game);
    }
    saveCustomGames(customGames);
    pushStateToServer();
    showFormMessage('success', '« ' + game.titre + ' » a été mis à jour.');
    var form = getElement('add-game-form');
    if (form) {
      form.reset();
    }
    cancelEdit();
    render();
    return game;
  }

  function setField(id, value) {
    var el = getElement(id);
    if (el) {
      el.value = value === undefined || value === null ? '' : value;
    }
  }

  function startEdit(id) {
    var game = null;
    var all = getAllGames();
    for (var i = 0; i < all.length; i++) {
      if (all[i].id === id) {
        game = all[i];
      }
    }
    if (!game) {
      return;
    }
    editingId = id;
    setField('game-titre', game.titre);
    setField('game-description', game.description);
    setField('game-editeur', game.editeur);
    setField('game-joueurs-min', game.nbJoueursMin);
    setField('game-joueurs-max', game.nbJoueursMax);
    setField('game-age-min', game.ageMin);
    setField('game-duree-min', game.dureeMin);
    setField('game-duree-max', game.dureeMax);
    setField('game-annee', game.annee);
    setField('game-type', game.type);
    setField('game-theme', game.theme);
    setField('game-difficulte', game.difficulte);
    setField('game-note', game.noteMoyenne);
    setField('game-popularite', game.popularite);
    setField('game-image', game.image || '');
    var coop = getElement('game-cooperative');
    if (coop) { coop.checked = !!game.cooperative; }
    var hasard = getElement('game-hasard');
    if (hasard) { hasard.checked = !!game.hasard; }
    var banner = getElement('edit-banner');
    if (banner) {
      banner.removeAttribute('hidden');
      var label = getElement('edit-banner-title');
      if (label) {
        label.textContent = 'Modification de « ' + (game.titre || '') + ' »';
      }
    }
    var submit = getElement('add-game-submit');
    if (submit) {
      submit.textContent = 'Enregistrer les modifications';
    }
    showView('add');
    var titreEl = getElement('game-titre');
    if (titreEl) {
      titreEl.focus();
    }
  }

  function cancelEdit() {
    editingId = null;
    var banner = getElement('edit-banner');
    if (banner) {
      banner.setAttribute('hidden', '');
    }
    var submit = getElement('add-game-submit');
    if (submit) {
      submit.textContent = 'Ajouter le jeu';
    }
  }

  function deleteCustomGame(id) {
    if (!id) {
      return;
    }
    if (isCustomGame(id)) {
      saveCustomGames(loadCustomGames().filter(function (game) {
        return game.id !== id;
      }));
    } else {
      var hidden = loadHiddenIds();
      if (hidden.indexOf(id) === -1) {
        hidden.push(id);
        saveHiddenIds(hidden);
      }
    }
    saveFavorites(loadFavorites().filter(function (favId) {
      return favId !== id;
    }));
    pushStateToServer();
    render();
    var quizResults = getElement('quiz-results');
    if (quizResults && !quizResults.hasAttribute('hidden')) {
      quizShowResults();
    }
  }

  /* ---------- Vues / navigation ---------- */

  function showView(name) {
    var panels = document.querySelectorAll('[data-view-panel]');
    for (var i = 0; i < panels.length; i++) {
      var isActive = panels[i].getAttribute('data-view-panel') === name;
      if (isActive) {
        panels[i].removeAttribute('hidden');
        panels[i].classList.add('view--active');
      } else {
        panels[i].setAttribute('hidden', '');
        panels[i].classList.remove('view--active');
      }
    }
    var buttons = document.querySelectorAll('.nav-btn[data-view]');
    for (var j = 0; j < buttons.length; j++) {
      var active = buttons[j].getAttribute('data-view') === name;
      if (active) {
        buttons[j].classList.add('nav-btn--active');
        buttons[j].setAttribute('aria-current', 'page');
      } else {
        buttons[j].classList.remove('nav-btn--active');
        buttons[j].removeAttribute('aria-current');
      }
    }
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  function renderFeatured() {
    var grid = getElement('featured-grid');
    if (!grid) {
      return;
    }
    var sorted = getAllGames().slice().sort(function (a, b) {
      return (b.popularite || 0) - (a.popularite || 0);
    }).slice(0, 6);
    grid.innerHTML = '';
    var favorites = loadFavorites();
    for (var i = 0; i < sorted.length; i++) {
      grid.appendChild(createCard(sorted[i], favorites));
    }
  }

  /* ---------- Questionnaire guidé ---------- */

  var QUIZ_QUESTIONS = [
    { key: 'joueurs', question: 'Combien de joueurs serez-vous autour de la table ?', help: 'Le nombre exact. Un jeu à 2 joueurs ne convient pas à 5 personnes, et inversement.', options: [
      { label: '2 joueurs', value: 2 }, { label: '3 joueurs', value: 3 },
      { label: '4 joueurs', value: 4 }, { label: '5 joueurs', value: 5 },
      { label: '6 joueurs', value: 6 }, { label: '7 joueurs et plus', value: 7 } ] },
    { key: 'age', question: 'Quel est l’âge du joueur le plus jeune ?', help: 'C’est le plus jeune qui compte : le jeu doit être accessible à son âge, même s’il y a des adultes.', options: [
      { label: '5 ans', value: 5 }, { label: '7 ans', value: 7 },
      { label: '9 ans', value: 9 }, { label: '12 ans', value: 12 },
      { label: '14 ans', value: 14 }, { label: '18 ans', value: 18 } ] },
    { key: 'dureeMax', question: 'Quelle est la durée maximale de la partie ?', help: 'Le temps dont vous disposez. Un jeu de 90 minutes ne convient pas si vous avez 30 minutes devant vous.', options: [
      { label: '30 minutes maximum', value: 30 }, { label: '45 minutes maximum', value: 45 },
      { label: '1 heure maximum', value: 60 }, { label: '1 h 30 maximum', value: 90 },
      { label: '2 heures maximum', value: 120 } ] },
    { key: 'types', question: 'Quel type de jeu vous attire le plus ?', help: 'Un seul choix suffit. Vous pouvez aussi passer la question si vous n’avez pas d’envie précise.', options: [
      { label: 'Stratégie', value: ['Stratégie'] }, { label: 'Familial', value: ['Familial'] },
      { label: 'Abstrait', value: ['Abstrait'] }, { label: 'Ambiance', value: ['Ambiance'] },
      { label: 'Coopératif', value: ['Coopératif'] }, { label: 'Bluff', value: ['Bluff'] } ] },
    { key: 'themes', question: 'Quel univers préférez-vous ?', help: 'Le décor du jeu, pas son type : fantastique, science-fiction, histoire, animaux…', options: [
      { label: 'Fantastique', value: ['Fantastique'] }, { label: 'Science-fiction', value: ['Science-fiction'] },
      { label: 'Historique', value: ['Historique'] }, { label: 'Animaux', value: ['Animaux'] },
      { label: 'Aventure', value: ['Aventure'] }, { label: 'Abstrait', value: ['Abstrait'] } ] },
    { key: 'difficulteMax', question: 'Quelle difficulté maximale acceptez-vous ?', help: 'La difficulté est notée de 1 (très facile) à 5 (expert). Tout jeu plus difficile que votre choix sera écarté.', options: [
      { label: 'Facile — jusqu’à 2', value: 2 }, { label: 'Moyenne — jusqu’à 3', value: 3 },
      { label: 'Difficile — jusqu’à 4', value: 4 }, { label: 'Expert — jusqu’à 5', value: 5 } ] }
  ];

  var quizState = { step: 0, answers: {}, shownIds: [] };

  function quizSetAnswers(key, value) {
    if (value === undefined) {
      delete quizState.answers[key];
    } else {
      quizState.answers[key] = value;
    }
  }

  function quizShowStep() {
    var question = QUIZ_QUESTIONS[quizState.step];
    var questionEl = getElement('quiz-question');
    var optionsEl = getElement('quiz-options');
    var progress = getElement('quiz-progress');
    var stepEl = getElement('quiz-step');
    if (!questionEl || !optionsEl || !progress || !stepEl) {
      return;
    }
    stepEl.removeAttribute('hidden');
    progress.removeAttribute('hidden');
    var idleEl = getElement('quiz-idle');
    if (idleEl) { idleEl.setAttribute('hidden', ''); }
    questionEl.textContent = question.question;
    var helpEl = getElement('quiz-help');
    if (helpEl) {
      helpEl.textContent = question.help || '';
      if (question.help) {
        helpEl.removeAttribute('hidden');
      } else {
        helpEl.setAttribute('hidden', '');
      }
    }
    var fill = getElement('quiz-progress-fill');
    if (fill) {
      fill.style.width = Math.round(((quizState.step + 1) / QUIZ_QUESTIONS.length) * 100) + '%';
    }
    var label = getElement('quiz-progress-label');
    if (label) {
      label.textContent = 'Question ' + (quizState.step + 1) + ' sur ' + QUIZ_QUESTIONS.length;
    }
    var backBtn = getElement('quiz-back');
    if (backBtn) {
      if (quizState.step > 0) {
        backBtn.removeAttribute('hidden');
      } else {
        backBtn.setAttribute('hidden', '');
      }
    }
    optionsEl.innerHTML = '';
    for (var i = 0; i < question.options.length; i++) {
      (function (option) {
        var btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'quiz-option';
        btn.textContent = option.label;
        btn.addEventListener('click', function () {
          quizSetAnswers(question.key, option.value);
          quizAdvance();
        });
        optionsEl.appendChild(btn);
      })(question.options[i]);
    }
  }

  function quizAdvance() {
    if (quizState.step < QUIZ_QUESTIONS.length - 1) {
      quizState.step++;
      quizShowStep();
    } else {
      quizShowResults();
    }
  }

  function quizIsPerfect(g) {
    if (quizState.answers.joueurs !== undefined
      && !(g.nbJoueursMin <= quizState.answers.joueurs && quizState.answers.joueurs <= g.nbJoueursMax)) { return false; }
    if (quizState.answers.age !== undefined && !(g.ageMin <= quizState.answers.age)) { return false; }
    if (quizState.answers.dureeMax !== undefined && !(g.dureeMax <= quizState.answers.dureeMax)) { return false; }
    if (quizState.answers.types && quizState.answers.types.indexOf(g.type) === -1) { return false; }
    if (quizState.answers.themes && quizState.answers.themes.indexOf(g.theme) === -1) { return false; }
    if (quizState.answers.difficulteMax !== undefined && !(g.difficulte <= quizState.answers.difficulteMax)) { return false; }
    return true;
  }

  function quizShowResults() {
    var grid = getElement('quiz-results-grid');
    var resultsEl = getElement('quiz-results');
    var stepEl = getElement('quiz-step');
    var progress = getElement('quiz-progress');
    if (!grid || !resultsEl) {
      return;
    }
    stepEl.setAttribute('hidden', '');
    progress.setAttribute('hidden', '');
    var idleEl = getElement('quiz-idle');
    if (idleEl) { idleEl.setAttribute('hidden', ''); }
    var ranked = window.GameFilters && window.GameFilters.recommendGames
      ? window.GameFilters.recommendGames(getAllGames(), quizState.answers, [])
      : getAllGames().slice();
    var perfectTotal = 0;
    for (var i = 0; i < ranked.length; i++) {
      if (quizIsPerfect(ranked[i])) { perfectTotal++; }
    }
    var picked = ranked.slice(0, 3);
    quizState.shownIds = picked.map(function (g) { return g.id; });
    grid.innerHTML = '';
    var favorites = loadFavorites();
    for (var j = 0; j < picked.length; j++) {
      var card = createCard(picked[j], favorites);
      var isPerfect = quizIsPerfect(picked[j]);
      card.classList.add(isPerfect ? 'game-card--perfect' : 'game-card--close');
      var badges = card.querySelector('.game-card__badges');
      if (badges) {
        var badge = document.createElement('span');
        badge.className = 'match-badge' + (isPerfect ? ' match-badge--perfect' : ' match-badge--close');
        badge.textContent = isPerfect ? 'Correspondance parfaite' : 'Le plus proche';
        badges.appendChild(badge);
      }
      grid.appendChild(card);
    }
    resultsEl.removeAttribute('hidden');
    var title = getElement('quiz-results-title');
    if (title) {
      title.textContent = perfectTotal >= 3 ? 'Trois jeux, trois excellentes idées' : 'Les trois jeux les plus proches';
    }
    var sub = getElement('quiz-results-sub');
    if (sub) {
      sub.textContent = perfectTotal >= 3
        ? 'Ils correspondent à toutes vos réponses. Le Reroll propose trois autres.'
        : 'Moins de trois jeux correspondent à toutes vos réponses : ceux ci-dessous sont les plus proches. Le Reroll propose trois autres.';
    }
    var note = getElement('quiz-results-note');
    if (note) {
      if (perfectTotal >= 3) {
        note.textContent = 'Ces jeux respectent toutes vos réponses. Le Reroll propose trois autres jeux parmi les correspondances parfaites.';
      } else {
        note.textContent = 'Moins de trois jeux respectaient toutes vos réponses : les jeux ci-dessous sont les plus proches. Le badge « Le plus proche » indique qu’un critère a été assoupli. Le Reroll propose trois autres jeux.';
      }
      note.removeAttribute('hidden');
    }
    var recap = getElement('quiz-recap');
    if (recap) {
      var parts = [];
      if (quizState.answers.joueurs !== undefined) { parts.push(quizState.answers.joueurs + ' joueurs'); }
      if (quizState.answers.age !== undefined) { parts.push('plus jeune : ' + quizState.answers.age + ' ans'); }
      if (quizState.answers.dureeMax !== undefined) { parts.push('durée max : ' + quizState.answers.dureeMax + ' min'); }
      if (quizState.answers.types) { parts.push('type : ' + quizState.answers.types.join(', ')); }
      if (quizState.answers.themes) { parts.push('univers : ' + quizState.answers.themes.join(', ')); }
      if (quizState.answers.difficulteMax !== undefined) { parts.push('difficulté max : ' + quizState.answers.difficulteMax + '/5'); }
      recap.textContent = parts.length ? 'Vos critères : ' + parts.join(' · ') : 'Aucun critère renseigné : les jeux les plus populaires.';
      recap.removeAttribute('hidden');
    }
  }

  function quizReroll() {
    var ranked = window.GameFilters && window.GameFilters.recommendGames
      ? window.GameFilters.recommendGames(getAllGames(), quizState.answers, quizState.shownIds)
      : [];
    var remaining = ranked.length > 0 ? ranked : getAllGames().filter(function (g) {
      return quizState.shownIds.indexOf(g.id) === -1;
    });
    var picked = remaining.slice(0, 3);
    if (picked.length === 0) {
      quizShowResults();
      return;
    }
    var grid = getElement('quiz-results-grid');
    grid.innerHTML = '';
    var favorites = loadFavorites();
    for (var i = 0; i < picked.length; i++) {
      var card = createCard(picked[i], favorites);
      var isPerfect = quizIsPerfect(picked[i]);
      card.classList.add(isPerfect ? 'game-card--perfect' : 'game-card--close');
      var badges = card.querySelector('.game-card__badges');
      if (badges) {
        var badge = document.createElement('span');
        badge.className = 'match-badge' + (isPerfect ? ' match-badge--perfect' : ' match-badge--close');
        badge.textContent = isPerfect ? 'Correspondance parfaite' : 'Le plus proche';
        badges.appendChild(badge);
      }
      grid.appendChild(card);
    }
    quizState.shownIds = quizState.shownIds.concat(picked.map(function (g) { return g.id; }));
  }

  function quizStart() {
    quizState = { step: 0, answers: {}, shownIds: [] };
    quizShowStep();
  }

  function prefillFromWeb(candidate) {
    cancelEdit();
    setField('game-titre', candidate.titre || '');
    setField('game-description', candidate.description || '');
    setField('game-editeur', candidate.editeur || '');
    setField('game-joueurs-min', candidate.nbJoueursMin !== undefined ? candidate.nbJoueursMin : '');
    setField('game-joueurs-max', candidate.nbJoueursMax !== undefined ? candidate.nbJoueursMax : '');
    setField('game-duree-min', candidate.dureeMin !== undefined ? candidate.dureeMin : '');
    setField('game-duree-max', candidate.dureeMax !== undefined ? candidate.dureeMax : '');
    setField('game-annee', candidate.annee !== undefined ? candidate.annee : '');
    setField('game-type', candidate.type || '');
    setField('game-theme', candidate.theme || '');
    setField('game-difficulte', candidate.difficulte !== undefined ? candidate.difficulte : '');
    setField('game-note', candidate.noteMoyenne !== undefined ? candidate.noteMoyenne : '');
    setField('game-popularite', candidate.popularite !== undefined ? candidate.popularite : '');
    setField('game-age-min', candidate.ageMin !== undefined ? candidate.ageMin : '');
    setField('game-image', candidate.image || '');
    var coop = getElement('game-cooperative');
    if (coop) { coop.checked = !!candidate.cooperative; }
    var hasard = getElement('game-hasard');
    if (hasard) { hasard.checked = !!candidate.hasard; }
    var titre = getElement('game-titre');
    if (titre) { titre.focus(); }
    showFormMessage('success', 'Fiche pré-remplie : vérifiez les champs, puis confirmez avec « Ajouter le jeu ».');
  }

  function bindWebSearch() {
    var input = getElement('web-search-input');
    var btn = getElement('web-search-btn');
    var status = getElement('web-search-status');
    var resultsEl = getElement('web-search-results');
    if (!input || !btn || !resultsEl) { return; }
    function run() {
      var q = input.value.trim();
      if (q.length < 2) {
        if (status) { status.hidden = false; status.textContent = 'Tapez d’abord le nom du jeu.'; }
        return;
      }
      if (status) { status.hidden = false; status.textContent = 'Recherche en cours sur Internet…'; }
      btn.disabled = true;
      fetch('/api/search?q=' + encodeURIComponent(q), { credentials: 'same-origin' })
        .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, data: d }; }); })
        .then(function (res) {
          btn.disabled = false;
          if (!res.ok) {
            if (status) { status.hidden = false; status.textContent = 'Recherche impossible pour le moment. Vous pouvez remplir la fiche à la main ci-dessous.'; }
            resultsEl.innerHTML = '';
            return;
          }
          var list = res.data.results || [];
          if (!list.length) {
            if (status) { status.hidden = false; status.textContent = 'Aucun jeu trouvé sur Internet pour « ' + q + ' ». Remplissez la fiche à la main ci-dessous.'; }
            resultsEl.innerHTML = '';
            return;
          }
          if (status) { status.hidden = false; status.textContent = list.length + ' proposition(s) trouvée(s) sur Internet — choisissez-en une, les champs se remplissent.'; }
          resultsEl.innerHTML = '';
          list.forEach(function (c) {
            var card = document.createElement('div');
            card.className = 'web-search-card';
            var meta = [];
            if (c.nbJoueursMin !== undefined) { meta.push(c.nbJoueursMin + '–' + (c.nbJoueursMax || c.nbJoueursMin) + ' joueurs'); }
            if (c.dureeMin !== undefined) { meta.push(c.dureeMin + '–' + (c.dureeMax || c.dureeMin) + ' min'); }
            if (c.annee) { meta.push(String(c.annee)); }
            if (c.type) { meta.push(c.type); }
            if (c.theme) { meta.push(c.theme); }
            var info = document.createElement('div');
            if (c.image) {
              var thumb = document.createElement('img');
              thumb.src = c.image;
              thumb.alt = c.titre || '';
              thumb.className = 'web-search-thumb';
              thumb.loading = 'lazy';
              info.appendChild(thumb);
            }
            var h = document.createElement('h4'); h.textContent = c.titre || '';
            var p = document.createElement('p'); p.textContent = (c.description || '').slice(0, 220);
            info.appendChild(h); info.appendChild(p);
            if (meta.length) {
              var m = document.createElement('p'); m.className = 'meta'; m.textContent = meta.join(' · '); info.appendChild(m);
            }
            var use = document.createElement('button');
            use.type = 'button'; use.className = 'btn btn--primary'; use.textContent = 'Utiliser cette fiche';
            use.addEventListener('click', function () { prefillFromWeb(c); });
            card.appendChild(info); card.appendChild(use);
            resultsEl.appendChild(card);
          });
        })
        .catch(function () {
          btn.disabled = false;
          if (status) { status.hidden = false; status.textContent = 'Recherche impossible pour le moment. Vous pouvez remplir la fiche à la main ci-dessous.'; }
        });
    }
    btn.addEventListener('click', run);
    input.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); run(); } });
  }

  function bindQuiz() {
    var startBtn = getElement('quiz-start');
    if (startBtn) {
      startBtn.addEventListener('click', quizStart);
    }
    var skipBtn = getElement('quiz-skip');
    if (skipBtn) {
      skipBtn.addEventListener('click', function () {
        quizAdvance();
      });
    }
    var backBtn = getElement('quiz-back');
    if (backBtn) {
      backBtn.addEventListener('click', function () {
        if (quizState.step > 0) {
          quizState.step--;
          quizShowStep();
        }
      });
    }
    var rerollBtn = getElement('quiz-reroll');
    if (rerollBtn) {
      rerollBtn.addEventListener('click', quizReroll);
    }
    var restartBtn = getElement('quiz-restart');
    if (restartBtn) {
      restartBtn.addEventListener('click', quizStart);
    }
  }

  function bindCardActions(grid) {
    if (!grid) {
      return;
    }
    grid.addEventListener('click', function (event) {
      var target = event.target;
      var favBtn = target && target.closest ? target.closest('.favorite-btn') : null;
      if (favBtn) {
        toggleFavorite(favBtn.getAttribute('data-id'));
        return;
      }
      var editBtn = target && target.closest ? target.closest('.edit-btn') : null;
      if (editBtn) {
        startEdit(editBtn.getAttribute('data-id'));
        return;
      }
      var delBtn = target && target.closest ? target.closest('.delete-btn') : null;
      if (delBtn && window.confirm('Supprimer ce jeu de votre collection ?')) {
        deleteCustomGame(delBtn.getAttribute('data-id'));
      }
    });
  }

  function setTheme(theme) {
    document.documentElement.setAttribute('data-theme', theme);
    try {
      localStorage.setItem('sdj-theme', theme);
    } catch (e) { }
    var buttons = document.querySelectorAll('.theme-toggle-btn');
    for (var i = 0; i < buttons.length; i++) {
      buttons[i].setAttribute('aria-pressed', theme === 'dark' ? 'true' : 'false');
      var sub = buttons[i].querySelector('.nav-sub');
      if (sub) {
        sub.textContent = theme === 'dark' ? 'Clair' : 'Sombre';
      } else {
        buttons[i].textContent = theme === 'dark' ? 'Mode clair' : 'Mode sombre';
      }
    }
  }

  var passwordToggleBound = false;
  function bindPasswordToggle() {
    var toggle = getElement('login-password-toggle');
    var input = getElement('login-password');
    if (!toggle || !input || passwordToggleBound) { return; }
    passwordToggleBound = true;
    toggle.addEventListener('click', function () {
      var show = input.type === 'password';
      input.type = show ? 'text' : 'password';
      toggle.textContent = show ? 'Masquer' : 'Afficher';
      input.focus();
    });
  }

  var themeBound = false;
  function initTheme() {
    var saved = null;
    try {
      saved = localStorage.getItem('sdj-theme');
    } catch (e) { }
    var theme = saved || (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
    setTheme(theme);
    if (themeBound) {
      return;
    }
    themeBound = true;
    var buttons = document.querySelectorAll('.theme-toggle-btn');
    for (var i = 0; i < buttons.length; i++) {
      (function (button) {
        button.addEventListener('click', function () {
          var current = document.documentElement.getAttribute('data-theme');
          setTheme(current === 'dark' ? 'light' : 'dark');
        });
      })(buttons[i]);
    }
  }

  var initialized = false;
  function init() {
    initTheme();
    bindPasswordToggle();
    if (initialized) {
      return;
    }
    if (window.GameAuth && !window.GameAuth.isAuthenticated()) {
      return;
    }
    initialized = true;
    setUserKeys(window.GameAuth && window.GameAuth.currentUser ? window.GameAuth.currentUser() : null);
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
    var emptyResetBtn = getElement('empty-reset-filters');
    if (emptyResetBtn) {
      emptyResetBtn.addEventListener('click', resetFilters);
    }

    var toggleBtn = getElement('filters-toggle');
    if (toggleBtn) {
      toggleBtn.addEventListener('click', toggleFiltersPanel);
    }

    var form = getElement('add-game-form');
    if (form) {
      form.addEventListener('submit', function (event) {
        event.preventDefault();
        addGame();
      });
    }

    bindCardActions(getElement('results-grid'));
    bindCardActions(getElement('featured-grid'));
    bindCardActions(getElement('quiz-results-grid'));

    var editCancel = getElement('edit-cancel');
    if (editCancel) {
      editCancel.addEventListener('click', function () {
        cancelEdit();
        var form = getElement('add-game-form');
        if (form) {
          form.reset();
        }
      });
    }

    render();
    syncStateFromServer();
    bindQuiz();
    bindWebSearch();

    var navButtons = document.querySelectorAll('.nav-btn[data-view]');
    for (var n = 0; n < navButtons.length; n++) {
      (function (button) {
        button.addEventListener('click', function () {
          showView(button.getAttribute('data-view'));
        });
      })(navButtons[n]);
    }
    var gotoButtons = document.querySelectorAll('[data-goto]');
    for (var g = 0; g < gotoButtons.length; g++) {
      (function (button) {
        button.addEventListener('click', function () {
          showView(button.getAttribute('data-goto'));
        });
      })(gotoButtons[g]);
    }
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
    toggleFavorite: toggleFavorite,
    addGame: addGame,
    deleteCustomGame: deleteCustomGame,
    loadCustomGames: loadCustomGames,
    getAllGames: getAllGames
  };
})();
