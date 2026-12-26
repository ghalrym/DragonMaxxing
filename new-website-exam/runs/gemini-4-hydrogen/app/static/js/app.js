(function () {
  // Theme persistence (Paper vs Night Edition)
  const root = document.documentElement;
  const saved = localStorage.getItem("cedarbrook-theme");
  if (saved === "dark") {
    root.setAttribute("data-theme", "dark");
  }

  document.addEventListener("click", function (e) {
    const toggleBtn = e.target.closest("[data-theme-toggle]");
    if (toggleBtn) {
      const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      if (next === "dark") {
        root.setAttribute("data-theme", "dark");
      } else {
        root.removeAttribute("data-theme");
      }
      localStorage.setItem("cedarbrook-theme", next);
      toggleBtn.textContent = next === "dark" ? "Paper Edition" : "Night Edition";
    }

    const copyBtn = e.target.closest("[data-copy-target]");
    if (copyBtn) {
      const targetId = copyBtn.getAttribute("data-copy-target");
      const el = document.getElementById(targetId);
      if (el) {
        const text = el.textContent || el.value || "";
        navigator.clipboard.writeText(text.trim()).then(function () {
          const orig = copyBtn.textContent;
          copyBtn.textContent = "Copied!";
          setTimeout(function () {
            copyBtn.textContent = orig;
          }, 1500);
        });
      }
    }
  });
})();

async function runMcpConsoleCall(endpoint, token, method, params) {
  const outputEl = document.getElementById("mcp-console-output");
  if (!outputEl) return;
  outputEl.textContent = "Sending JSON-RPC 2.0 request to " + endpoint + "...";

  try {
    const resp = await fetch(endpoint, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Authorization": "Bearer " + token
      },
      body: JSON.stringify({
        jsonrpc: "2.0",
        id: Date.now(),
        method: method,
        params: params || {}
      })
    });
    const data = await resp.json();
    outputEl.textContent = JSON.stringify(data, null, 2);
  } catch (err) {
    outputEl.textContent = "Request failed: " + err.message;
  }
}
