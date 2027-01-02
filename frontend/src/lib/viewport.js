/* How much of the page the on-screen keyboard covers, as `--kb` on <html>,
   and the class `kb-open` while it is up. The layout does not shrink for the
   keyboard (iOS, and Chrome since 108), so whatever is fixed to the bottom
   lies behind it unless it looks here. */
const vv = typeof window !== 'undefined' ? window.visualViewport : null;
if (vv) {
  const root = document.documentElement;
  const set = () => {
    // Zoomed in by two fingers, the visible part is smaller without a keyboard.
    const kb = vv.scale > 1.05 ? 0 : Math.max(0, Math.round(window.innerHeight - vv.height - vv.offsetTop));
    const open = kb > 120;
    root.style.setProperty('--kb', open ? `${kb}px` : '0px');
    root.classList.toggle('kb-open', open);
  };
  vv.addEventListener('resize', set);
  vv.addEventListener('scroll', set);
}
