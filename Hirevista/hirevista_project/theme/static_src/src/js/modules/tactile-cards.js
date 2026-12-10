/**
 * Tactile interactive cards, pointer-tracking spotlight coordinates,
 * expandable inline card drawers, tactile button springs, and filter choreography.
 */
export function initTactileCards(gsap, ScrollTrigger) {
  const canHover =
    window.matchMedia && window.matchMedia("(hover: hover) and (pointer: fine)").matches;

  // 1. Tactile Interactive Cards ([data-gsap-card="interactive"])
  document.querySelectorAll("[data-gsap-card='interactive']").forEach((card) => {
    const arrow = card.querySelector("[data-card-arrow]");
    const media = card.querySelector("[data-card-media]");

    if (canHover) {
      card.addEventListener("pointerenter", () => {
        gsap.to(card, { y: -6, duration: 0.28, ease: "power2.out", overwrite: "auto" });
        if (arrow) {
          gsap.to(arrow, { x: 4, duration: 0.24, ease: "power2.out", overwrite: "auto" });
        }
        if (media) {
          gsap.to(media, { scale: 1.04, duration: 0.36, ease: "power2.out", overwrite: "auto" });
        }
      });

      card.addEventListener("pointermove", (e) => {
        const rect = card.getBoundingClientRect();
        card.style.setProperty("--mx", `${(e.clientX - rect.left).toFixed(1)}px`);
        card.style.setProperty("--my", `${(e.clientY - rect.top).toFixed(1)}px`);
      });

      card.addEventListener("pointerleave", () => {
        gsap.to(card, { y: 0, scale: 1, duration: 0.35, ease: "power3.out", overwrite: "auto" });
        if (arrow) {
          gsap.to(arrow, { x: 0, duration: 0.28, ease: "power3.out", overwrite: "auto" });
        }
        if (media) {
          gsap.to(media, { scale: 1, duration: 0.38, ease: "power3.out", overwrite: "auto" });
        }
      });
    }

    // Subtle physical tactile press feedback (only when clicking card directly or non-input surface)
    card.addEventListener("pointerdown", (e) => {
      if (e.target.closest("a, button, input, select, textarea")) return;
      gsap.to(card, { scale: 0.985, duration: 0.14, ease: "power2.out", overwrite: "auto" });
    });
    const resetScale = () => {
      gsap.to(card, { scale: 1, duration: 0.18, ease: "power2.out", overwrite: "auto" });
    };
    card.addEventListener("pointerup", resetScale);
    card.addEventListener("pointercancel", resetScale);
  });

  // 2. Legacy subtle pointer hover lift ([data-gsap-hover="lift"])
  if (canHover) {
    document.querySelectorAll("[data-gsap-hover='lift']").forEach((card) => {
      if (card.dataset.gsapCard === "interactive") return;
      card.addEventListener("mouseenter", () => {
        gsap.to(card, { y: -4, duration: 0.24, ease: "power2.out", overwrite: "auto" });
      });
      card.addEventListener("mouseleave", () => {
        gsap.to(card, { y: 0, duration: 0.28, ease: "power2.out", overwrite: "auto" });
      });
    });
  }

  // 3. Tactile Buttons ([data-gsap-btn="tactile"])
  document.querySelectorAll("[data-gsap-btn='tactile']").forEach((btn) => {
    btn.addEventListener("pointerdown", () => {
      if (btn.disabled) return;
      gsap.to(btn, { scale: 0.97, duration: 0.1, ease: "power2.out", overwrite: "auto" });
    });
    const release = () => {
      gsap.to(btn, {
        scale: 1,
        duration: 0.25,
        ease: "back.out(2.2)",
        overwrite: "auto",
        clearProps: "transform",
      });
    };
    btn.addEventListener("pointerup", release);
    btn.addEventListener("pointerleave", release);
    btn.addEventListener("pointercancel", release);
  });

  // 4. Smooth Expandable Card Drawers ([data-card-expand-trigger] / [data-card-expand-body])
  initExpandableCards(gsap, ScrollTrigger, false);
}

/**
 * Initialize expandable card details both under full motion (GSAP height tween)
 * and reduced-motion (instant accessible toggle).
 */
