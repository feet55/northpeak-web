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
