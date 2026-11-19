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
    store.set("nextbridge-guide:lang", lang);
    document.dispatchEvent(new Event("langchange"));
  };
  setLang(fromUrl === "en" || fromUrl === "tr" ? fromUrl : store.get("nextbridge-guide:lang") || root.dataset.lang || "tr");
  document.querySelectorAll(".lang button").forEach((b) => b.addEventListener("click", () => setLang(b.dataset.set)));

  // ---------- checklists ----------
  document.querySelectorAll("[data-checklist]").forEach((list) => {
    const boxes = [...list.querySelectorAll("input[type=checkbox][data-key]")];
    const fill = list.querySelector(".fill"), count = list.querySelector(".count");
    const prefix = "nextbridge-guide:" + list.dataset.checklist + ":";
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
  document.querySelectorAll(".cmd").forEach((box) => {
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
  });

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
      const done = store.get("nextbridge-guide:done:" + ring) === "1";
      li.classList.toggle("done", done);
      li.classList.remove("now");
      if (!done && !nowSet && ring !== "ticket") { li.classList.add("now"); nowSet = true; }
    });
    const ticket = route.get("ticket");
    if (ticket) ticket.classList.toggle("done", ["r1", "r2", "r3"].every((r) => store.get("nextbridge-guide:done:" + r) === "1"));
  };
  const stations = [];
  document.querySelectorAll(".station[data-ring]").forEach((st) => {
    const ring = st.dataset.ring;
    const steps = [...st.querySelectorAll(".step")];
    const next = st.querySelector("[data-next]"), restart = st.querySelector("[data-restart]"), done = st.querySelector("[data-done]");
    const reflect = st.querySelector(".reflect");
    const key = "nextbridge-guide:step:" + ring, doneKey = "nextbridge-guide:done:" + ring;
    let shown = Math.min(Math.max(parseInt(store.get(key) || "1", 10) || 1, 1), steps.length);
    const paint = () => {
      steps.forEach((s, i) => { s.hidden = i >= shown; s.classList.toggle("done", i < shown - 1); });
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
    const help = st.querySelector("[data-help]");
    if (help) help.addEventListener("click", () => {  // still stuck: open this ring's catch-up box
      const box = st.querySelector("details.catch");
      if (box) { box.open = true; box.scrollIntoView({ behavior: "smooth", block: "center" }); }
    });
    done.addEventListener("click", () => {
      store.get(doneKey) === "1" ? store.del(doneKey) : store.set(doneKey, "1");
      paint();
    });
    paint();
    stations.push(paint);
  });
  document.addEventListener("langchange", () => stations.forEach((p) => p()));
  paintRoute();

  // ---------- "where am I": live status of the lab, only when this page is served by the lab ----------
  const strip = document.getElementById("status-strip");
  if (strip && location.protocol.startsWith("http")) {
    const getJson = (path) => fetch(path, { credentials: "same-origin" }).then((r) => r.json().catch(() => null)).catch(() => null);
    const pill = (state, label) => {
      const el = document.createElement("span");
      el.className = "st " + state;
      el.textContent = (state === "ok" ? "✓ " : state === "no" ? "✗ " : "• ") + label;
      return el;
    };
    const firstOpenRing = () => ["r1", "r2", "r3"].find((r) => store.get("nextbridge-guide:done:" + r) !== "1");
    const render = (setup, me, tk) => {
      strip.replaceChildren();
      const labOk = !!(setup && setup.saasbot && setup.tickets && setup.ops && (setup.llm || []).some((m) => m.status === "ok"));
      const user = me && me.user, order = tk && tk.order, ticket = user && tk && tk.ticket;
      strip.append(
        pill(labOk ? "ok" : "no", labOk ? t("Lab hazır", "Lab ready") : t("Lab hazır değil: /setup", "Lab not ready: /setup")),
        pill(user ? "ok" : "", user ? t("Hesap açık", "Signed in") : t("Hesap yok: siteden aç", "Not signed in: sign in on the site")),
        pill(order ? "ok" : "", order ? t("Sipariş: ", "Order: ") + order.order_id : t("Sipariş yok: Pay'e bas", "No order: press Pay")),
        pill(ticket ? "ok" : "", ticket ? t("Bilet kesildi 🎉", "Ticket issued 🎉") : t("Bilet yok", "No ticket yet")),
      );
      const spacer = document.createElement("span"); spacer.className = "spacer"; strip.append(spacer);
      const go = document.createElement("button");
      go.type = "button"; go.className = "btn primary"; go.textContent = ticket ? t("Kapanışa git", "Go to the wrap-up") : t("Kaldığın yerden devam et", "Resume where you left off");
      go.addEventListener("click", () => {
        const target = ticket ? document.getElementById("bitti") : document.getElementById(firstOpenRing() || "bitti");
        if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
      });
      const again = document.createElement("button");
      again.type = "button"; again.className = "linkish"; again.textContent = t("Yenile", "Refresh");
      again.addEventListener("click", refresh);
      strip.append(again, go);
      strip.hidden = false;
    };
    let last = [null, null, null];
    async function refresh() {
      last = await Promise.all([getJson("/api/setup-check"), getJson("/api/account/me"), getJson("/api/ticket")]);
      render(...last);
    }
    document.addEventListener("langchange", () => { if (!strip.hidden) render(...last); });
    refresh();
  }

  // ---------- links into a closed box open it first ----------
  const openAround = (el) => { for (let n = el; n; n = n.parentElement) if (n.tagName === "DETAILS") n.open = true; };
  document.addEventListener("click", (e) => {
    const a = e.target.closest && e.target.closest('a[href^="#"]');
    if (!a || a.getAttribute("href").length < 2) return;
    const target = document.getElementById(a.getAttribute("href").slice(1));
    if (target) openAround(target);
  });
  window.addEventListener("hashchange", () => { const el = document.getElementById(location.hash.slice(1)); if (el) { openAround(el); el.scrollIntoView(); } });
  if (location.hash.length > 1) { const el = document.getElementById(location.hash.slice(1)); if (el) openAround(el); }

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
