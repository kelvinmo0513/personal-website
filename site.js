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

// Publication toggles: BibTeX and full author lists
document.addEventListener('click', function (e) {
  var btn = e.target.closest('[data-toggle]');
  if (!btn) return;
  var pub = btn.closest('.pub');
  if (btn.dataset.toggle === 'bib') {
    var open = pub.querySelector('.pub-bib').classList.toggle('open');
    btn.setAttribute('aria-expanded', open);
  } else if (btn.dataset.toggle === 'authors') {
    var shown = pub.classList.toggle('authors-open');
    btn.setAttribute('aria-expanded', shown);
    btn.textContent = shown ? 'fewer authors' : btn.dataset.label;
  }
});
