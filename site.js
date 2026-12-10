// Theme: follow the system unless the visitor picked one
(function () {
  var root = document.documentElement;
  var media = window.matchMedia('(prefers-color-scheme: dark)');

  function stored() {
    try { return localStorage.getItem('theme'); } catch (e) { return null; }
  }
  function resolve() {
    var t = root.getAttribute('data-theme') || (media.matches ? 'dark' : 'light');
    root.setAttribute('data-theme-resolved', t);
    return t;
  }

  resolve();
  media.addEventListener('change', resolve);

  document.getElementById('theme-toggle').addEventListener('click', function () {
    var next = resolve() === 'dark' ? 'light' : 'dark';
    root.setAttribute('data-theme', next);
    try { localStorage.setItem('theme', next); } catch (e) {}
    resolve();
  });
})();

// Publication BibTeX toggle
document.addEventListener('click', function (e) {
  var btn = e.target.closest('[data-toggle="bib"]');
  if (!btn) return;
  var pub = btn.closest('.pub');
  var open = pub.querySelector('.pub-bib').classList.toggle('open');
  btn.setAttribute('aria-expanded', open);
});
