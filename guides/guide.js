// Shared helpers for the guide pages: TR/EN switch, remembered checklists, copy buttons,
// tabs, hints, step-by-step stations and the TOC highlight. Nothing leaves the browser.
(() => {
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* private window: not remembered */ } },
    del(k) { try { localStorage.removeItem(k); } catch (e) { /* ignore */ } },
  };
  const root = document.documentElement;
  const t = (tr, en) => (root.dataset.lang === "en" ? en : tr);

  // ---------- language ----------
  const fromUrl = new URLSearchParams(location.search).get("lang");
  const setLang = (lang) => {
    root.dataset.lang = lang;
    root.lang = lang;
    const title = document.querySelector("title");
    if (title && title.dataset[lang]) title.textContent = title.dataset[lang];
    document.querySelectorAll(".lang button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.set === lang)));
    store.set("sisbridge-guide:lang", lang);
    document.dispatchEvent(new Event("langchange"));
  };
  setLang(fromUrl === "en" || fromUrl === "tr" ? fromUrl : store.get("sisbridge-guide:lang") || root.dataset.lang || "tr");
  document.querySelectorAll(".lang button").forEach((b) => b.addEventListener("click", () => setLang(b.dataset.set)));

  // ---------- checklists ----------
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

  // ---------- copy buttons ----------
  function initCopy(scope) { scope.querySelectorAll(".cmd").forEach((box) => {
    const pre = box.querySelector("pre");
    const btn = document.createElement("button");
    btn.type = "button"; btn.className = "copy";
    const label = () => { btn.textContent = t("Kopyala", "Copy"); btn.classList.remove("done"); };
    label();
    document.addEventListener("langchange", label);
    btn.addEventListener("click", async () => {
      const text = [...pre.childNodes].filter((n) => !(n.classList && n.classList.contains("c")))
        .map((n) => n.textContent).join("").split("\n").map((l) => l.trimEnd()).filter(Boolean).join("\n").trim();
      try { await navigator.clipboard.writeText(text); btn.textContent = t("Kopyalandı", "Copied"); btn.classList.add("done"); }
      catch (e) { btn.textContent = t("Seçip kopyala", "Select & copy"); }
      setTimeout(label, 1600);
    });
    box.appendChild(btn);
  }); }
  initCopy(document);

  // ---------- tabs ----------
  document.querySelectorAll("[role=tablist]").forEach((list) => {
    const tabs = [...list.querySelectorAll("[role=tab]")];
    const show = (tab) => tabs.forEach((x) => {
      const on = x === tab;
      x.setAttribute("aria-selected", String(on));
      x.tabIndex = on ? 0 : -1;
      document.getElementById(x.getAttribute("aria-controls")).hidden = !on;
    });
    tabs.forEach((x, i) => {
      x.addEventListener("click", () => show(x));
      x.addEventListener("keydown", (e) => {
        const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
        if (d) { const next = tabs[(i + d + tabs.length) % tabs.length]; show(next); next.focus(); }
      });
    });
  });

  // ---------- hints ----------
  document.querySelectorAll(".hint button").forEach((b) => {
    const p = b.nextElementSibling;
    p.hidden = true;
    b.setAttribute("aria-expanded", "false");
    b.addEventListener("click", () => { p.hidden = !p.hidden; b.setAttribute("aria-expanded", String(!p.hidden)); });
  });

  // ---------- stations: one step at a time, remembered ----------
  const route = new Map([...document.querySelectorAll(".route li[data-ring]")].map((li) => [li.dataset.ring, li]));
  const paintRoute = () => {
    let nowSet = false;
    route.forEach((li, ring) => {
      if (ring === "start") return;
      const done = store.get("sisbridge-guide:done:" + ring) === "1";
      li.classList.toggle("done", done);
      li.classList.remove("now");
      if (!done && !nowSet && ring !== "ticket") { li.classList.add("now"); nowSet = true; }
    });
    const ticket = route.get("ticket");
    if (ticket) ticket.classList.toggle("done", ["r1", "r2", "r3"].every((r) => store.get("sisbridge-guide:done:" + r) === "1"));
  };
  const stations = [];
  document.querySelectorAll(".station[data-ring]").forEach((st) => {
    const ring = st.dataset.ring;
    const steps = [...st.querySelectorAll(".step")];
    const next = st.querySelector("[data-next]"), restart = st.querySelector("[data-restart]"), done = st.querySelector("[data-done]");
    const reflect = st.querySelector(".reflect");
    const key = "sisbridge-guide:step:" + ring, doneKey = "sisbridge-guide:done:" + ring;
    let shown = Math.min(Math.max(parseInt(store.get(key) || "1", 10) || 1, 1), steps.length);
    const paint = () => {
      steps.forEach((s, i) => { s.hidden = i >= shown; });
      next.disabled = shown >= steps.length;
      const count = st.querySelector("[data-count]");
      if (count) count.textContent = t("Adım ", "Step ") + shown + " / " + steps.length;
      next.querySelectorAll("[data-l]").forEach((n) => { n.hidden = false; });
      const isDone = store.get(doneKey) === "1";
      done.classList.toggle("done", isDone);
      done.setAttribute("aria-pressed", String(isDone));
      if (reflect) reflect.hidden = !isDone;
      paintRoute();
    };
    next.addEventListener("click", () => {
      shown = Math.min(shown + 1, steps.length);
      store.set(key, String(shown));
      paint();
      steps[shown - 1].classList.add("fresh");
      steps[shown - 1].scrollIntoView({ behavior: "smooth", block: "nearest" });
    });
    restart.addEventListener("click", () => { shown = 1; store.set(key, "1"); paint(); });
    done.addEventListener("click", () => {
      store.get(doneKey) === "1" ? store.del(doneKey) : store.set(doneKey, "1");
      paint();
    });
    paint();
    stations.push(paint);
  });
  document.addEventListener("langchange", () => stations.forEach((p) => p()));
  paintRoute();

  // ---------- instructor's example reports (served by the lab at /help/examples.json; hidden when there are none) ----------
  const exBox = document.getElementById("examples-box"), exList = document.getElementById("examples-list");
  if (exBox && exList && location.protocol.startsWith("http")) {
    fetch("/help/examples.json").then((r) => (r.ok ? r.json() : { examples: [] })).then(async (d) => {
      for (const name of d.examples || []) {
        const text = await fetch("/static/help/examples/" + encodeURIComponent(name)).then((r) => (r.ok ? r.text() : null)).catch(() => null);
        if (text === null) continue;
        const wrap = document.createElement("div");
        wrap.className = "cmd";
        const label = document.createElement("p");
        label.className = "small muted";
        label.textContent = name.replace(/\.txt$/, "").replace(/[-_]+/g, " ");
        const pre = document.createElement("pre");
        pre.textContent = text;
        wrap.appendChild(pre);
        exList.append(label, wrap);
      }
      if (exList.children.length) { exBox.hidden = false; initCopy(exList); }
    }).catch(() => { /* no examples */ });
  }

  // ---------- compact route once it sticks ----------
  const sentinel = document.getElementById("route-sentinel"), routeNav = document.querySelector(".route");
  if (sentinel && routeNav && "IntersectionObserver" in window) {
    new IntersectionObserver(([e]) => routeNav.classList.toggle("stuck", !e.isIntersecting), { rootMargin: "-10px 0px 0px 0px" }).observe(sentinel);
  }

  // ---------- TOC highlight ----------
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
