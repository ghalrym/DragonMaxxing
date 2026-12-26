(function () {
  // 1. One-click AJAX Premium Toggle on /admin dashboard
  document.querySelectorAll(".js-premium-toggle").forEach((btn) => {
    btn.addEventListener("click", async (e) => {
      e.preventDefault();
      const url = btn.getAttribute("data-toggle-url");
      if (!url) return;
      btn.disabled = true;
      try {
        const res = await fetch(url, {
          method: "POST",
          headers: { Accept: "application/json" },
        });
        if (!res.ok) throw new Error("Toggle failed");
        const data = await res.json();
        const isOn = Boolean(data.is_premium);
        btn.classList.toggle("is-on", isOn);
        btn.innerHTML = `<span class="toggle-dot"></span> ${
          isOn ? "Subscriber Exclusive" : "Free Public"
        }`;
      } catch (err) {
        alert("Could not toggle premium status. Please refresh.");
      } finally {
        btn.disabled = false;
      }
    });
  });

  // 2. Live Lightweight Markdown Preview in Article Editor
  const mdInput = document.getElementById("md-content-input");
  const titleInput = document.getElementById("title-input");
  const previewEl = document.getElementById("md-live-preview");

  function simpleMarkdownPreview(md) {
    const escaped = (md || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
    return escaped
      .replace(/^### (.*)$/gm, "<h3>$1</h3>")
      .replace(/^## (.*)$/gm, "<h2>$1</h2>")
      .replace(/^# (.*)$/gm, "<h1>$1</h1>")
      .replace(/^&gt; (.*)$/gm, "<blockquote style='border-left:3px solid #c87518;padding-left:12px;font-style:italic;'>$1</blockquote>")
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/\*(.+?)\*/g, "<em>$1</em>")
      .replace(/^- (.*)$/gm, "<li>$1</li>")
      .replace(/\n\n/g, "</p><p>");
  }

  function updatePreview() {
    if (!previewEl || !mdInput) return;
    const h = titleInput && titleInput.value.trim()
      ? `<h1>${titleInput.value.replace(/</g, "&lt;")}</h1>`
      : "<h1 style='opacity:0.45;'>Article Headline Preview</h1>";
    const body = mdInput.value.trim()
      ? `<p>${simpleMarkdownPreview(mdInput.value)}</p>`
      : "<p style='opacity:0.5;'>Start writing Markdown to preview your dispatch...</p>";
    previewEl.innerHTML = h + body;
  }

  if (mdInput && previewEl) {
    mdInput.addEventListener("input", updatePreview);
    if (titleInput) titleInput.addEventListener("input", updatePreview);
    updatePreview();
  }

  // 3. Copy helpers in Admin MCP page
  document.querySelectorAll("[data-copy-target]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const el = document.querySelector(btn.getAttribute("data-copy-target"));
      if (!el) return;
      try {
        await navigator.clipboard.writeText((el.value || el.textContent || "").trim());
        const old = btn.textContent;
        btn.textContent = "Copied!";
        setTimeout(() => (btn.textContent = old), 1500);
      } catch {}
    });
  });

  // 4. Live Admin MCP Tool Verification Button on /admin/mcp
  const adminMcpBtn = document.getElementById("run-admin-mcp-test");
  const adminMcpOut = document.getElementById("admin-mcp-output");
  if (adminMcpBtn && adminMcpOut) {
    adminMcpBtn.addEventListener("click", async () => {
      adminMcpOut.textContent = "Querying POST /mcp/admin -> tools/list & get_newsroom_stats...";
      try {
        const r1 = await fetch("/mcp/admin", {
          method: "POST",
          headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/list", params: {} }),
        });
        const d1 = await r1.json();

        const r2 = await fetch("/mcp/admin", {
          method: "POST",
          headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify({
            jsonrpc: "2.0",
            id: 2,
            method: "tools/call",
            params: { name: "get_newsroom_stats", arguments: {} },
          }),
        });
        const d2 = await r2.json();
        const statsText = d2.result?.content?.[0]?.text;
        adminMcpOut.textContent = JSON.stringify(
          {
            role: "admin",
            registered_tools: (d1.result?.tools || []).map((t) => t.name),
            newsroom_stats: statsText ? JSON.parse(statsText) : d2,
          },
          null,
          2
        );
      } catch (err) {
        adminMcpOut.textContent = `Error: ${err}`;
      }
    });
  }
})();
