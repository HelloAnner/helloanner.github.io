/* ==========================================================================
   SITE INTERACTIONS
   1. Theme toggle (default Warm-Stone Light, manual Dark persisted)
   2. Editorial grid & writing list filter tabs
   3. Sticky Top Chapter Bar dropdown + Reading Progress + Scroll-Spy
   4. Code block copy button
   5. Lightbox zoom for Warm-Stone SVGs, figures & WeChat QR
   ========================================================================== */

(() => {
  /* 1. Theme Toggle */
  const themeBtn = document.getElementById("theme-toggle");
  if (themeBtn) {
    themeBtn.addEventListener("click", () => {
      const root = document.documentElement;
      const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      if (next === "dark") {
        root.setAttribute("data-theme", "dark");
      } else {
        root.removeAttribute("data-theme");
      }
      try {
        localStorage.setItem("anner-theme", next);
      } catch (_) {}
    });
  }

  /* 2. Filter Tabs (Collections & Writing Stream) */
  document.querySelectorAll("[data-filter-group]").forEach((group) => {
    const targetId = group.getAttribute("data-filter-group");
    const target = document.getElementById(targetId);
    if (!target) return;
    const buttons = Array.from(group.querySelectorAll("[data-filter]"));
    const items = Array.from(target.querySelectorAll("[data-tags]"));

    buttons.forEach((btn) => {
      btn.addEventListener("click", () => {
        const val = btn.getAttribute("data-filter");
        buttons.forEach((b) => b.classList.toggle("is-active", b === btn));
        if (target.classList.contains("editorial-grid")) {
          target.classList.toggle("is-filtered", val !== "all");
        }
        items.forEach((item) => {
          const tags = (item.getAttribute("data-tags") || "").split(/\s+/);
          const match = val === "all" || tags.includes(val);
          item.classList.toggle("is-hidden", !match);
        });
      });
    });
  });

  /* 2b. Selected Projects Batched Carousel */
  const projCarousel = document.getElementById("projects-carousel");
  if (projCarousel) {
    const total = parseInt(projCarousel.getAttribute("data-pages") || "1", 10);
    if (total > 1) {
      const viewport = document.getElementById("projects-viewport");
      const track = document.getElementById("projects-track");
      const slides = Array.from(projCarousel.querySelectorAll(".projects-slide"));
      const prevBtn = projCarousel.querySelector(".carousel-prev");
      const nextBtn = projCarousel.querySelector(".carousel-next");
      const dots = Array.from(projCarousel.querySelectorAll(".carousel-dot"));
      const counter = document.getElementById("projects-counter");
      let page = 0;

      const syncHeight = () => {
        if (viewport && slides[page]) {
          viewport.style.height = slides[page].offsetHeight + "px";
        }
      };

      const goTo = (nextIdx) => {
        page = ((nextIdx % total) + total) % total;
        if (track) {
          track.style.transform = `translate3d(-${page * 100}%, 0, 0)`;
        }
        dots.forEach((d, idx) => {
          const active = idx === page;
          d.classList.toggle("is-active", active);
          d.setAttribute("aria-selected", active ? "true" : "false");
        });
        if (counter) {
          const cur = String(page + 1).padStart(2, "0");
          const tot = String(total).padStart(2, "0");
          counter.textContent = `${cur} / ${tot}`;
        }
        syncHeight();
      };

      if (prevBtn) prevBtn.addEventListener("click", () => goTo(page - 1));
      if (nextBtn) nextBtn.addEventListener("click", () => goTo(page + 1));
      dots.forEach((d) => {
        d.addEventListener("click", () => {
          const idx = parseInt(d.getAttribute("data-page") || "0", 10);
          goTo(idx);
        });
      });

      const section = projCarousel.closest(".projects-section");
      if (section) {
        section.addEventListener("keydown", (e) => {
          if (e.key === "ArrowLeft") goTo(page - 1);
          if (e.key === "ArrowRight") goTo(page + 1);
        });
      }

      window.addEventListener("resize", syncHeight);
      window.addEventListener("load", syncHeight);
      requestAnimationFrame(syncHeight);
    }
  }

  /* 3. Sticky Top Chapter Bar Dropdown + Scroll-Spy + Reading Progress */
  const chapterNav = document.getElementById("chapter-nav");
  const chapterToggle = document.getElementById("chapter-bar-toggle");
  const curNumEl = document.getElementById("chapter-current-num");
  const curTitleEl = document.getElementById("chapter-current-title");
  const dropdownLinks = chapterNav
    ? Array.from(chapterNav.querySelectorAll(".chapter-dropdown-list a"))
    : [];

  if (chapterNav && chapterToggle) {
    const setOpen = (open) => {
      chapterNav.classList.toggle("is-open", open);
      chapterToggle.setAttribute("aria-expanded", open ? "true" : "false");
    };

    chapterToggle.addEventListener("click", (e) => {
      e.stopPropagation();
      setOpen(!chapterNav.classList.contains("is-open"));
    });

    dropdownLinks.forEach((link) => {
      link.addEventListener("click", () => setOpen(false));
    });

    document.addEventListener("click", (e) => {
      if (chapterNav.classList.contains("is-open") && !chapterNav.contains(e.target)) {
        setOpen(false);
      }
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && chapterNav.classList.contains("is-open")) {
        setOpen(false);
      }
    });
  }

  const progressBar = document.querySelector(".read-progress");
  const heroStage = document.getElementById("mono-hero-stage");
  const sectionNodes = dropdownLinks
    .map((a) => {
      const id = (a.getAttribute("href") || "").replace(/^#/, "");
      const el = id ? document.getElementById(id) : null;
      return el
        ? {
            id,
            el,
            link: a,
            num: a.getAttribute("data-num") || "",
            title: a.getAttribute("data-title") || "",
          }
        : null;
    })
    .filter(Boolean);

  if (progressBar || sectionNodes.length || chapterNav) {
    let ticking = false;
    const updateScroll = () => {
      ticking = false;
      if (progressBar) {
        const doc = document.documentElement;
        const max = doc.scrollHeight - window.innerHeight;
        const pct = max > 0 ? Math.min(100, Math.max(0, (window.scrollY / max) * 100)) : 0;
        progressBar.style.width = pct.toFixed(2) + "%";
      }
      if (chapterNav && heroStage) {
        const passedHero = heroStage.getBoundingClientRect().bottom <= 110;
        chapterNav.classList.toggle("is-visible", passedHero);
        if (!passedHero && chapterNav.classList.contains("is-open")) {
          chapterNav.classList.remove("is-open");
          if (chapterToggle) chapterToggle.setAttribute("aria-expanded", "false");
        }
      }
      if (sectionNodes.length) {
        const offset = 140;
        let active = sectionNodes[0];
        for (const s of sectionNodes) {
          if (s.el.getBoundingClientRect().top <= offset) {
            active = s;
          } else {
            break;
          }
        }
        if (curNumEl && active.num) curNumEl.textContent = active.num;
        if (curTitleEl && active.title) curTitleEl.textContent = active.title;
        sectionNodes.forEach((s) => {
          s.link.classList.toggle("is-active", s === active);
        });
      }
    };
    window.addEventListener(
      "scroll",
      () => {
        if (!ticking) {
          ticking = true;
          requestAnimationFrame(updateScroll);
        }
      },
      { passive: true }
    );
    updateScroll();
  }

  /* 4. Code Copy Button */
  document.querySelectorAll(".code-copy-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const figure = btn.closest(".code-figure");
      const code = figure ? figure.querySelector("pre") : null;
      if (!code) return;
      try {
        await navigator.clipboard.writeText(code.innerText);
        const orig = btn.textContent;
        btn.textContent = "已复制";
        setTimeout(() => (btn.textContent = orig), 1600);
      } catch (_) {}
    });
  });

  /* 4b. Article Bottom Continuous Auto-Scrolling Projects Marquee */
  document.querySelectorAll("[data-marquee]").forEach((viewport) => {
    const firstGroup = viewport.querySelector(".marquee-group");
    if (!firstGroup) return;

    const section = viewport.closest(".mono-more-projects");
    const stepBtns = section ? Array.from(section.querySelectorAll(".marquee-step")) : [];
    const reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    let paused = false;
    let resumeTimer = null;
    let exactScroll = 0;
    const speedPxPerSec = 32; // calm, refined gallery drift
    let lastTs = 0;

    const getLoopWidth = () => firstGroup.scrollWidth || 0;

    const pauseTemporarily = (ms = 2400) => {
      paused = true;
      if (resumeTimer) clearTimeout(resumeTimer);
      resumeTimer = setTimeout(() => {
        exactScroll = viewport.scrollLeft;
        paused = false;
      }, ms);
    };

    viewport.addEventListener("mouseenter", () => {
      paused = true;
    });
    viewport.addEventListener("mouseleave", () => {
      exactScroll = viewport.scrollLeft;
      paused = false;
    });
    viewport.addEventListener("focusin", () => {
      paused = true;
    });
    viewport.addEventListener("focusout", () => {
      exactScroll = viewport.scrollLeft;
      paused = false;
    });
    viewport.addEventListener("touchstart", () => pauseTemporarily(3500), { passive: true });
    viewport.addEventListener("wheel", () => pauseTemporarily(2000), { passive: true });

    stepBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        const dir = parseInt(btn.getAttribute("data-dir") || "1", 10);
        const loopW = getLoopWidth();
        if (dir < 0 && viewport.scrollLeft < 280 && loopW > 0) {
          viewport.scrollLeft += loopW;
        }
        pauseTemporarily(2600);
        viewport.scrollBy({ left: dir * 264, behavior: "smooth" });
      });
    });

    if (!reduced) {
      const tick = (ts) => {
        if (!lastTs) lastTs = ts;
        const dt = Math.min(50, ts - lastTs);
        lastTs = ts;
        const loopW = getLoopWidth();
        if (!paused && loopW > 0) {
          exactScroll += (speedPxPerSec * dt) / 1000;
          if (exactScroll >= loopW) {
            exactScroll -= loopW;
          }
          viewport.scrollLeft = exactScroll;
        } else if (loopW > 0) {
          if (viewport.scrollLeft >= loopW) {
            viewport.scrollLeft -= loopW;
          }
          exactScroll = viewport.scrollLeft;
        }
        requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    }
  });

  /* 5. Lightbox Zoom (SVGs, Figures, WeChat QR) */
  const zoomables = document.querySelectorAll("[data-zoom-src]");
  if (zoomables.length) {
    const backdrop = document.createElement("div");
    backdrop.className = "lightbox-backdrop";
    backdrop.setAttribute("role", "dialog");
    backdrop.setAttribute("aria-modal", "true");
    backdrop.innerHTML = `
      <button type="button" class="lightbox-close" aria-label="关闭预览">&times;</button>
      <div class="lightbox-inner">
        <img src="" alt="">
        <div class="lightbox-caption"></div>
      </div>`;
    document.body.appendChild(backdrop);

    const lbImg = backdrop.querySelector("img");
    const lbCap = backdrop.querySelector(".lightbox-caption");
    const lbClose = backdrop.querySelector(".lightbox-close");

    const close = () => {
      backdrop.classList.remove("is-open");
      document.body.style.overflow = "";
    };

    zoomables.forEach((el) => {
      el.addEventListener("click", () => {
        lbImg.src = el.getAttribute("data-zoom-src") || "";
        lbImg.alt = el.getAttribute("data-zoom-caption") || "";
        lbCap.textContent = el.getAttribute("data-zoom-caption") || "";
        backdrop.classList.add("is-open");
        document.body.style.overflow = "hidden";
      });
    });

    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop || e.target === lbClose) close();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && backdrop.classList.contains("is-open")) close();
    });
  }
})();
