import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import {
  initScrollChoreography,
  applyReducedMotionFallbacks,
} from "./modules/scroll-choreography.js";
import {
  initTactileCards,
  initExpandableCards,
  animateFilterItems,
  animateUploadProgress,
  animateDropzoneDrag,
  animateRevealNode,
} from "./modules/tactile-cards.js";
import { initAlpineBridge } from "./modules/alpine-bridge.js";

gsap.registerPlugin(ScrollTrigger);

/**
 * Initialize all HireVista GSAP 3.15.1 motion primitives (ENERGY 3 / RHYTHM 3 / MOTION 3)
 * inside gsap.matchMedia() so prefers-reduced-motion disables motion cleanly while
 * keeping interactive controls and final states 100% accessible.
 */
function initHireVistaAnimations() {
  const mm = gsap.matchMedia();

  // Reduced-motion path: immediate final states + non-animated expandable cards
  mm.add("(prefers-reduced-motion: reduce)", () => {
    applyReducedMotionFallbacks();
    initExpandableCards(gsap, ScrollTrigger, true);
  });

  // Full living motion path
  mm.add("(prefers-reduced-motion: no-preference)", () => {
    const ctx = gsap.context(() => {
      initScrollChoreography(gsap, ScrollTrigger);
      initTactileCards(gsap, ScrollTrigger);
    });

    initAlpineBridge(ScrollTrigger);

    return () => ctx.revert();
  });

  return mm;
}

// Expose public API for page-level enhancements
window.gsap = gsap;
window.ScrollTrigger = ScrollTrigger;
window.HireVistaGSAP = {
  init: initHireVistaAnimations,
  refresh: () => ScrollTrigger.refresh(),
  animateFilter: (elements) => animateFilterItems(gsap, ScrollTrigger, elements),
  setUploadProgress: (el, percent) => animateUploadProgress(gsap, el, percent),
  animateDropzoneDrag: (el, active) => animateDropzoneDrag(gsap, el, active),
  animateRevealNode: (el) => animateRevealNode(gsap, el),
};

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", initHireVistaAnimations);
} else {
  initHireVistaAnimations();
}
