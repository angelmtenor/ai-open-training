// AI Open Training — page behaviour: checklist progress (stored locally) and copy buttons on code blocks.
(() => {
  const store = {
    get: (k) => { try { return localStorage.getItem(k); } catch { return null; } },
    set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* private mode */ } },
  };

  // "Done when…" checklists: remember ticks per module.
  for (const box of document.querySelectorAll('input[type="checkbox"][data-key]')) {
    const key = "aot:" + box.dataset.key;
    if (store.get(key) === "1") box.checked = true;
    box.addEventListener("change", () => { store.set(key, box.checked ? "1" : "0"); markSidebar(); });
  }

  // Sidebar: mark modules whose checklist is complete.
  function markSidebar() {
    const main = document.querySelector("main[data-module]");
    if (main) {
      const boxes = main.querySelectorAll('input[type="checkbox"][data-key]');
      const done = boxes.length > 0 && [...boxes].every((b) => b.checked);
      store.set("aot-done:" + main.dataset.module, done ? "1" : "0");
    }
    for (const a of document.querySelectorAll(".sidebar a")) {
      const slug = a.getAttribute("href").replace(".html", "");
      a.classList.toggle("done", store.get("aot-done:" + slug) === "1");
    }
  }
  markSidebar();

  // Copy buttons.
  for (const block of document.querySelectorAll(".highlight")) {
    const btn = document.createElement("button");
    btn.className = "copy";
    btn.type = "button";
    btn.textContent = "Copy";
    btn.addEventListener("click", async () => {
      const text = block.querySelector("pre").innerText.replace(/\n$/, "");
      try { await navigator.clipboard.writeText(text); btn.textContent = "Copied"; }
      catch { btn.textContent = "Select & copy"; }
      setTimeout(() => (btn.textContent = "Copy"), 1500);
    });
    block.appendChild(btn);
  }
})();
