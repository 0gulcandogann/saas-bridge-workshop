// Small helpers shared by the guide pages: checklists that remember, copy buttons, tabs, hints, TOC highlight.
(() => {
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* private window: not remembered */ } },
    del(k) { try { localStorage.removeItem(k); } catch (e) { /* ignore */ } },
  };

  // Checklists: every <input type=checkbox data-key> remembers its state in this browser.
  document.querySelectorAll("[data-checklist]").forEach((list) => {
    const boxes = [...list.querySelectorAll("input[type=checkbox][data-key]")];
    const fill = list.querySelector(".fill"), count = list.querySelector(".count");
    const prefix = "sisbridge-guide:" + list.dataset.checklist + ":";
    const update = () => {
      const done = boxes.filter((b) => b.checked).length;
      if (fill) fill.style.width = (boxes.length ? (done / boxes.length) * 100 : 0) + "%";
      if (count) count.textContent = done + " / " + boxes.length;
    };
    boxes.forEach((b) => {
      b.checked = store.get(prefix + b.dataset.key) === "1";
      b.addEventListener("change", () => { b.checked ? store.set(prefix + b.dataset.key, "1") : store.del(prefix + b.dataset.key); update(); });
    });
    const reset = list.querySelector("[data-reset]");
    if (reset) reset.addEventListener("click", () => { boxes.forEach((b) => { b.checked = false; store.del(prefix + b.dataset.key); }); update(); });
    update();
  });

  // Copy buttons next to every command block.
  document.querySelectorAll(".cmd").forEach((box) => {
    const pre = box.querySelector("pre");
    const btn = document.createElement("button");
    btn.type = "button"; btn.className = "copy"; btn.textContent = "Kopyala";
    btn.addEventListener("click", async () => {
      const text = [...pre.childNodes].filter((n) => !(n.classList && n.classList.contains("c")))
        .map((n) => n.textContent).join("").replace(/\n{2,}/g, "\n").trim();
      try { await navigator.clipboard.writeText(text); btn.textContent = "Kopyalandı"; btn.classList.add("done"); }
      catch (e) { btn.textContent = "Seçip kopyala"; }
      setTimeout(() => { btn.textContent = "Kopyala"; btn.classList.remove("done"); }, 1600);
    });
    box.appendChild(btn);
  });

  // Tabs.
  document.querySelectorAll("[role=tablist]").forEach((list) => {
    const tabs = [...list.querySelectorAll("[role=tab]")];
    const show = (tab) => tabs.forEach((t) => {
      const on = t === tab;
      t.setAttribute("aria-selected", String(on));
      t.tabIndex = on ? 0 : -1;
      document.getElementById(t.getAttribute("aria-controls")).hidden = !on;
    });
    tabs.forEach((t, i) => {
      t.addEventListener("click", () => show(t));
      t.addEventListener("keydown", (e) => {
        const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
        if (d) { const next = tabs[(i + d + tabs.length) % tabs.length]; show(next); next.focus(); }
      });
    });
  });

  // Hints: reveal one step at a time.
  document.querySelectorAll(".hint button").forEach((b) => {
    const p = b.nextElementSibling;
    p.hidden = true;
    b.setAttribute("aria-expanded", "false");
    b.addEventListener("click", () => { p.hidden = !p.hidden; b.setAttribute("aria-expanded", String(!p.hidden)); });
  });

  // Highlight the section you are reading in the side TOC.
  const links = [...document.querySelectorAll(".toc a")];
  if (links.length && "IntersectionObserver" in window) {
    const byId = new Map(links.map((a) => [a.getAttribute("href").slice(1), a]));
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => {
        if (!e.isIntersecting) return;
        links.forEach((a) => a.classList.remove("on"));
        const a = byId.get(e.target.id);
        if (a) a.classList.add("on");
      });
    }, { rootMargin: "0px 0px -70% 0px" });
    document.querySelectorAll("main section[id]").forEach((s) => io.observe(s));
  }
})();
