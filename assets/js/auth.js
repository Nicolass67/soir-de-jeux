(function () {
  'use strict';

  // Authentification côté serveur (server.py) : cookie de session httpOnly,
  // mots de passe hachés PBKDF2. Aucune donnée sensible n'est stockée ici.
  var currentUsername = null;

  function getElement(id) {
    return document.getElementById(id);
  }

  function api(path, options) {
    var settings = options || {};
    settings.credentials = 'same-origin';
    settings.headers = Object.assign({ 'Content-Type': 'application/json' }, settings.headers || {});
    return fetch(path, settings);
  }

  function showOverlay() {
    var overlay = getElement('auth-overlay');
    if (overlay) {
      overlay.removeAttribute('hidden');
    }
    document.body.classList.add('auth-locked');
  }

  function hideOverlay() {
    var overlay = getElement('auth-overlay');
    if (overlay) {
      overlay.setAttribute('hidden', '');
    }
    document.body.classList.remove('auth-locked');
    var logoutBtn = getElement('auth-logout');
    if (logoutBtn) {
      logoutBtn.removeAttribute('hidden');
    }
    var logoutFooter = getElement('auth-logout-footer');
    if (logoutFooter) {
      logoutFooter.removeAttribute('hidden');
    }
    checkVersion();
  }

  function checkVersion() {
    fetch('/api/version', { credentials: 'same-origin' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) {
        if (data && data.update_available) {
          var banner = getElement('version-banner');
          if (banner) banner.removeAttribute('hidden');
        }
      })
      .catch(function () {});
  }

  function showLoginError(message) {
    var error = getElement('login-error');
    if (error) {
      error.textContent = message;
      error.removeAttribute('hidden');
    }
  }

  function login(username, password) {
    return api('/api/login', {
      method: 'POST',
      body: JSON.stringify({ username: username, password: password })
    }).then(function (response) {
      return response.json().then(function (data) {
        if (!response.ok) {
          showLoginError(data.error || 'Identifiant ou mot de passe incorrect.');
          return false;
        }
        currentUsername = data.username;
        hideOverlay();
        if (window.GameApp && window.GameApp.init) {
          window.GameApp.init();
        }
        return true;
      });
    }).catch(function () {
      showLoginError('Serveur inaccessible. Vérifiez que python server.py est lancé.');
      return false;
    });
  }

  function changePassword(currentPassword, nextPassword) {
    if (!nextPassword || nextPassword.length < 8) {
      return Promise.resolve('Le nouveau mot de passe doit contenir au moins 8 caractères.');
    }
    return api('/api/change-password', {
      method: 'POST',
      body: JSON.stringify({ currentPassword: currentPassword, newPassword: nextPassword })
    }).then(function (response) {
      return response.json().then(function (data) {
        return response.ok ? '' : (data.error || 'Mot de passe actuel incorrect.');
      });
    }).catch(function () {
      return 'Serveur inaccessible.';
    });
  }

  function showLogoutConfirm() {
    var el = getElement('logout-confirm');
    if (el) el.removeAttribute('hidden');
  }

  function hideLogoutConfirm() {
    var el = getElement('logout-confirm');
    if (el) el.setAttribute('hidden', '');
  }

  function logout() {
    return api('/api/logout', { method: 'POST' })
      .catch(function () { /* Déconnexion locale même si le serveur est absent. */ })
      .then(function () {
        currentUsername = null;
        showOverlay();
        var logoutBtn = getElement('auth-logout');
        if (logoutBtn) {
          logoutBtn.setAttribute('hidden', '');
        }
        var logoutFooter = getElement('auth-logout-footer');
        if (logoutFooter) {
          logoutFooter.setAttribute('hidden', '');
        }
      });
  }

  function checkSession() {
    return api('/api/me').then(function (response) {
      if (!response.ok) {
        throw new Error('session');
      }
      return response.json();
    }).then(function (data) {
      currentUsername = data.username;
      hideOverlay();
      if (window.GameApp && window.GameApp.init) {
        window.GameApp.init();
      }
      return true;
    }).catch(function () {
      showOverlay();
      return false;
    });
  }

  function init() {
    var form = getElement('login-form');
    if (form) {
      form.addEventListener('submit', function (event) {
        event.preventDefault();
        var userEl = getElement('login-username');
        var passEl = getElement('login-password');
        login(userEl ? userEl.value.trim() : '', passEl ? passEl.value : '');
      });
    }
    var changeForm = getElement('change-password-form');
    if (changeForm) {
      changeForm.addEventListener('submit', function (event) {
        event.preventDefault();
        var currentEl = getElement('change-current-password');
        var nextEl = getElement('change-new-password');
        var message = getElement('change-password-message');
        changePassword(currentEl ? currentEl.value : '', nextEl ? nextEl.value : '')
          .then(function (error) {
            if (message) {
              message.textContent = error || 'Mot de passe mis à jour.';
              message.removeAttribute('hidden');
            }
            if (!error) {
              changeForm.reset();
            }
          });
      });
    }
    var logoutBtn = getElement('auth-logout');
    if (logoutBtn) {
      logoutBtn.addEventListener('click', function () { showLogoutConfirm(); });
    }
    var logoutFooter = getElement('auth-logout-footer');
    if (logoutFooter) {
      logoutFooter.addEventListener('click', function () { showLogoutConfirm(); });
    }
    var confirmYes = getElement('logout-confirm-yes');
    if (confirmYes) {
      confirmYes.addEventListener('click', function () { hideLogoutConfirm(); logout(); });
    }
    var confirmNo = getElement('logout-confirm-no');
    if (confirmNo) {
      confirmNo.addEventListener('click', function () { hideLogoutConfirm(); });
    }
    checkVersion();
    var toggleChange = getElement('auth-change-toggle');
    if (toggleChange) {
      toggleChange.addEventListener('click', function () {
        var panel = getElement('change-password-panel');
        if (panel) {
          if (panel.hasAttribute('hidden')) {
            panel.removeAttribute('hidden');
          } else {
            panel.setAttribute('hidden', '');
          }
        }
      });
    }
    checkSession();
  }

  window.GameAuth = {
    isAuthenticated: function () { return currentUsername !== null; },
    currentUser: function () { return currentUsername; },
    login: login,
    logout: logout,
    changePassword: changePassword
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
