(function () {
  "use strict";

  const toast = window.cblShowToast || function () {};

  document.querySelectorAll(".js-premium-toggle").forEach((checkbox) => {
    checkbox.addEventListener("change", async () => {
      const articleId = checkbox.getAttribute("data-article-id");
      const labelEl = document.getElementById(`prem-label-${articleId}`);
      try {
        const resp = await fetch(`/admin/articles/${articleId}/toggle-premium`, {
          method: "POST",
          headers: { Accept: "application/json" },
        });
        if (resp.ok) {
          const data = await resp.json();
          checkbox.checked = Boolean(data.is_premium);
          if (labelEl) {
            labelEl.textContent = data.is_premium ? "Subscriber Exclusive" : "Free Public";
            labelEl.className = data.is_premium ? "badge badge-premium" : "badge badge-category";
          }
          toast(`Updated: ${data.label}`);
        } else {
          checkbox.checked = !checkbox.checked;
          toast("Could not toggle premium status.");
        }
      } catch (_) {
        checkbox.checked = !checkbox.checked;
      }
    });
  });

  const mdInput = document.getElementById("admin-md-input");
  const mdPreview = document.getElementById("admin-md-preview");
  if (mdInput && mdPreview) {
    let debounceTimer = null;
    async function refreshPreview() {
      try {
        const resp = await fetch("/admin/preview-markdown", {
          method: "POST",
          headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify({ content: mdInput.value }),
        });
        if (resp.ok) {
          const data = await resp.json();
          mdPreview.innerHTML = data.html || "<p><em>Start writing Markdown on the left...</em></p>";
        }
      } catch (_) {}
    }
    mdInput.addEventListener("input", () => {
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(refreshPreview, 260);
    });
    refreshPreview();
  }

  const gallerySelect = document.getElementById("admin-gallery-picker");
  const imageUrlInput = document.getElementById("admin-image-url");
  if (gallerySelect && imageUrlInput) {
    gallerySelect.addEventListener("change", () => {
      if (gallerySelect.value) {
        imageUrlInput.value = gallerySelect.value;
      }
    });
  }

  // Admin Live MCP Test Button (Publish Test Dispatch or List Pressroom)
  document.querySelectorAll("[data-admin-mcp]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const mode = btn.getAttribute("data-admin-mcp");
      const tokenEl = document.getElementById("admin-mcp-token-val");
      const outEl = document.getElementById("admin-mcp-console-out");
      const token = tokenEl ? tokenEl.value.trim() : "";

      let rpc = {
        jsonrpc: "2.0",
        id: 101,
        method: "tools/list",
        params: {},
      };
      if (mode === "list_articles") {
        rpc = {
          jsonrpc: "2.0",
          id: 102,
          method: "tools/call",
          params: { name: "list_admin_articles", arguments: { include_drafts: true, limit: 8 } },
        };
      }

      if (outEl) outEl.textContent = "Calling POST /mcp/admin ...";
      try {
        const res = await fetch("/mcp/admin", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Accept: "application/json",
            Authorization: "Bearer " + token,
          },
          body: JSON.stringify(rpc),
        });
        const data = await res.json();
        if (outEl) outEl.textContent = JSON.stringify(data, null, 2);
        toast(`Admin MCP HTTP ${res.status}`);
      } catch (err) {
        if (outEl) outEl.textContent = String(err);
      }
    });
  });
})();
