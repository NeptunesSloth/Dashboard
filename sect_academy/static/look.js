// Which palette the page wears: Clay by day, Neptune by night.
// A plain script in <head> (the page allows no inline script), so the choice is on <html> before anything is painted.
// "Auto" follows the system setting; "Day" or "Night", chosen in Settings, is remembered on this device only.
(function () {
  var KEY = 'sect.look';
  var root = document.documentElement;
  var dark = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;
  var held = null;                                // the choice, when storage is blocked: it lasts for this visit
  function read() { try { return localStorage.getItem(KEY); } catch (_) { return held; } }
  function pref() { var v = read(); return v === 'day' || v === 'night' ? v : 'auto'; }
  function apply() {
    var p = pref();
    var look = p === 'auto' ? (dark && dark.matches ? 'night' : 'day') : p;
    var was = root.getAttribute('data-look');
    root.setAttribute('data-look', look);
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', look === 'night' ? '#050920' : '#f1dfc6');
    if (was && was !== look) document.dispatchEvent(new CustomEvent('lookchange', { detail: look }));
    return look;
  }
  window.studyLook = {
    pref: pref,                                   // 'auto' | 'day' | 'night'
    now: function () { return root.getAttribute('data-look') === 'night' ? 'night' : 'day'; },
    set: function (v) {
      var ok = v === 'day' || v === 'night';
      held = ok ? v : null;
      try { if (ok) localStorage.setItem(KEY, v); else localStorage.removeItem(KEY); } catch (_) { /* blocked: held above */ }
      return apply();
    },
  };
  if (dark) { if (dark.addEventListener) dark.addEventListener('change', apply); else if (dark.addListener) dark.addListener(apply); }
  window.addEventListener('storage', function (e) { if (e.key === KEY) apply(); });      // changed in another tab
  apply();
})();
