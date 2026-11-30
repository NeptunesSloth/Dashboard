// Undo the answer just given (undo.py puts back, on the server, everything that answer changed).
// After a mis-click or a slip of the hand: on the verdict sheet of a session, a quiet text control, "Undo this
// answer", in the sheet's corner above "Set this card aside" (never a button beside Continue). It is offered only
// when the server says that answer can be undone (``res.undo``): the last answer of the session, once per card a
// day, never in a test, a placement test, a game or a listening conversation. Pressed, the server puts the
// state back and the page shows the same exercise again, unanswered (``again``: main.js restores what the session
// page held when the exercise was shown). Nothing else here: the grade and the schedule are the server's.

// ``box``: the corner the verdict sheet keeps for the card's controls (the one asideHtml() drew in main.js).
export function offerUndo(box, res, { api, toast, session, again }) {
  if (!box || !res || res.undo !== true || !session) return;
  const b = document.createElement('button');
  b.type = 'button'; b.className = 'linkish undo-open'; b.textContent = 'Undo this answer';
  b.title = 'Take this answer back and answer again. Once per card a day.';
  box.prepend(b);
  let busy = false;
  b.onclick = async () => {
    if (busy) return; busy = true; b.disabled = true;
    const r = await api('/api/undo', { session });
    if (r.ok === false) {               // refused: the answer stays as it was graded; Continue goes on as before
      const go = box.parentElement && box.parentElement.querySelector('#s-next');
      b.remove(); toast(r.error); if (go) go.focus(); return;
    }
    again();
  };
}
