// The menu on a narrow screen: over the page, which waits underneath. For the shelves and Settings, with menu.html.
// Not a <dialog>: the list may go on filling in behind it.

// first: gives what has the focus when it opens.
function menuDrawer(first) {
  const $ = s => document.querySelector(s), shown = () => $('#menu').classList.contains('shown');
  function open() {
    $('#menu').classList.add('shown'); $('#menu-open').setAttribute('aria-expanded', 'true'); $('#main').inert = true;
    $('#menu').setAttribute('role', 'dialog'); $('#menu').setAttribute('aria-modal', 'true');
    first().focus();
  }
  function close(to) {
    if (!shown()) return;
    $('#menu').classList.remove('shown'); $('#menu-open').setAttribute('aria-expanded', 'false'); $('#main').inert = false;
    $('#menu').removeAttribute('role'); $('#menu').removeAttribute('aria-modal');
    if (to) to.focus({ preventScroll: true });
  }
  // true: the key was for the menu, or for nothing.
  function key(e) {
    if (!shown()) return false;
    if (e.key === 'Escape') close($('#menu-open'));
    const stops = [...document.querySelectorAll('#menu :is(a, button)')].filter(b => b.getClientRects().length), last = stops[stops.length - 1];
    if (e.key === 'Tab' && document.activeElement === (e.shiftKey ? stops[0] : last)) { e.preventDefault(); (e.shiftKey ? last : stops[0]).focus(); }
    return true;
  }
  $('#menu-open').addEventListener('click', open);
  for (const id of ['#menu-close', '#scrim']) $(id).addEventListener('click', () => close($('#menu-open')));
  matchMedia('(max-width: 860px)').addEventListener('change', () => close());
  return { close, key };
}
