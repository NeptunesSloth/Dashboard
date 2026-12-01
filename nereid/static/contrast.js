// Contrast sets (server: contrast.py): items that are easy to mix up, asked back to back with the other members as
// the options, then shown side by side with what tells them apart. Practice only: the server opens a practice
// session, so nothing is rescheduled. This file draws; it grades and decides nothing.

/* The practice session: /study?kind=contrast&course=…(&set=…). The session runner in main.js plays it. */
export const contrastSession = (api, course, set) => api('/api/contrast/session', { course: course || '', set: set || '' });

const study = (course, set) => `/study?kind=contrast&course=${encodeURIComponent(course)}${set ? `&set=${encodeURIComponent(set)}` : ''}`;

/* The card after a set's questions: the members side by side and the line that tells them apart. */
export function contrastCard(c, lang, esc) {
  const tongue = lang ? ` lang="${esc(lang)}"` : '';
  const sentence = (m) => {              // a gapped sentence, whole, its answer marked (bold and underlined, not colour)
    const full = esc(m.a); const key = esc(m.key || '');
    const at = key ? full.toLowerCase().indexOf(key.toLowerCase()) : -1;
    return at < 0 ? full : `${full.slice(0, at)}<b class="cs-key">${full.slice(at, at + key.length)}</b>${full.slice(at + key.length)}`;
  };
  const member = (m) => `<div class="cs-m"><div class="cs-a${m.glyph ? ' cs-glyph' : ''}"${tongue}>${m.key ? sentence(m) : esc(m.a)}</div>
    ${m.kana ? `<div class="yomi" lang="ja">${esc(m.kana)}</div>` : ''}${m.rom ? `<div class="rom">${esc(m.rom)}</div>` : ''}
    ${m.b ? `<div class="cs-b">${esc(m.b)}</div>` : ''}</div>`;
  const more = Number(c.more) > 0 ? `<p class="dim small">${Number(c.more)} more in this set ${Number(c.more) === 1 ? 'is' : 'are'} left out: not met yet, set aside, or due for review today. What tells the whole set apart is shown once all of it can be asked.</p>` : '';
  return `<p class="ask">Side by side</p>
    <div class="introcard cs-card"><span class="newtag">Contrast set</span><h2>${esc(c.title)}</h2>
      ${c.apart ? `<p class="cs-apart"><b>What tells them apart:</b> ${esc(c.apart)}</p>` : ''}
      <div class="cs-cols" data-n="${Math.min(5, (c.members || []).length)}">${(c.members || []).map(member).join('')}</div>${more}</div>
    <div class="foot"><button class="btn primary big" id="s-next">Continue</button></div>`;
}

/* The course's entry in the Library (with the number of sets ready), or nothing. ``key``: a track or a course id. */
export function contrastEntry(ov, key, esc, num) {
  const n = num(((ov && ov.aids && ov.aids.contrast) || {})[key]);
  return n > 0 ? `<a class="btn" href="${esc(study(key))}" data-link>Contrast sets <span class="num">${n}</span></a>` : '';
}

/* A unit's page: under each item that belongs to a set, "Often confused with …" and a link to practise the set. */
export async function contrastLines(ctx, cid, uid) {
  const { api, esc, view } = ctx;
  const r = await api(`/api/contrast/unit?course=${encodeURIComponent(cid)}&unit=${encodeURIComponent(uid)}`);
  if (!r || r.ok === false || r.off) return;
  Object.entries(r.items || {}).forEach(([item, sets]) => {
    const tr = [...view.querySelectorAll('tr[data-item]')].find((x) => x.dataset.item === item);
    const cell = tr && tr.children[1];
    if (!cell || cell.querySelector('.cs-line')) return;
    sets.forEach((s) => {
      const p = document.createElement('span');
      p.className = 'cs-line small';
      p.innerHTML = `Often confused with ${(s.with || []).map((w) => `<i>${esc(w)}</i>`).join(', ')}.${s.ready ? ` <a href="${esc(study(r.course, s.set))}" data-link aria-label="Compare: ${esc(s.title)}">Compare them</a>` : ''}`;
      cell.append(p);
    });
  });
}
