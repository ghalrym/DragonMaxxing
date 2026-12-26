(function () {
  // 1. Lantern Mode (Day / Evening Edition) persistence
  const root = document.documentElement;
  const savedTheme = localStorage.getItem("lantern_theme");
  if (savedTheme === "dark") {
    root.setAttribute("data-theme", "dark");
  }

  document.addEventListener("DOMContentLoaded", () => {
    const toggleBtn = document.getElementById("theme-toggle");
    if (toggleBtn) {
      const updateIcon = () => {
        const isDark = root.getAttribute("data-theme") === "dark";
        toggleBtn.textContent = isDark ? "☀" : "☾";
        toggleBtn.title = isDark ? "Switch to Day Edition" : "Switch to Lantern (Night) Mode";
      };
      updateIcon();
      toggleBtn.addEventListener("click", () => {
        const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
        if (next === "dark") {
          root.setAttribute("data-theme", "dark");
        } else {
          root.removeAttribute("data-theme");
        }
        localStorage.setItem("lantern_theme", next);
        updateIcon();
      });
    }

    // 2. Reading progress bar on article pages
    const progressBar = document.getElementById("reading-progress");
    const articleBody = document.getElementById("article-prose");
    if (progressBar && articleBody) {
      const onScroll = () => {
        const rect = articleBody.getBoundingClientRect();
        const total = Math.max(1, articleBody.offsetHeight - window.innerHeight * 0.45);
        const passed = Math.max(0, -rect.top + window.innerHeight * 0.25);
        const pct = Math.min(100, (passed / total) * 100);
        progressBar.style.width = pct.toFixed(1) + "%";
      };
      window.addEventListener("scroll", onScroll, { passive: true });
      onScroll();
    }

    // 3. Copy-to-clipboard buttons
    document.querySelectorAll("[data-copy-target]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const targetId = btn.getAttribute("data-copy-target");
        const el = document.getElementById(targetId);
        if (!el) return;
        const text = (el.innerText || el.textContent || "").trim();
        try {
          await navigator.clipboard.writeText(text);
          const orig = btn.textContent;
          btn.textContent = "Copied!";
          setTimeout(() => { btn.textContent = orig; }, 1600);
        } catch {
          btn.textContent = "Select & Copy";
        }
      });
    });

    // 4. Admin live markdown preview
    const mdInput = document.getElementById("body_markdown");
    const previewBox = document.getElementById("markdown-preview");
    if (mdInput && previewBox) {
      let timer = null;
      const renderPreview = async () => {
        try {
          const resp = await fetch("/admin/preview-markdown", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ markdown: mdInput.value }),
          });
          if (resp.ok) {
            const data = await resp.json();
            previewBox.innerHTML = data.html || '<p class="text-muted">Live preview appears here…</p>';
          }
        } catch {
          // ignore preview errors while typing
        }
      };
      mdInput.addEventListener("input", () => {
        clearTimeout(timer);
        timer = setTimeout(renderPreview, 250);
      });
      if (mdInput.value.trim()) renderPreview();
    }

    // 5. Admin media library picker
    const imgInput = document.getElementById("cover_image_url");
    document.querySelectorAll("[data-pick-image]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const url = btn.getAttribute("data-pick-image");
        if (imgInput) imgInput.value = url;
        document.querySelectorAll("[data-pick-image]").forEach((b) => b.classList.remove("selected"));
        btn.classList.add("selected");
      });
    });

    // 6. Interactive MCP Wire Tester on /account
    const testBtn = document.getElementById("mcp-test-btn");
    const testOut = document.getElementById("mcp-test-output");
    const testToken = document.getElementById("mcp-test-token");
    const testTool = document.getElementById("mcp-test-tool");
    if (testBtn && testOut && testToken && testTool) {
      testBtn.addEventListener("click", async () => {
        const token = testToken.value.trim();
        if (!token) {
          testOut.textContent = "Paste a reader MCP token (ctl_u_...) above first.";
          return;
        }
        testOut.textContent = "Calling POST /mcp …";
        try {
          const resp = await fetch("/mcp", {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              "Accept": "application/json",
              "Authorization": "Bearer " + token,
            },
            body: JSON.stringify({
              jsonrpc: "2.0",
              id: 1,
              method: "tools/call",
              params: {
                name: testTool.value,
                arguments: { limit: 3 },
              },
            }),
          });
          const json = await resp.json();
          testOut.textContent = JSON.stringify(json, null, 2);
        } catch (err) {
          testOut.textContent = "Error: " + String(err);
        }
      });
    }
  });
})();
