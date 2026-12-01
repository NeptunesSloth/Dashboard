// Unit recall from a blank page (server: recall.py), and the two switches in Settings for it and the contrast sets.
// The page shows; the server keeps only the day of a recall and how many points were ticked. What the learner
// writes stays in this page: it is never sent and never saved. Nothing here grades: the ticks are the learner's own.
// It gets the shell's helpers from main.js (ctx: api, esc, num, toast, view, go, refresh).

const ago = (d, num) => { const n = num(d); return n <= 0 ? 'today' : n === 1 ? 'yesterday' : `${n} days ago`; };

/* The unit page's line: the last recall, and the offer when most of the unit has been met. */
export async function unitRecall(ctx, cid, uid) {
  const { api, esc, num, view } = ctx;
  const r = await api(`/api/recall/unit?course=${encodeURIComponent(cid)}&unit=${encodeURIComponent(uid)}`);
  const lede = view.querySelector('.lede');
  if (!r || r.ok === false || r.off || !lede || view.querySelector('#rc-line')) return;
  const last = r.last ? `Recalled ${ago(r.last.days, num)}: ${num(r.last.had)} of ${num(r.last.of)} points.` : '';
  const offer = r.offer ? `<a href="/library?course=${encodeURIComponent(cid)}&unit=${encodeURIComponent(uid)}&recall=1" data-link>Recall this unit from a blank page</a>` : '';
  if (!last && !offer) return;
  const p = document.createElement('p');
  p.className = 'small rc-line'; p.id = 'rc-line';
  p.innerHTML = [esc(last), offer].filter(Boolean).join(' ');
  lede.after(p);
}

