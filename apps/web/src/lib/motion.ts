/**
 * Reduced-motion query, in one place.
 *
 * FE-FIX-014: the tutor viewport force-scrolled with `behavior: "smooth"` on
 * every 80 ms stream flush. `lib/confetti.ts` already honoured
 * `prefers-reduced-motion`; the autoscroll, which is far more disruptive for a
 * motion-sensitive reader (the whole transcript slides under them, repeatedly),
 * did not. Guarded for environments without `matchMedia` (jsdom, older
 * WebViews) — the safe default there is "no preference expressed".
 */
export function prefersReducedMotion(): boolean {
  try {
    return (
      window.matchMedia?.("(prefers-reduced-motion: reduce)").matches === true
    );
  } catch {
    return false;
  }
}

/** "smooth" unless the reader asked for reduced motion. */
export function scrollBehavior(): ScrollBehavior {
  return prefersReducedMotion() ? "auto" : "smooth";
}

/**
 * Scroll an element back into view when its top has gone above the viewport.
 *
 * Khata pass (2026-12): on phones the tutor's history sits below the chat
 * card, so a chat opened from it would replace a thread the student had
 * scrolled past, and a load error would appear off-screen. The card's
 * `scroll-margin-top` keeps it clear of the sticky header.
 */
export function revealIfAbove(selector: string): void {
  const el = document.querySelector<HTMLElement>(selector);
  if (!el || el.getBoundingClientRect().top >= 0) return;
  el.scrollIntoView({ block: "start", behavior: scrollBehavior() });
}
