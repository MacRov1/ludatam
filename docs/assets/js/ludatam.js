/* LUDATAM - filtros de catálogo y utilidades de interfaz.
   Ruta: docs/assets/js/ludatam.js (cargado desde mkdocs.yml extra_javascript)
   Sin dependencias externas; todo se ejecuta en el navegador local.
   Relaciones: docs/assets/css/ludatam/*.css (estilos de catálogo y filtros) */
(function () {
  'use strict';

  function normalize(value) {
    return String(value || '')
      .toLocaleLowerCase('es')
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .trim();
  }

  function initCatalog(root) {
    var cards = Array.prototype.slice.call(root.querySelectorAll('.ludatam-card'));
    var controls = Array.prototype.slice.call(root.querySelectorAll('.ludatam-filter'));
    var search = root.querySelector('.ludatam-search');
    var reset = root.querySelector('.ludatam-reset');
    var count = root.querySelector('.ludatam-count');
    var empty = root.querySelector('.ludatam-empty');

    if (!cards.length) {
      return;
    }

    function apply() {
      var active = controls
        .filter(function (control) { return control.value !== ''; })
        .map(function (control) { return [control.getAttribute('data-filter'), control.value]; });
      var query = normalize(search ? search.value : '');
      var visible = 0;

      cards.forEach(function (card) {
        var matches = active.every(function (pair) {
          return (card.getAttribute('data-' + pair[0]) || '') === pair[1];
        });

        if (matches && query) {
          matches = normalize(card.getAttribute('data-search') || card.textContent).indexOf(query) !== -1;
        }

        card.hidden = !matches;
        if (matches) {
          visible += 1;
        }
      });

      if (count) {
        count.textContent = visible + ' de ' + cards.length + ' resultados';
      }
      if (empty) {
        empty.hidden = visible !== 0;
      }
    }

    controls.forEach(function (control) {
      control.addEventListener('change', apply);
    });

    if (search) {
      search.addEventListener('input', apply);
    }

    if (reset) {
      reset.addEventListener('click', function () {
        controls.forEach(function (control) { control.value = ''; });
        if (search) {
          search.value = '';
        }
        apply();
      });
    }

    apply();
  }

  function initHeader() {
    var header = document.querySelector('.ludatam-header');
    if (!header) {
      return;
    }
    var onScroll = function () {
      header.classList.toggle('is-scrolled', window.scrollY > 8);
    };
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
  }

  function initDropdowns() {
    var items = Array.prototype.slice.call(document.querySelectorAll('.ludatam-nav__item--has-children'));
    if (!items.length) {
      return;
    }

    var coarse = window.matchMedia('(hover: none), (pointer: coarse)');

    function closeAll(except) {
      items.forEach(function (item) {
        if (item === except) {
          return;
        }
        item.classList.remove('is-open');
        var link = item.querySelector('.ludatam-nav__link');
        if (link) {
          link.setAttribute('aria-expanded', 'false');
        }
      });
    }

    items.forEach(function (item) {
      var link = item.querySelector('.ludatam-nav__link');
      if (!link) {
        return;
      }

      link.addEventListener('click', function (event) {
        // En pantallas táctiles el primer toque abre el menú y el segundo navega.
        if (coarse.matches && !item.classList.contains('is-open')) {
          event.preventDefault();
          closeAll(item);
          item.classList.add('is-open');
          link.setAttribute('aria-expanded', 'true');
        }
      });

      link.addEventListener('keydown', function (event) {
        if (event.key === 'Escape') {
          item.classList.remove('is-open');
          link.setAttribute('aria-expanded', 'false');
          link.focus();
        }
        if (event.key === 'ArrowDown') {
          var first = item.querySelector('.ludatam-nav__sublink');
          if (first) {
            event.preventDefault();
            item.classList.add('is-open');
            link.setAttribute('aria-expanded', 'true');
            first.focus();
          }
        }
      });
    });

    document.addEventListener('click', function (event) {
      if (!event.target.closest || !event.target.closest('.ludatam-nav__item--has-children')) {
        closeAll(null);
      }
    });

    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape') {
        closeAll(null);
      }
    });
  }

  function initHeroTilt() {
    var hero = document.querySelector('.ludatam-hero');
    var visual = document.querySelector('.ludatam-hero__visual');
    if (!hero || !visual) {
      return;
    }

    var reduce = window.matchMedia('(prefers-reduced-motion: reduce)');
    var fine = window.matchMedia('(hover: hover) and (pointer: fine)');
    var MAX_DEG = 6.5;
    var EASE = 0.14;

    var frame = null;
    var currentX = 0;
    var currentY = 0;
    var targetX = 0;
    var targetY = 0;

    function apply(nowX, nowY) {
      visual.style.transform = 'perspective(950px) rotateY(' + nowX.toFixed(3) + 'deg) rotateX(' + nowY.toFixed(3) + 'deg)';
    }

    function tick() {
      frame = null;
      currentX += (targetX - currentX) * EASE;
      currentY += (targetY - currentY) * EASE;
      apply(currentX, currentY);
      if (Math.abs(targetX - currentX) > 0.04 || Math.abs(targetY - currentY) > 0.04) {
        frame = requestAnimationFrame(tick);
      } else if (Math.abs(targetX) < 0.04 && Math.abs(targetY) < 0.04) {
        visual.style.transform = '';
      }
    }

    function schedule() {
      if (!frame) {
        frame = requestAnimationFrame(tick);
      }
    }

    function onMove(event) {
      var rect = visual.getBoundingClientRect();
      var nx = ((event.clientX - (rect.left + rect.width / 2)) / (rect.width / 2));
      var ny = ((event.clientY - (rect.top + rect.height / 2)) / (rect.height / 2));
      nx = Math.max(-1.15, Math.min(1.15, nx));
      ny = Math.max(-1.15, Math.min(1.15, ny));
      targetX = nx * MAX_DEG;
      targetY = -ny * MAX_DEG;
      schedule();
    }

    function onLeave() {
      targetX = 0;
      targetY = 0;
      schedule();
    }

    function syncEnabled() {
      var enabled = fine.matches && !reduce.matches;
      if (enabled) {
        hero.addEventListener('mousemove', onMove);
        hero.addEventListener('mouseleave', onLeave);
      } else {
        hero.removeEventListener('mousemove', onMove);
        hero.removeEventListener('mouseleave', onLeave);
        if (frame) {
          cancelAnimationFrame(frame);
          frame = null;
        }
        targetX = 0;
        targetY = 0;
        currentX = 0;
        currentY = 0;
        visual.style.transform = '';
      }
    }

    syncEnabled();

    var onMediaChange = function () { syncEnabled(); };
    if (reduce.addEventListener) { reduce.addEventListener('change', onMediaChange); }
    if (fine.addEventListener) { fine.addEventListener('change', onMediaChange); }
  }

  function initImages() {
    function fallback(img) {
      if (img.getAttribute('data-ludatam-fallback') === '1') {
        return;
      }
      img.setAttribute('data-ludatam-fallback', '1');
      var note = document.createElement('span');
      note.className = 'ludatam-img-missing';
      note.textContent = 'Imagen no disponible: ' + (img.getAttribute('alt') || 'sin descripción');
      img.replaceWith(note);
    }

    document.querySelectorAll('.md-content img').forEach(function (img) {
      img.addEventListener('error', function () {
        fallback(img);
      });
      // La imagen puede haber fallado antes de registrar el listener.
      if (img.complete && img.naturalWidth === 0) {
        fallback(img);
      }
    });
  }

  function init() {
    document.querySelectorAll('.ludatam-catalog').forEach(initCatalog);
    initHeader();
    initDropdowns();
    initHeroTilt();
    initImages();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