/* The page: /library?course=…&unit=…&recall=1 */
export async function renderRecall(ctx, cid, uid) {
  const { api, esc, num, view, toast } = ctx;
  const back = `/library?course=${encodeURIComponent(cid)}&unit=${encodeURIComponent(uid)}`;
  view.innerHTML = '<p class="loading">Loading…</p>';
  const u = await api(`/api/unit?course=${encodeURIComponent(cid)}&unit=${encodeURIComponent(uid)}`);
  if (!u || u.ok === false) { view.innerHTML = `<div class="panel"><p>${esc((u && u.error) || 'Unknown unit.')}</p><a class="btn" href="/library" data-link>Back to the Library</a></div>`; return; }
  view.innerHTML = `<p class="crumb"><a href="${esc(back)}" data-link>${esc(u.title)}</a></p>
    <h1>Recall from a blank page</h1><p class="dim lede"><b>${esc(u.title)}.</b> ${esc(u.goal)}</p>
    <div class="rc-grid" id="rc-grid">
      <section class="panel rc-write" aria-labelledby="rc-h">
        <h2 id="rc-h"><label for="rc-text">Write everything you remember from this unit, in any order. Nothing is checked.</label></h2>
        <p class="dim small" id="rc-d">Typing is optional: you can also say it aloud, or write on paper. What you type stays on this page: it is not saved and not sent anywhere, so leaving or reloading the page clears it.</p>
        <textarea id="rc-text" class="in" rows="14" spellcheck="false" aria-describedby="rc-d"></textarea>
        <div class="row"><button type="button" class="btn primary" id="rc-done">I am done: show the key points</button></div>
      </section>
      <section class="panel rc-points" id="rc-points" hidden aria-labelledby="rc-ph" tabindex="-1"></section>
    </div>`;
  const text = view.querySelector('#rc-text');
  text.focus();
  view.querySelector('#rc-done').onclick = async () => {
    const p = await api(`/api/recall/points?course=${encodeURIComponent(cid)}&unit=${encodeURIComponent(uid)}`);
    if (!p || p.ok === false) { toast((p && p.error) || 'The key points could not be loaded.'); return; }
    text.readOnly = true;
    view.querySelector('.rc-write h2').innerHTML = '<label for="rc-text">What you wrote</label>';
    view.querySelector('#rc-d').textContent = 'It stays here until you leave or reload this page, and is not saved.';
    view.querySelector('#rc-done').remove();
    view.querySelector('#rc-grid').classList.add('two');
    drawPoints(p);
  };

  function drawPoints(p) {
    const box = view.querySelector('#rc-points');
    const pts = p.points || [];
    const total = num(p.total);
    const row = (x) => `<li><label class="rc-pt"><input type="checkbox" data-p="${esc(x.id)}">
      <span><b ${x.item && p.kind === 'language' ? `lang="${esc(p.lang)}"` : ''}>${esc(x.a)}</b>${x.rom ? ` <span class="rom">${esc(x.rom)}</span>` : ''}${x.b ? `<span class="dim"> ${esc(x.b)}</span>` : ''}${x.item ? '' : ' <span class="tag">from the notes</span>'}</span></label></li>`;
    box.innerHTML = `<h2 id="rc-ph">Key points</h2>
      <p class="dim small">Tick each one you had, in any words. Only you mark this: nothing else in the app uses these ticks.
        ${total > pts.length ? `These are ${num(pts.length)} of the unit's ${num(total)} points, picked at random for today; the cards you have not met yet are not among them.` : 'These are the points of the cards you have met.'}</p>
      <ul class="rc-list">${pts.map(row).join('')}</ul>
      <div class="row" id="rc-acts"><button type="button" class="btn primary" id="rc-mark">Done marking</button></div>
      <div id="rc-next" aria-live="polite"></div>`;
    box.hidden = false; box.focus({ preventScroll: true }); box.scrollIntoView({ block: 'nearest' });
    view.querySelector('#rc-mark').onclick = async () => {
      const ticks = [...box.querySelectorAll('[data-p]')];
      const had = ticks.filter((t) => t.checked).map((t) => t.dataset.p);
      const r = await api('/api/recall/mark', { course: cid, unit: uid, shown: pts.map((x) => x.id), had });
      if (!r || r.ok === false) { toast((r && r.error) || 'Not saved.'); return; }
      ticks.forEach((t) => { t.disabled = true; });
      view.querySelector('#rc-acts').remove();
      const missed = pts.filter((x) => x.item && !had.includes(x.id));
      const can = missed.filter((x) => x.forward);
      const next = view.querySelector('#rc-next');
      const head = `<p><b>You had ${num(r.had)} of ${num(r.of)} points.</b> This is kept for the unit's page, with today's date; what you wrote is not.</p>`;
      const done = `<div class="row"><a class="btn" href="${esc(back)}" data-link>Back to the unit</a></div>`;
      if (p.held) { next.innerHTML = `${head}<p class="dim">This device's date looks wrong, so no card can be moved now. Home says what to check.</p>${done}`; return; }
      if (p.studied === false) { next.innerHTML = `${head}<p class="dim">You are not studying this course now, so none of its cards is brought forward: they would not come up in your reviews.</p>${done}`; return; }
      if (!can.length) {
        next.innerHTML = `${head}<p class="dim">${missed.length ? 'The cards of the points you did not tick are already due today, or were reviewed today, so they stay as they are.' : 'There is nothing to bring forward.'}</p>${done}`;
        return;
      }
      next.innerHTML = `${head}<p>The cards of ${num(can.length)} point${can.length === 1 ? '' : 's'} you did not tick can come forward to today's reviews.
        Only the date they come back changes: what the app knows of your memory of them stays as it is.</p>
        <div class="row"><button type="button" class="btn primary" id="rc-fwd">Bring the ones I missed forward (${num(can.length)})</button><a class="btn" href="${esc(back)}" data-link>Leave them as they are</a></div>`;
      view.querySelector('#rc-fwd').onclick = async (e) => {
        e.target.disabled = true;
        const f = await api('/api/recall/forward', { course: cid, unit: uid, items: can.map((x) => x.item) });
        if (!f || f.ok === false) { e.target.disabled = false; toast((f && f.error) || 'Nothing was moved.'); return; }
        const kept = num(f.kept) > 0 ? ` ${num(f.kept)} stayed as they were: so many reviews are due already that more would hold back new items in every course.` : '';
        next.innerHTML = `${head}<p>${f.held ? 'This device\'s date looks wrong, so nothing was moved.' : `${num(f.moved)} card${num(f.moved) === 1 ? '' : 's'} will come up in today's reviews, so Home's count of reviews today rises by as many.${kept}`}</p>
          <div class="row"><a class="btn primary" href="/study" data-link>Study now</a><a class="btn" href="${esc(back)}" data-link>Back to the unit</a></div>`;
        if (ctx.refresh) ctx.refresh();
      };
    };
  }
}

/* Settings: the two switches (kept on the server, recall.py: state["recall"]["off"]). */
export function drawSwitches(el, ctx) {
  const { api, esc, toast } = ctx;
  if (!el) return;
  const ov = ctx.ov();
  const on = (ov && ov.aids && ov.aids.on) || { recall: true, contrast: true };
  const rows = [['recall', 'Recall from a blank page', 'On a unit\'s page, once you have met most of it: write what you remember, then tick its key points. Self-marked; it never changes what counts as learned.'],
    ['contrast', 'Contrast sets', 'Items that are easy to mix up, practised side by side (a link on the course and on the unit\'s page). Practice only: nothing is rescheduled.']];
  el.innerHTML = rows.map(([k, t, d]) => `<div class="setting"><div class="grow"><label for="set-aid-${k}"><b>${esc(t)}</b></label><span id="set-aid-${k}-d">${esc(d)}</span></div>
    <input type="checkbox" id="set-aid-${k}" data-aid="${k}" aria-describedby="set-aid-${k}-d" ${on[k] !== false ? 'checked' : ''}></div>`).join('');
  el.querySelectorAll('[data-aid]').forEach((b) => { b.onchange = async () => {
    const r = await api('/api/recall/switches', { [b.dataset.aid]: b.checked }, 'PUT');
    if (!r || r.ok === false) { toast((r && r.error) || 'Not saved.'); return; }
    await ctx.refresh(); toast('Saved.');
  }; });
}
