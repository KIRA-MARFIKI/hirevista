/**
 * Resolve the active scroll container for an element.
 * Supports both normal document scrolling and inner overflow-y-auto panels
 * marked with [data-gsap-scroller] (e.g., #admin-main).
 */
export function getScrollerFor(el) {
  const customScroller = el.closest("[data-gsap-scroller]");
  if (!customScroller) return window;
  const style = window.getComputedStyle(customScroller);
  const isScrollable =
    (style.overflowY === "auto" || style.overflowY === "scroll") &&
    customScroller.scrollHeight > customScroller.clientHeight;
  return isScrollable ? customScroller : window;
}

/**
 * Scroll-driven choreography & editorial reveals (MOTION 3).
 * Strictly zero infinite loops. All animations are guarded by
 * gsap.matchMedia("(prefers-reduced-motion: no-preference)") in main.js.
 */
export function initScrollChoreography(gsap, ScrollTrigger) {
  // 1. Scroll reading progress bar (top 2px Indigo indicator)
  document.querySelectorAll("[data-gsap='scroll-progress']").forEach((bar) => {
    gsap.to(bar, {
      scaleX: 1,
      ease: "none",
      scrollTrigger: {
        trigger: document.body,
        start: "top top",
        end: "bottom bottom",
        scrub: 0.2,
      },
    });
  });

  // 2. Masked editorial text reveal (yPercent: 105 -> 0, power4.out)
  document.querySelectorAll("[data-gsap='reveal-mask']").forEach((block) => {
    const lines = block.querySelectorAll("[data-gsap-mask-line]");
    const targets = lines.length > 0 ? lines : block;
    const isImmediate = block.dataset.gsapImmediate === "true";

    const config = {
      yPercent: 105,
      opacity: 0,
      duration: 0.75,
      stagger: lines.length > 0 ? 0.08 : 0,
      ease: "power4.out",
      clearProps: "transform,opacity",
    };

    if (!isImmediate) {
      config.scrollTrigger = {
        trigger: block,
        scroller: getScrollerFor(block),
        start: "top 90%",
        once: true,
      };
    }

    gsap.from(targets, config);
  });

  // 3. Scroll-driven image/stage expansion (clip-path inset + scale scrub)
  document.querySelectorAll("[data-gsap='scroll-expand']").forEach((frame) => {
    const innerMedia = frame.querySelectorAll("[data-gsap-expand-media]");
    const scroller = getScrollerFor(frame);

    const tl = gsap.timeline({
      scrollTrigger: {
        trigger: frame,
        scroller,
        start: "top 88%",
        end: "top 22%",
        scrub: 0.75,
      },
    });

    tl.fromTo(
      frame,
      {
        clipPath: "inset(8% 7% 8% 7% round 28px)",
        scale: 0.94,
      },
      {
        clipPath: "inset(0% 0% 0% 0% round 16px)",
        scale: 1,
        ease: "none",
      },
      0
    );

    if (innerMedia.length > 0) {
      tl.fromTo(
        innerMedia,
        { scale: 1.08 },
        { scale: 1, ease: "none" },
        0
      );
    }
  });

  // 4. Gentle scrubbed parallax depth on editorial columns
  document.querySelectorAll("[data-gsap='parallax']").forEach((el) => {
    const yDelta = parseFloat(el.dataset.parallaxY || "-5");
    gsap.fromTo(
      el,
      { yPercent: -yDelta },
      {
        yPercent: yDelta,
        ease: "none",
        scrollTrigger: {
          trigger: el,
          scroller: getScrollerFor(el),
          start: "top bottom",
          end: "bottom top",
          scrub: true,
        },
      }
    );
  });

  // 5. Auth split showcase hero image load settle (scale 1.05 -> 1.0)
  document.querySelectorAll("[data-gsap='hero-media']").forEach((img) => {
    gsap.fromTo(
      img,
      { scale: 1.05 },
      {
        scale: 1,
        duration: 1.0,
        ease: "power3.out",
        clearProps: "transform",
      }
    );
  });

  // 6. Hero / above-the-fold staggered entrance (backward compatible)
  document.querySelectorAll("[data-gsap='hero']").forEach((hero) => {
    const items = hero.querySelectorAll("[data-gsap-item]");
    if (items.length > 0) {
      gsap.from(items, {
        y: 18,
        opacity: 0,
        duration: 0.58,
        stagger: 0.065,
        ease: "power3.out",
        clearProps: "transform,opacity",
      });
    } else {
      gsap.from(hero, {
        y: 16,
        opacity: 0,
        duration: 0.55,
        ease: "power3.out",
        clearProps: "transform,opacity",
      });
    }
  });

  // 7. Editorial crisp reveal
  document.querySelectorAll("[data-gsap='editorial']").forEach((block) => {
    const items = block.querySelectorAll("[data-gsap-item]");
    const targets = items.length > 0 ? items : block;
    const isImmediate = block.dataset.gsapImmediate === "true";

    const config = {
      y: 18,
      opacity: 0,
      duration: 0.58,
      stagger: items.length > 0 ? 0.065 : 0,
      ease: "power3.out",
      clearProps: "transform,opacity",
    };

    if (!isImmediate) {
      config.scrollTrigger = {
        trigger: block,
        scroller: getScrollerFor(block),
        start: "top 90%",
        once: true,
      };
    }

    gsap.from(targets, config);
  });

  // 8. Fast staggered reveal for dense form/card groups
  document.querySelectorAll("[data-gsap='stagger-fast']").forEach((group) => {
    const items = group.querySelectorAll("[data-gsap-item]");
    const targets = items.length > 0 ? items : group;
    const isImmediate = group.dataset.gsapImmediate === "true";

    const config = {
      y: 14,
      opacity: 0,
      duration: 0.36,
      stagger: items.length > 0 ? 0.045 : 0,
      ease: "power2.out",
      clearProps: "transform,opacity",
    };

    if (!isImmediate) {
      config.scrollTrigger = {
        trigger: group,
        scroller: getScrollerFor(group),
        start: "top 92%",
        once: true,
      };
    }

    gsap.from(targets, config);
  });

  // 9. Backward-compatible Admin primitives (fade-up, stagger, counter, progress, shake-error)
  document.querySelectorAll("[data-gsap='fade-up']").forEach((el) => {
    const delay = parseFloat(el.dataset.gsapDelay || "0");
    gsap.from(el, {
      y: 18,
      opacity: 0,
      duration: 0.52,
      delay,
      ease: "power2.out",
      clearProps: "transform,opacity",
      scrollTrigger: {
        trigger: el,
        scroller: getScrollerFor(el),
        start: "top 90%",
        once: true,
      },
    });
  });

  document.querySelectorAll("[data-gsap='stagger']").forEach((group) => {
    const items = group.querySelectorAll("[data-gsap-item]");
    if (!items.length) return;
    const stagger = parseFloat(group.dataset.gsapStagger || "0.06");
    gsap.from(items, {
      y: 16,
      opacity: 0,
      duration: 0.48,
      stagger,
      ease: "power2.out",
      clearProps: "transform,opacity",
      scrollTrigger: {
        trigger: group,
        scroller: getScrollerFor(group),
        start: "top 90%",
        once: true,
      },
    });
  });

  document.querySelectorAll("[data-gsap='counter']").forEach((el) => {
    const raw = (el.dataset.countTo || el.textContent || "0").trim();
    const suffix = el.dataset.countSuffix || "";
    const target = parseFloat(raw.replace(/[^0-9.-]/g, ""));
    if (Number.isNaN(target)) return;

    const isInt = Number.isInteger(target) && !raw.includes(".");
    const state = { val: 0 };
    gsap.to(state, {
      val: target,
      duration: 0.85,
      ease: "power2.out",
      scrollTrigger: {
        trigger: el,
        scroller: getScrollerFor(el),
        start: "top 92%",
        once: true,
      },
      onUpdate: () => {
        el.textContent = (isInt ? Math.round(state.val) : state.val.toFixed(1)) + suffix;
      },
      onComplete: () => {
        el.textContent = raw + suffix;
      },
    });
  });

  document.querySelectorAll("[data-gsap='progress']").forEach((bar) => {
    const target = bar.dataset.progressWidth || "0%";
    gsap.fromTo(
      bar,
      { width: "0%" },
      {
        width: target,
        duration: 0.8,
        ease: "power3.out",
        scrollTrigger: {
          trigger: bar,
          scroller: getScrollerFor(bar),
          start: "top 95%",
          once: true,
        },
      }
    );
  });

  document.querySelectorAll("[data-gsap='shake-error']").forEach((el) => {
    gsap.fromTo(
      el,
      { x: 0 },
      {
        keyframes: [
          { x: -6, duration: 0.07 },
          { x: 6, duration: 0.07 },
          { x: -4, duration: 0.07 },
          { x: 4, duration: 0.07 },
          { x: 0, duration: 0.07 },
        ],
        ease: "power1.inOut",
        clearProps: "transform",
      }
    );
  });
}

/**
 * Reduced-motion fallback: ensure expanded stages, counters, and progress bars
 * render immediately at their complete final state with zero clipping.
 */
export function applyReducedMotionFallbacks() {
  document.querySelectorAll("[data-gsap='scroll-expand']").forEach((frame) => {
    frame.style.clipPath = "none";
    frame.style.transform = "none";
  });
  document.querySelectorAll("[data-gsap='progress']").forEach((bar) => {
    const target = bar.dataset.progressWidth;
    if (target) bar.style.width = target;
  });
  document.querySelectorAll("[data-gsap='counter']").forEach((el) => {
    const target = el.dataset.countTo;
    const suffix = el.dataset.countSuffix || "";
    if (target !== undefined) el.textContent = target + suffix;
  });
}
