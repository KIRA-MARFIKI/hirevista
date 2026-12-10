/**
 * Bridge dynamic Alpine.js / DOM layout changes (tab switches, accordion toggles,
 * filtered grids, modal state changes) to GSAP ScrollTrigger via debounced refresh.
 */
export function initAlpineBridge(ScrollTrigger) {
  let refreshTimer = null;

  function scheduleRefresh(delayMs = 120) {
    if (refreshTimer) window.clearTimeout(refreshTimer);
    refreshTimer = window.setTimeout(() => {
      refreshTimer = null;
      ScrollTrigger.refresh();
    }, delayMs);
  }

  window.addEventListener("hirevista:layout-changed", () => scheduleRefresh(120));
  document.addEventListener("alpine:initialized", () => scheduleRefresh(150));

  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(() => scheduleRefresh(80));
  }
  window.addEventListener("load", () => scheduleRefresh(80), { once: true });

  return { scheduleRefresh };
}
