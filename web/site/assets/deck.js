// The "try it" card stack for employers: drag, or use the two buttons.
(() => {
  const deck = document.querySelector('.deck');
  const tally = document.querySelector('.tally');
  let cards = [...deck.querySelectorAll('.person')];
  let liked = 0, busy = false, start = null;
  const place = () => cards.forEach((c, i) => {
    c.dataset.pos = i;
    c.setAttribute('aria-hidden', i > 0);
  });
  // yes always leaves to the right, as in the app, in both languages
  function decide(yes) {
    if (busy) return;
    busy = true;
    const card = cards[0];
    card.classList.remove('drag');
    card.style.transform = `translateX(${yes ? 130 : -130}%) rotate(${yes ? 14 : -14}deg)`;
    card.style.opacity = 0;
    if (yes) liked += 1;
    tally.textContent = tally.dataset.text.replace('{n}', liked.toLocaleString(document.documentElement.lang === 'ar' ? 'ar-EG' : 'en'));
    setTimeout(() => {
      cards = [...cards.slice(1), card];
      card.classList.add('drag');
      card.style.transform = card.style.opacity = '';
      place();
      card.getBoundingClientRect(); // apply the jump to the back before motion is on again
      card.classList.remove('drag');
      busy = false;
    }, 320);
  }
  deck.querySelector('.yes').addEventListener('click', () => decide(true));
  deck.querySelector('.no').addEventListener('click', () => decide(false));
  deck.addEventListener('pointerdown', (e) => {
    if (busy || e.target.closest('button')) return;
    start = e.clientX;
    cards[0].classList.add('drag');
    deck.setPointerCapture(e.pointerId);
  });
  deck.addEventListener('pointermove', (e) => {
    if (start === null) return;
    const x = e.clientX - start;
    cards[0].style.transform = `translateX(${x}px) rotate(${x / 24}deg)`;
  });
  const drop = (e) => {
    if (start === null) return;
    const x = e.clientX - start;
    start = null;
    cards[0].classList.remove('drag');
    if (e.type === 'pointerup' && Math.abs(x) > 80) decide(x > 0);
    else cards[0].style.transform = '';
  };
  deck.addEventListener('pointerup', drop);
  deck.addEventListener('pointercancel', drop);
  place();
})();
