/* ==========================================================================
   SUMMAE SUMMORUM: Interactive Reader & Search Script
   ========================================================================== */

(function () {
  const THEME_KEY = "summae_theme";
  const FONT_KEY = "summae_font_size";

  // 1. Theme Persistence
  function applyTheme(theme) {
    if (theme === "dark") {
      document.documentElement.setAttribute("data-theme", "dark");
    } else {
      document.documentElement.removeAttribute("data-theme");
    }
    const btn = document.getElementById("themeToggle");
    if (btn) {
      btn.textContent = theme === "dark" ? "Parchment" : "Nocturne";
    }
  }

  const savedTheme = localStorage.getItem(THEME_KEY) || "light";
  applyTheme(savedTheme);

  // 2. Font Size Persistence
  let fontSize = parseFloat(localStorage.getItem(FONT_KEY) || "1.12");
  function applyFontSize(size) {
    fontSize = Math.min(1.5, Math.max(0.9, size));
    document.documentElement.style.setProperty("--reader-font-size", fontSize.toFixed(2) + "rem");
    localStorage.setItem(FONT_KEY, fontSize.toFixed(2));
  }
  applyFontSize(fontSize);

  document.addEventListener("DOMContentLoaded", function () {
    const themeBtn = document.getElementById("themeToggle");
    if (themeBtn) {
      themeBtn.addEventListener("click", function () {
        const current = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
        const next = current === "dark" ? "light" : "dark";
        localStorage.setItem(THEME_KEY, next);
        applyTheme(next);
      });
    }

    const decBtn = document.getElementById("fontDec");
    const incBtn = document.getElementById("fontInc");
    if (decBtn) {
      decBtn.addEventListener("click", function () {
        applyFontSize(fontSize - 0.06);
      });
    }
    if (incBtn) {
      incBtn.addEventListener("click", function () {
        applyFontSize(fontSize + 0.06);
      });
    }

    // 3. Mobile Sidebar Toggle
    const menuBtn = document.getElementById("mobileMenuBtn");
    const sidebar = document.getElementById("readerSidebar");
    if (menuBtn && sidebar) {
      menuBtn.addEventListener("click", function () {
        sidebar.classList.toggle("open");
      });
      document.addEventListener("click", function (e) {
        if (sidebar.classList.contains("open") && !sidebar.contains(e.target) && e.target !== menuBtn) {
          sidebar.classList.remove("open");
        }
      });
    }

    // 4. Full-Text Search (works offline via window.SUMMAE_SEARCH_INDEX)
    const searchInput = document.getElementById("summaeSearch");
    const searchResults = document.getElementById("searchResults");

    if (searchInput && searchResults && Array.isArray(window.SUMMAE_SEARCH_INDEX)) {
      searchInput.addEventListener("input", function () {
        const query = searchInput.value.trim().toLowerCase();
        if (query.length < 2) {
          searchResults.classList.remove("open");
          searchResults.innerHTML = "";
          return;
        }

        const terms = query.split(/\s+/).filter(Boolean);
        const matches = [];

        for (let i = 0; i < window.SUMMAE_SEARCH_INDEX.length; i++) {
          const doc = window.SUMMAE_SEARCH_INDEX[i];
          const hayTitle = doc.title.toLowerCase();
          const hayBody = doc.text.toLowerCase();
          let score = 0;
          let allFound = true;

          for (let t = 0; t < terms.length; t++) {
            const term = terms[t];
            if (hayTitle.includes(term)) {
              score += 10;
            } else if (hayBody.includes(term)) {
              score += 2;
            } else {
              allFound = false;
              break;
            }
          }

          if (allFound) {
            // Build snippet around first match
            const firstIdx = hayBody.indexOf(terms[0]);
            let snippet = "";
            if (firstIdx !== -1) {
              const start = Math.max(0, firstIdx - 60);
              const end = Math.min(doc.text.length, firstIdx + 140);
              snippet = (start > 0 ? "..." : "") + doc.text.slice(start, end) + (end < doc.text.length ? "..." : "");
            } else {
              snippet = doc.text.slice(0, 180) + "...";
            }
            matches.push({ doc: doc, score: score, snippet: snippet });
          }
        }

        matches.sort(function (a, b) { return b.score - a.score; });
        const top = matches.slice(0, 20);

        if (top.length === 0) {
          searchResults.innerHTML = '<div class="search-result-item"><div class="search-result-snippet">No matching chapters found across the three Summae.</div></div>';
        } else {
          searchResults.innerHTML = top.map(function (m) {
            return (
              '<a class="search-result-item" href="' + m.doc.url + '">' +
              '<div class="search-result-book">' + escapeHtml(m.doc.book) + ' &middot; ' + escapeHtml(m.doc.part) + '</div>' +
              '<div class="search-result-title">' + escapeHtml(m.doc.title) + '</div>' +
              '<div class="search-result-snippet">' + escapeHtml(m.snippet) + '</div>' +
              '</a>'
            );
          }).join("");
        }
        searchResults.classList.add("open");
      });

      document.addEventListener("click", function (e) {
        if (!searchInput.contains(e.target) && !searchResults.contains(e.target)) {
          searchResults.classList.remove("open");
        }
      });
    }
  });

  function escapeHtml(str) {
    return str
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }
})();
