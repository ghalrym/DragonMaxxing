(function () {
  // 1. Daylight / Night Watch Theme Persistence
  const root = document.documentElement;
  const savedTheme = localStorage.getItem("lantern-theme");
  if (savedTheme === "night") {
    root.setAttribute("data-theme", "night");
  }

  const toggleBtn = document.getElementById("theme-toggle-btn");
  function syncThemeLabel() {
    if (!toggleBtn) return;
    const isNight = root.getAttribute("data-theme") === "night";
    toggleBtn.textContent = isNight ? "Daylight Edition" : "Night Watch";
  }
  syncThemeLabel();

  if (toggleBtn) {
    toggleBtn.addEventListener("click", () => {
      const isNight = root.getAttribute("data-theme") === "night";
      if (isNight) {
        root.removeAttribute("data-theme");
        localStorage.setItem("lantern-theme", "day");
      } else {
        root.setAttribute("data-theme", "night");
        localStorage.setItem("lantern-theme", "night");
      }
      syncThemeLabel();
    });
  }

  // 2. Reading Progress Bar on Article Pages
  const progressEl = document.getElementById("reading-progress");
  if (progressEl && document.querySelector(".article-prose")) {
    window.addEventListener(
      "scroll",
      () => {
        const scrollTop = window.scrollY;
        const docHeight =
          document.documentElement.scrollHeight - window.innerHeight;
        const pct = docHeight > 0 ? Math.min(100, (scrollTop / docHeight) * 100) : 0;
        progressEl.style.width = `${pct}%`;
      },
      { passive: true }
    );
  }

  // 3. Playful Cedarbrook Valley Dispatch Status Rotator
  const tickerEl = document.getElementById("valley-dispatch-ticker");
  if (tickerEl) {
    const dispatches = [
      "M/V Cedar Belle Ferry: On Schedule · Cedar River 4.2 ft",
      "Balsam Hill Observatory Sky Lantern: Clear Green — Open Friday 8 PM",
      "91.3 FM Cedarbrook Radio: Harbor Fog Advisory Cleared",
      "MCP Agent Wire Online · Streamable HTTP JSON-RPC 2.0",
    ];
    let idx = 0;
    setInterval(() => {
      idx = (idx + 1) % dispatches.length;
      tickerEl.textContent = dispatches[idx];
    }, 6500);
  }

  // 4. Copy-to-Clipboard Helpers
  document.querySelectorAll("[data-copy-target]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const sel = btn.getAttribute("data-copy-target");
      const target = document.querySelector(sel);
      if (!target) return;
      const text = target.value || target.textContent || "";
      try {
        await navigator.clipboard.writeText(text.trim());
        const orig = btn.textContent;
        btn.textContent = "Copied!";
        setTimeout(() => (btn.textContent = orig), 1600);
      } catch {
        // Fallback ignored
      }
    });
  });

  document.querySelectorAll("[data-copy-text]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const text = btn.getAttribute("data-copy-text") || "";
      try {
        await navigator.clipboard.writeText(text);
        const orig = btn.textContent;
        btn.textContent = "Copied!";
        setTimeout(() => (btn.textContent = orig), 1600);
      } catch {
        // Fallback ignored
      }
    });
  });

  // 5. Interactive Live MCP Test Console on /account
  const mcpTestBtn = document.getElementById("run-mcp-live-test");
  const mcpOutput = document.getElementById("mcp-live-output");
  if (mcpTestBtn && mcpOutput) {
    mcpTestBtn.addEventListener("click", async () => {
      mcpOutput.textContent = "Calling POST /mcp -> tools/list & get_latest_news...";
      try {
        const res1 = await fetch("/mcp", {
          method: "POST",
          headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify({
            jsonrpc: "2.0",
            id: 1,
            method: "tools/list",
            params: {},
          }),
        });
        const toolsData = await res1.json();

        const res2 = await fetch("/mcp", {
          method: "POST",
          headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify({
            jsonrpc: "2.0",
            id: 2,
            method: "tools/call",
            params: {
              name: "get_latest_news",
              arguments: { limit: 3, include_content: false },
            },
          }),
        });
        const newsData = await res2.json();
        const toolNames = (toolsData.result?.tools || []).map((t) => t.name);
        const previewPayload = newsData.result?.content?.[0]?.text
          ? JSON.parse(newsData.result.content[0].text)
          : newsData;

        mcpOutput.textContent = JSON.stringify(
          {
            status: "connected",
            available_tools: toolNames,
            sample_latest_news: previewPayload,
          },
          null,
          2
        );
      } catch (err) {
        mcpOutput.textContent = `Error testing MCP endpoint: ${err}`;
      }
    });
  }
})();
