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

  function validateCustomGame(values) {
    if (!values.titre) {
      return 'Le titre est requis.';
    }
    if (!values.description) {
      return 'La description est requise.';
    }
    if (values.nbJoueursMin === null || values.nbJoueursMin < 1) {
      return 'Le nombre minimum de joueurs doit être d’au moins 1.';
    }
    if (values.nbJoueursMax === null || values.nbJoueursMax < values.nbJoueursMin) {
      return 'Le nombre maximum de joueurs doit être supérieur ou égal au minimum.';
    }
    if (values.ageMin === null || values.ageMin < 0) {
      return 'L’âge minimum doit être renseigné (0 ou plus).';
    }
    if (values.dureeMin === null || values.dureeMin < 1) {
      return 'La durée minimale doit être d’au moins 1 minute.';
    }
    if (values.dureeMax === null || values.dureeMax < values.dureeMin) {
      return 'La durée maximale doit être supérieure ou égale à la durée minimale.';
    }
    if (TYPES.indexOf(values.type) === -1) {
      return 'Choisissez un type de jeu.';
    }
    if (THEMES.indexOf(values.theme) === -1) {
      return 'Choisissez un thème.';
    }
    if (values.difficulte === null || values.difficulte < 1 || values.difficulte > 5) {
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
      titre: fieldValue('game-titre'),
      description: fieldValue('game-description'),
      editeur: fieldValue('game-editeur') || 'Mes jeux',
      nbJoueursMin: fieldInteger('game-joueurs-min', null),
      nbJoueursMax: fieldInteger('game-joueurs-max', null),
      ageMin: fieldInteger('game-age-min', null),
      dureeMin: fieldInteger('game-duree-min', null),
      dureeMax: fieldInteger('game-duree-max', null),
      annee: fieldInteger('game-annee', new Date().getFullYear()),
      type: fieldValue('game-type'),
      theme: fieldValue('game-theme'),
      difficulte: fieldInteger('game-difficulte', null),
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

    var game = {
      id: 'perso-' + Date.now().toString(36),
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

    var customGames = loadCustomGames();
    customGames.push(game);
    saveCustomGames(customGames);
    pushStateToServer();
    showFormMessage('success', '« ' + game.titre + ' » a été ajouté à votre collection.');
    var form = getElement('add-game-form');
    if (form) {
      form.reset();
    }
    render();
    return game;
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
    { key: 'joueurs', question: 'Combien de joueurs serez-vous ?', options: [
      { label: '2 joueurs', value: 2 }, { label: '3 joueurs', value: 3 },
      { label: '4 joueurs', value: 4 }, { label: '5 joueurs et plus', value: 5 } ] },
    { key: 'age', question: 'Quel âge a le plus jeune joueur ?', options: [
      { label: '6 à 9 ans', value: 8 }, { label: '10 à 12 ans', value: 11 },
      { label: '13 ans et plus', value: 13 }, { label: '18 ans et plus', value: 18 } ] },
    { key: 'dureeMax', question: 'Combien de temps pour la partie ?', options: [
      { label: 'Moins de 30 minutes', value: 30 }, { label: 'Environ 1 heure', value: 60 },
      { label: '1 h 30 maximum', value: 90 }, { label: '2 heures et plus', value: 120 } ] },
    { key: 'types', question: 'Quel type de jeu vous attire ?', options: [
      { label: 'Stratégie', value: ['Stratégie'] }, { label: 'Familial', value: ['Familial'] },
      { label: 'Abstrait', value: ['Abstrait'] }, { label: 'Ambiance', value: ['Ambiance'] },
      { label: 'Coopératif', value: ['Coopératif'] }, { label: 'Bluff', value: ['Bluff'] } ] },
    { key: 'themes', question: 'Quel univers préférez-vous ?', options: [
      { label: 'Fantastique', value: ['Fantastique'] }, { label: 'Science-fiction', value: ['Science-fiction'] },
      { label: 'Historique', value: ['Historique'] }, { label: 'Animaux', value: ['Animaux'] },
      { label: 'Aventure', value: ['Aventure'] }, { label: 'Abstrait', value: ['Abstrait'] } ] },
    { key: 'difficulteMax', question: 'Quelle difficulté ?', options: [
      { label: 'Facile (1 à 2)', value: 2 }, { label: 'Moyenne (3)', value: 3 },
      { label: 'Difficile (4 à 5)', value: 5 } ] }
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
    getElement('quiz-idle').setAttribute('hidden', '');
    getElement('quiz-results').setAttribute('hidden', '');
    progress.removeAttribute('hidden');
    questionEl.textContent = question.question;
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
    var ranked = window.GameFilters && window.GameFilters.recommendGames
      ? window.GameFilters.recommendGames(getAllGames(), quizState.answers, [])
      : getAllGames().slice();
    var perfect = 0;
    for (var i = 0; i < ranked.length; i++) {
      var g = ranked[i];
      var ok = true;
      if (quizState.answers.joueurs !== undefined
        && !(g.nbJoueursMin <= quizState.answers.joueurs && quizState.answers.joueurs <= g.nbJoueursMax)) { ok = false; }
      if (quizState.answers.age !== undefined && !(g.ageMin <= quizState.answers.age)) { ok = false; }
      if (quizState.answers.dureeMax !== undefined && !(g.dureeMax <= quizState.answers.dureeMax)) { ok = false; }
      if (quizState.answers.types && !(quizState.answers.types.indexOf(g.type) !== -1)) { ok = false; }
      if (quizState.answers.themes && !(quizState.answers.themes.indexOf(g.theme) !== -1)) { ok = false; }
      if (quizState.answers.difficulteMax !== undefined && !(g.difficulte <= quizState.answers.difficulteMax)) { ok = false; }
      if (ok) { perfect++; }
    }
    var picked = ranked.slice(0, 3);
    quizState.shownIds = picked.map(function (g) { return g.id; });
    grid.innerHTML = '';
    var favorites = loadFavorites();
    for (var j = 0; j < picked.length; j++) {
      grid.appendChild(createCard(picked[j], favorites));
    }
    resultsEl.removeAttribute('hidden');
    var title = getElement('quiz-results-title');
    if (title) {
      title.textContent = perfect >= 3 ? 'Trois jeux, trois excellentes idées' : 'Les trois jeux les plus proches';
    }
    var sub = getElement('quiz-results-sub');
    if (sub) {
      sub.textContent = perfect >= 3
        ? 'Ils correspondent à toutes vos réponses. Le Reroll propose trois autres.'
        : 'Moins de trois correspondances parfaites : voici les plus proches. Le Reroll propose trois autres.';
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
      grid.appendChild(createCard(picked[i], favorites));
    }
    quizState.shownIds = quizState.shownIds.concat(picked.map(function (g) { return g.id; }));
  }

  function quizStart() {
    quizState = { step: 0, answers: {}, shownIds: [] };
    quizShowStep();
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
    var quizGrid = getElement('quiz-results-grid');
    if (quizGrid) {
      quizGrid.addEventListener('click', function (event) {
        var favBtn = event.target && event.target.closest
          ? event.target.closest('.favorite-btn') : null;
        if (favBtn) {
          toggleFavorite(favBtn.getAttribute('data-id'));
        }
        var delBtn = event.target && event.target.closest
          ? event.target.closest('.delete-btn') : null;
        if (delBtn && window.confirm('Supprimer ce jeu de votre collection ?')) {
          deleteCustomGame(delBtn.getAttribute('data-id'));
        }
      });
    }
  }

  var initialized = false;

  function init() {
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

    var grid = getElement('results-grid');
    if (grid) {
      grid.addEventListener('click', function (event) {
        var target = event.target;
        var favBtn = target && target.closest ? target.closest('.favorite-btn') : null;
        if (favBtn) {
          toggleFavorite(favBtn.getAttribute('data-id'));
          return;
        }
        var delBtn = target && target.closest ? target.closest('.delete-btn') : null;
        if (delBtn) {
          var id = delBtn.getAttribute('data-id');
          if (window.confirm('Supprimer ce jeu de votre collection ?')) {
            deleteCustomGame(id);
          }
        }
      });
    }

    render();
    syncStateFromServer();
    bindQuiz();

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
    var featuredGrid = getElement('featured-grid');
    if (featuredGrid) {
      featuredGrid.addEventListener('click', function (event) {
        var favBtn = event.target && event.target.closest
          ? event.target.closest('.favorite-btn') : null;
        if (favBtn) {
          toggleFavorite(favBtn.getAttribute('data-id'));
        }
        var delBtn = event.target && event.target.closest
          ? event.target.closest('.delete-btn') : null;
        if (delBtn && window.confirm('Supprimer ce jeu de votre collection ?')) {
          deleteCustomGame(delBtn.getAttribute('data-id'));
        }
      });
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