export function initExpandableCards(gsap, ScrollTrigger, reducedMotion = false) {
  document.querySelectorAll("[data-card-expand-trigger]").forEach((trigger) => {
    if (trigger.dataset.hvExpandBound === "true") return;
    trigger.dataset.hvExpandBound = "true";

    const card = trigger.closest("article, .hv-card, .hv-card-dark") || trigger.parentElement;
    const body = card ? card.querySelector("[data-card-expand-body]") : null;
    if (!body) return;

    const labelEl = trigger.querySelector("[data-expand-label]");
    const iconEl = trigger.querySelector("[data-expand-icon]");
    const openLabel = trigger.dataset.labelOpen || "Ringkas";
    const closedLabel = trigger.dataset.labelClosed || "Lihat Detail";

    trigger.addEventListener("click", (e) => {
      e.stopPropagation();
      const isExpanded = trigger.getAttribute("aria-expanded") === "true";
      const nextExpanded = !isExpanded;
      trigger.setAttribute("aria-expanded", String(nextExpanded));
      if (labelEl) labelEl.textContent = nextExpanded ? openLabel : closedLabel;

      if (reducedMotion) {
        body.classList.toggle("hidden", !nextExpanded);
        if (iconEl) iconEl.style.transform = nextExpanded ? "rotate(180deg)" : "";
        window.dispatchEvent(new CustomEvent("hirevista:layout-changed"));
        return;
      }

      if (nextExpanded) {
        body.classList.remove("hidden");
        gsap.killTweensOf(body);
        gsap.fromTo(
          body,
          { height: 0, opacity: 0, overflow: "hidden" },
          {
            height: "auto",
            opacity: 1,
            duration: 0.35,
            ease: "power2.out",
            clearProps: "height,overflow",
            onComplete: () => {
              ScrollTrigger.refresh();
              window.dispatchEvent(new CustomEvent("hirevista:layout-changed"));
            },
          }
        );
        if (iconEl) gsap.to(iconEl, { rotation: 180, duration: 0.25, ease: "power2.out" });
      } else {
        gsap.killTweensOf(body);
        gsap.to(body, {
          height: 0,
          opacity: 0,
          overflow: "hidden",
          duration: 0.26,
          ease: "power2.inOut",
          onComplete: () => {
            body.classList.add("hidden");
            body.style.height = "";
            body.style.opacity = "";
            body.style.overflow = "";
            ScrollTrigger.refresh();
            window.dispatchEvent(new CustomEvent("hirevista:layout-changed"));
          },
        });
        if (iconEl) gsap.to(iconEl, { rotation: 0, duration: 0.24, ease: "power2.out" });
      }
    });
  });
}

/**
 * Animate filtered job cards into view smoothly and refresh ScrollTrigger.
 */
export function animateFilterItems(gsap, ScrollTrigger, elements) {
  const list = Array.from(elements || []);
  if (!list.length) {
    ScrollTrigger.refresh();
    return;
  }

  const prefersReduced =
    window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (prefersReduced) {
    list.forEach((el) => {
      el.style.opacity = "";
      el.style.transform = "";
    });
    return;
  }

  gsap.killTweensOf(list);
  gsap.fromTo(
    list,
    { opacity: 0, y: 14, scale: 0.98 },
    {
      opacity: 1,
      y: 0,
      scale: 1,
      stagger: 0.04,
      duration: 0.32,
      ease: "power2.out",
      clearProps: "transform,opacity",
      onComplete: () => ScrollTrigger.refresh(),
    }
  );
}

/**
 * Finite upload progress bar update (no passive looping).
 */
export function animateUploadProgress(gsap, progressBarEl, percent) {
  if (!progressBarEl) return;
  const clamped = Math.max(0, Math.min(100, Number(percent) || 0));
  const prefersReduced =
    window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (prefersReduced) {
    progressBarEl.style.width = clamped + "%";
    return;
  }
  gsap.to(progressBarEl, {
    width: clamped + "%",
    duration: 0.45,
    ease: "power2.out",
    overwrite: "auto",
  });
}

/**
 * Responsive GSAP dragover scale feedback on CV upload dropzone.
 */
export function animateDropzoneDrag(gsap, dropEl, isActive) {
  if (!dropEl) return;
  const prefersReduced =
    window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (prefersReduced) return;
  gsap.to(dropEl, {
    scale: isActive ? 1.015 : 1,
    duration: 0.22,
    ease: "power2.out",
    overwrite: "auto",
    clearProps: isActive ? "" : "transform",
  });
}

/**
 * Smooth entrance when dynamic UI panels appear (e.g. #file-info, #pdf-preview).
 */
export function animateRevealNode(gsap, el) {
  if (!el) return;
  const prefersReduced =
    window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (prefersReduced) return;
  gsap.fromTo(
    el,
    { y: 10, opacity: 0 },
    { y: 0, opacity: 1, duration: 0.32, ease: "power2.out", clearProps: "transform,opacity" }
  );
}
