/* NorthPeak Staffing – small progressive enhancements (no dependencies) */
(function () {
  'use strict';

  // mobile menu
  var burger = document.querySelector('.burger');
  var nav = document.getElementById('nav');
  if (burger && nav) {
    burger.addEventListener('click', function () {
      var open = nav.classList.toggle('open');
      burger.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
    nav.addEventListener('click', function (e) {
      if (e.target.closest('a')) { nav.classList.remove('open'); burger.setAttribute('aria-expanded', 'false'); }
    });
  }

  // scroll reveal
  var items = document.querySelectorAll('.reveal');
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { if (en.isIntersecting) { en.target.classList.add('in'); io.unobserve(en.target); } });
    }, { rootMargin: '0px 0px -8% 0px', threshold: 0.08 });
    items.forEach(function (el) { io.observe(el); });
  } else {
    items.forEach(function (el) { el.classList.add('in'); });
  }

  // active section in the nav (homepage)
  var links = document.querySelectorAll('.main-nav a[data-anchor]');
  if (links.length && 'IntersectionObserver' in window) {
    var map = {};
    links.forEach(function (a) { var s = document.getElementById(a.dataset.anchor); if (s) map[a.dataset.anchor] = a; });
    var so = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting && map[en.target.id]) {
          links.forEach(function (a) { a.removeAttribute('aria-current'); });
          map[en.target.id].setAttribute('aria-current', 'true');
        }
      });
    }, { rootMargin: '-45% 0px -50% 0px' });
    Object.keys(map).forEach(function (id) { so.observe(document.getElementById(id)); });
  }

  // modals (<dialog>)
  function openModal(id) {
    var d = document.getElementById(id);
    if (!d || typeof d.showModal !== 'function') return false;
    var f = d.querySelector('iframe[data-src]');
    if (f && !f.getAttribute('src')) f.setAttribute('src', f.dataset.src);
    d.showModal();
    document.documentElement.style.overflow = 'hidden';
    return true;
  }
  document.addEventListener('click', function (e) {
    var t = e.target.closest('[data-modal]');
    if (t) { if (openModal(t.dataset.modal)) e.preventDefault(); return; }
    var c = e.target.closest('[data-close]');
    if (c) { c.closest('dialog').close(); return; }
    if (e.target.tagName === 'DIALOG') e.target.close(); // click on backdrop
  });
  document.querySelectorAll('dialog').forEach(function (d) {
    d.addEventListener('close', function () { document.documentElement.style.overflow = ''; });
  });


  // Open positions (live from RecruitCRM via /api/jobs)
  var jl = document.querySelector('[data-jobs]');
  if (jl) {
    var T = JSON.parse(jl.dataset.jobs), all = [];
    var cnt = document.querySelector('[data-jobs-count]'), q = document.querySelector('[data-jobs-search]');
    var modal = document.getElementById('job-modal');
    var esc = function (x) { var d = document.createElement('div'); d.textContent = x || ''; return d.innerHTML; };
    var loc = function (j) { return [j.city, j.locality && j.locality !== j.city ? j.locality : ''].filter(Boolean).join(', '); };
    var applyUrl = function (j) { return jl.dataset.applyBase + encodeURIComponent(j.id) + '?source=Website'; };
    var render = function () {
      var term = (q && q.value || '').toLowerCase().trim();
      var list = all.filter(function (j) { return !term || (j.title + ' ' + loc(j)).toLowerCase().indexOf(term) > -1; });
      cnt.textContent = T.count.replace('{n}', list.length);
      jl.innerHTML = list.length ? list.map(function (j, i) {
        return '<article class="job-card"><div><h2>' + esc(j.title) + '</h2><p class="job-loc">' + esc(loc(j)) + '</p></div>' +
          '<div class="job-actions"><button type="button" class="btn-outline" data-job="' + all.indexOf(j) + '">' + esc(T.detail) + '</button>' +
          '<a class="btn-copper" href="' + applyUrl(j) + '" target="_blank" rel="noopener">' + esc(T.apply) + ' ↗</a></div></article>';
      }).join('') : '<p class="jobs-msg">' + esc(T.empty) + '</p>';
    };
    jl.addEventListener('click', function (e) {
      var b = e.target.closest('[data-job]'); if (!b || !modal) return;
      var j = all[+b.dataset.job];
      modal.querySelector('h2').textContent = j.title;
      modal.querySelector('.job-modal-loc').textContent = loc(j);
      modal.querySelector('.job-modal-body').innerHTML = j.html;   // sanitised on the server
      modal.querySelector('[data-job-apply]').href = applyUrl(j);
      modal.showModal(); document.documentElement.style.overflow = 'hidden';
    });
    if (q) q.addEventListener('input', render);
    fetch('/api/jobs', { headers: { Accept: 'application/json' } }).then(function (r) { return r.json(); }).then(function (d) {
      all = d.jobs || []; jl.removeAttribute('aria-busy'); render();
      if (d.error) throw new Error(d.error);
    }).catch(function () {
      if (!all.length) jl.innerHTML = '<p class="jobs-msg">' + esc(T.error) + '</p>';
      var fb = document.querySelector('[data-jobs-fallback]'); if (fb) fb.hidden = false;
    });
  }

  // Google reviews strip: one review at a time, rotates every 12 s, pauses on hover/focus
  document.querySelectorAll('[data-reviews]').forEach(function (box) {
    var items = box.querySelectorAll('.review');
    if (items.length < 2) return;
    var i = 0, paused = false;
    box.addEventListener('mouseenter', function () { paused = true; });
    box.addEventListener('mouseleave', function () { paused = false; });
    box.addEventListener('focusin', function () { paused = true; });
    box.addEventListener('focusout', function () { paused = false; });
    setInterval(function () {
      if (paused || document.hidden) return;
      var cur = items[i];
      cur.classList.add('is-fading');
      setTimeout(function () {
        cur.hidden = true; cur.classList.remove('is-fading', 'is-active');
        i = (i + 1) % items.length;
        var nx = items[i];
        nx.classList.add('is-fading'); nx.hidden = false; nx.classList.add('is-active');
        requestAnimationFrame(function () { nx.classList.remove('is-fading'); });
      }, 450);
    }, 12000);
  });

  // CV template switcher
  var img = document.getElementById('tpl-img');
  var btns = document.querySelectorAll('.tpl-btn');
  btns.forEach(function (b) {
    b.addEventListener('click', function () {
      btns.forEach(function (x) { x.setAttribute('aria-pressed', 'false'); });
      b.setAttribute('aria-pressed', 'true');
      if (img) {
        img.style.opacity = '0';
        setTimeout(function () { img.src = b.dataset.tpl; img.alt = b.textContent + ' CV'; img.style.opacity = '1'; }, 180);
      }
    });
  });
})();
