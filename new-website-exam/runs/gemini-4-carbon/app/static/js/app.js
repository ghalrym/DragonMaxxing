/* ==========================================================================
   THE CEDARBROOK LANTERN — Interactive Town Wire, Valley Map & MCP Console
   ========================================================================== */

(function () {
  "use strict";

  function showToast(message) {
    let toast = document.getElementById("cbl-toast");
    if (!toast) {
      toast = document.createElement("div");
      toast.id = "cbl-toast";
      toast.className = "toast-banner";
      document.body.appendChild(toast);
    }
    toast.textContent = message;
    toast.classList.add("visible");
    clearTimeout(window.__cblToastTimer);
    window.__cblToastTimer = setTimeout(() => {
      toast.classList.remove("visible");
    }, 2600);
  }
  window.cblShowToast = showToast;

  // ---- 1. Night-Watch Observatory / Broadsheet Theme Switcher ----
  const themeBtn = document.getElementById("theme-toggle-btn");
  function applyTheme(mode) {
    document.documentElement.setAttribute("data-theme", mode);
    try {
      localStorage.setItem("cbl_theme", mode);
    } catch (_) {}
    if (themeBtn) {
      themeBtn.textContent = mode === "dark" ? "☀ Broadsheet Paper" : "☾ Night-Watch Ink";
    }
  }
  const savedTheme = (() => {
    try {
      return localStorage.getItem("cbl_theme");
    } catch (_) {
      return null;
    }
  })();
  if (savedTheme === "dark" || savedTheme === "light") {
    applyTheme(savedTheme);
  }
  if (themeBtn) {
    themeBtn.addEventListener("click", () => {
      const curr = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
      applyTheme(curr === "dark" ? "light" : "dark");
    });
  }

  // ---- 2. Live M/V Cedar Belle Ferry Ticker & Modal ----
  const ferryDepartures = [
    { mins: 6 * 60, label: "6:00 AM", vessel: "M/V Cedar Belle" },
    { mins: 7 * 60 + 15, label: "7:15 AM", vessel: "M/V Cedar Belle" },
    { mins: 9 * 60, label: "9:00 AM", vessel: "M/V Cedar Belle" },
    { mins: 12 * 60 + 30, label: "12:30 PM", vessel: "M/V Cedar Belle" },
    { mins: 15 * 60 + 45, label: "3:45 PM", vessel: "M/V Cedar Belle" },
    { mins: 17 * 60 + 30, label: "5:30 PM", vessel: "M/V Cedar Belle" },
    { mins: 19 * 60 + 45, label: "7:45 PM", vessel: "M/V Osprey (Foot)" },
  ];

  function updateFerryTicker() {
    const el = document.getElementById("ferry-next-label");
    if (!el) return;
    const now = new Date();
    const nowMins = now.getHours() * 60 + now.getMinutes();
    let next = ferryDepartures.find((s) => s.mins > nowMins);
    if (!next) {
      el.textContent = "Next Ferry: 6:00 AM (M/V Cedar Belle)";
    } else {
      const diff = next.mins - nowMins;
      const deltaStr = diff <= 60 ? `in ${diff}m` : `at ${next.label}`;
      el.textContent = `Ferry ${deltaStr} · ${next.vessel}`;
    }
  }
  updateFerryTicker();
  setInterval(updateFerryTicker, 30000);

  const ferryModal = document.getElementById("ferry-modal");
  const ferryOpenBtn = document.getElementById("ferry-modal-open");
  const ferryCloseBtn = document.getElementById("ferry-modal-close");
  if (ferryModal && ferryOpenBtn) {
    ferryOpenBtn.addEventListener("click", () => ferryModal.classList.add("open"));
  }
  if (ferryModal && ferryCloseBtn) {
    ferryCloseBtn.addEventListener("click", () => ferryModal.classList.remove("open"));
  }
  if (ferryModal) {
    ferryModal.addEventListener("click", (e) => {
      if (e.target === ferryModal) ferryModal.classList.remove("open");
    });
  }

  // ---- 3. Reading Progress Bar ----
  const progressBar = document.getElementById("reading-progress");
  const articleBody = document.getElementById("article-content-area");
  if (progressBar && articleBody) {
    window.addEventListener(
      "scroll",
      () => {
        const docHeight = document.documentElement.scrollHeight - window.innerHeight;
        if (docHeight <= 0) return;
        const pct = Math.min(100, Math.max(0, (window.scrollY / docHeight) * 100));
        progressBar.style.width = `${pct}%`;
      },
      { passive: true }
    );
  }

  // ---- 4. Copy-to-Clipboard Buttons ----
  document.querySelectorAll("[data-copy-target]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const targetId = btn.getAttribute("data-copy-target");
      const targetEl = document.getElementById(targetId);
      if (!targetEl) return;
      const text = targetEl.value !== undefined && targetEl.tagName === "INPUT"
        ? targetEl.value
        : targetEl.textContent.trim();
      try {
        await navigator.clipboard.writeText(text);
        showToast("Copied to clipboard!");
      } catch (_) {
        showToast("Select and copy the snippet manually.");
      }
    });
  });

  // ---- 5. Interactive Cedarbrook Valley SVG Dispatch Map ----
  const mapStage = document.getElementById("valley-map-stage");
  if (mapStage && window.__VALLEY_PINS && window.__VALLEY_PINS.length > 0) {
    const pins = window.__VALLEY_PINS;
    const cardTitle = document.getElementById("map-card-title");
    const cardLoc = document.getElementById("map-card-location");
    const cardCat = document.getElementById("map-card-category");
    const cardBadge = document.getElementById("map-card-premium");
    const cardSummary = document.getElementById("map-card-summary");
    const cardAuthor = document.getElementById("map-card-author");
    const cardLink = document.getElementById("map-card-link");
    const cardImg = document.getElementById("map-card-img");

    function selectPin(pinId) {
      const pin = pins.find((p) => p.id === pinId) || pins[0];
      document.querySelectorAll(".map-pin-btn").forEach((b) => {
        b.classList.toggle("active", Number(b.dataset.pinId) === pin.id);
      });
      if (cardTitle) {
        cardTitle.textContent = pin.title;
        cardTitle.href = `/article/${pin.slug}`;
      }
      if (cardLoc) cardLoc.textContent = `📍 ${pin.location_tag}`;
      if (cardCat) {
        cardCat.textContent = pin.category_name;
        cardCat.href = `/category/${pin.category_slug}`;
      }
      if (cardBadge) {
        cardBadge.style.display = pin.is_premium ? "inline-flex" : "none";
      }
      if (cardSummary) cardSummary.textContent = pin.summary;
      if (cardAuthor) cardAuthor.textContent = `By ${pin.author} · ${pin.reading_time} min read`;
      if (cardLink) cardLink.href = `/article/${pin.slug}`;
      if (cardImg && pin.image_url) {
        cardImg.src = pin.image_url;
        cardImg.alt = pin.title;
      }
    }

    document.querySelectorAll(".map-pin-btn").forEach((btn) => {
      btn.addEventListener("click", () => selectPin(Number(btn.dataset.pinId)));
      btn.addEventListener("mouseenter", () => selectPin(Number(btn.dataset.pinId)));
    });
  }

  // ---- 6. "Shine a Lantern" Reader Spark Reaction ----
  const sparkBtn = document.getElementById("spark-reaction-btn");
  if (sparkBtn) {
    sparkBtn.addEventListener("click", async () => {
      const slug = sparkBtn.getAttribute("data-article-slug");
      if (!slug) return;
      sparkBtn.disabled = true;
      try {
        const res = await fetch(`/api/articles/${encodeURIComponent(slug)}/react`, {
          method: "POST",
          headers: { Accept: "application/json" },
        });
        if (res.ok) {
          const data = await res.json();
          const countEl = document.getElementById("spark-count-val");
          if (countEl) countEl.textContent = data.sparks_count;
          showToast("Lantern spark lit for this dispatch!");
        }
      } catch (_) {}
      setTimeout(() => {
        sparkBtn.disabled = false;
      }, 600);
    });
  }

  // ---- 7. 91.3 FM Web Speech Audio Dispatch Reader ----
  const listenToggleBtn = document.getElementById("listen-dispatch-btn");
  const audioBar = document.getElementById("audio-reader-bar");
  const speechSource = document.getElementById("article-speech-text");
  if (listenToggleBtn && audioBar && speechSource && "speechSynthesis" in window) {
    let currentRate = 1.0;
    let isPaused = false;
    const statusLabel = document.getElementById("audio-status-label");
    const pauseBtn = document.getElementById("audio-pause-btn");
    const stopBtn = document.getElementById("audio-stop-btn");
    const rateBtn = document.getElementById("audio-rate-btn");

    function startSpeaking() {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(speechSource.textContent.trim());
      utter.rate = currentRate;
      utter.onend = () => {
        if (statusLabel) statusLabel.textContent = "Broadcast complete · 91.3 FM Wire";
      };
      isPaused = false;
      if (pauseBtn) pauseBtn.textContent = "Pause";
      if (statusLabel) statusLabel.textContent = `Broadcasting aloud (${currentRate}x) · 91.3 FM Wire`;
      window.speechSynthesis.speak(utter);
    }

    listenToggleBtn.addEventListener("click", () => {
      audioBar.classList.add("active");
      startSpeaking();
    });

    if (pauseBtn) {
      pauseBtn.addEventListener("click", () => {
        if (!window.speechSynthesis.speaking) {
          startSpeaking();
          return;
        }
        if (isPaused) {
          window.speechSynthesis.resume();
          isPaused = false;
          pauseBtn.textContent = "Pause";
          if (statusLabel) statusLabel.textContent = `Broadcasting aloud (${currentRate}x) · 91.3 FM Wire`;
        } else {
          window.speechSynthesis.pause();
          isPaused = true;
          pauseBtn.textContent = "Resume";
          if (statusLabel) statusLabel.textContent = "Broadcast paused";
        }
      });
    }

    if (stopBtn) {
      stopBtn.addEventListener("click", () => {
        window.speechSynthesis.cancel();
        audioBar.classList.remove("active");
      });
    }

    if (rateBtn) {
      rateBtn.addEventListener("click", () => {
        currentRate = currentRate === 1.0 ? 1.25 : currentRate === 1.25 ? 1.5 : 1.0;
        rateBtn.textContent = `${currentRate}x`;
        if (window.speechSynthesis.speaking) startSpeaking();
      });
    }

    window.addEventListener("beforeunload", () => window.speechSynthesis.cancel());
  }

  // ---- 8. Live Interactive MCP over HTTP JSON-RPC Console ----
  document.querySelectorAll("[data-mcp-action]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const action = btn.getAttribute("data-mcp-action");
      const endpoint = btn.getAttribute("data-mcp-endpoint") || "/mcp";
      const tokenInput = document.getElementById("mcp-console-token");
      const reqOut = document.getElementById("mcp-console-req");
      const resOut = document.getElementById("mcp-console-res");

      let rpcPayload = { jsonrpc: "2.0", id: Date.now() % 10000, method: "tools/list", params: {} };
      if (action === "initialize") {
        rpcPayload = {
          jsonrpc: "2.0",
          id: 1,
          method: "initialize",
          params: {
            protocolVersion: "2025-03-26",
            capabilities: {},
            clientInfo: { name: "cedarbrook-browser-inspector", version: "1.0.0" },
          },
        };
      } else if (action === "tools/list") {
        rpcPayload = { jsonrpc: "2.0", id: 2, method: "tools/list", params: {} };
      } else if (action === "daily_briefing") {
        rpcPayload = {
          jsonrpc: "2.0",
          id: 3,
          method: "tools/call",
          params: { name: "get_daily_briefing", arguments: { max_stories: 3 } },
        };
      } else if (action === "search_chromium") {
        rpcPayload = {
          jsonrpc: "2.0",
          id: 4,
          method: "tools/call",
          params: { name: "search_news", arguments: { query: "chromium", limit: 3 } },
        };
      } else if (action === "latest_news") {
        rpcPayload = {
          jsonrpc: "2.0",
          id: 5,
          method: "tools/call",
          params: { name: "get_latest_news", arguments: { limit: 4, include_full_content: false } },
        };
      }

      if (reqOut) reqOut.textContent = JSON.stringify(rpcPayload, null, 2);
      if (resOut) resOut.textContent = "Dispatching JSON-RPC 2.0 over HTTP POST " + endpoint + " ...";

      const headers = { "Content-Type": "application/json", Accept: "application/json" };
      if (tokenInput && tokenInput.value.trim()) {
        headers["Authorization"] = "Bearer " + tokenInput.value.trim();
      }

      try {
        const resp = await fetch(endpoint, {
          method: "POST",
          headers,
          body: JSON.stringify(rpcPayload),
        });
        const data = await resp.json();
        if (resOut) resOut.textContent = JSON.stringify(data, null, 2);
        showToast(`MCP HTTP ${resp.status} response received`);
      } catch (err) {
        if (resOut) resOut.textContent = "Error: " + String(err);
      }
    });
  });
})();
