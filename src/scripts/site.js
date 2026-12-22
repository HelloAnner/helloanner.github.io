/* ==========================================================================
   SITE INTERACTIONS
   1. Theme toggle (default Warm-Stone Light, manual Dark persisted)
   2. Editorial grid & writing list filter tabs
   3. Monograph reading progress bar + TOC scroll-spy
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

  /* 3. Reading Progress Bar & TOC Scroll-Spy */
  const progressBar = document.querySelector(".read-progress");
  const tocLinks = Array.from(document.querySelectorAll(".mono-rail .toc-list a"));
  const headings = tocLinks
    .map((a) => {
      const id = (a.getAttribute("href") || "").replace(/^#/, "");
      return id ? document.getElementById(id) : null;
    })
    .filter(Boolean);

  if (progressBar || headings.length) {
    let ticking = false;
    const updateScroll = () => {
      ticking = false;
      if (progressBar) {
        const doc = document.documentElement;
        const max = doc.scrollHeight - window.innerHeight;
        const pct = max > 0 ? Math.min(100, Math.max(0, (window.scrollY / max) * 100)) : 0;
        progressBar.style.width = pct.toFixed(2) + "%";
      }
      if (headings.length) {
        const offset = 110;
        let current = headings[0].id;
        for (const h of headings) {
          if (h.getBoundingClientRect().top <= offset) {
            current = h.id;
          } else {
            break;
          }
        }
        tocLinks.forEach((a) => {
          const isActive = a.getAttribute("href") === "#" + current;
          const wasActive = a.classList.contains("is-active");
          a.classList.toggle("is-active", isActive);
          if (isActive && !wasActive) {
            a.scrollIntoView({ block: "nearest", inline: "nearest" });
          }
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
