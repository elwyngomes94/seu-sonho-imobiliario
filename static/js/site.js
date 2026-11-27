/* SEU SONHO IMOBILIÁRIO — interações do site (sem dependências além do Bootstrap) */
(function () {
  "use strict";

  const $ = (sel, ctx = document) => ctx.querySelector(sel);
  const $$ = (sel, ctx = document) => Array.from(ctx.querySelectorAll(sel));

  function csrf() {
    const m = document.cookie.match(/(?:^|; )csrftoken=([^;]+)/);
    return m ? decodeURIComponent(m[1]) : ($("[name=csrfmiddlewaretoken]") || {}).value || "";
  }

  function toast(message) {
    let box = $("#ssi-toast");
    if (!box) {
      box = document.createElement("div");
      box.id = "ssi-toast";
      box.setAttribute("role", "status");
      box.style.cssText = "position:fixed;left:50%;top:84px;transform:translateX(-50%);z-index:3000;background:#0B1F3A;" +
        "color:#fff;padding:.7rem 1.2rem;border-radius:999px;font-weight:600;box-shadow:0 10px 30px -10px rgba(0,0,0,.4);" +
        "transition:opacity .3s;opacity:0;max-width:92vw;text-align:center";
      document.body.appendChild(box);
    }
    box.textContent = message;
    box.style.opacity = "1";
    clearTimeout(box._t);
    box._t = setTimeout(() => (box.style.opacity = "0"), 2600);
  }

  async function post(url, data = {}) {
    const body = new URLSearchParams(data);
    const res = await fetch(url, {
      method: "POST", body, credentials: "same-origin",
      headers: { "X-CSRFToken": csrf(), "X-Requested-With": "XMLHttpRequest" },
    });
    return { status: res.status, data: await res.json().catch(() => ({})) };
  }

  // Cabeçalho com sombra ao rolar
  const header = $(".site-header");
  if (header) {
    const onScroll = () => header.classList.toggle("scrolled", window.scrollY > 8);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
  }

  // Animações suaves de entrada
  if ("IntersectionObserver" in window) {
    const io = new IntersectionObserver((entries) => entries.forEach((e) => {
      if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
    }), { threshold: 0.12 });
    $$(".reveal").forEach((el) => io.observe(el));
  } else {
    $$(".reveal").forEach((el) => el.classList.add("in"));
  }

  // Favoritos
  document.addEventListener("click", async (ev) => {
    const btn = ev.target.closest("[data-favorite]");
    if (!btn) return;
    ev.preventDefault();
    const { status, data } = await post(btn.dataset.favorite);
    if (status === 401 || data.login_required) {
      window.location.href = btn.dataset.login || "/conta/entrar/";
      return;
    }
    if (data.ok) {
      $$(`[data-favorite="${btn.dataset.favorite}"]`).forEach((b) => {
        b.classList.toggle("active", data.favorited);
        b.setAttribute("aria-pressed", data.favorited ? "true" : "false");
        const icon = b.querySelector("i");
        if (icon) icon.className = data.favorited ? "bi bi-heart-fill" : "bi bi-heart";
        const label = b.querySelector("[data-label]");
        if (label) label.textContent = data.favorited ? "Salvo" : "Salvar";
      });
      toast(data.favorited ? "Salvo nos seus favoritos ♥" : "Removido dos favoritos");
    }
  });

  // Comparador
  document.addEventListener("click", async (ev) => {
    const btn = ev.target.closest("[data-compare]");
    if (!btn) return;
    ev.preventDefault();
    const { data } = await post(btn.dataset.compare);
    if (!data.ok) return;
    toast(data.message);
    $$(`[data-compare="${btn.dataset.compare}"]`).forEach((b) => {
      b.classList.toggle("active", data.in_compare);
      const label = b.querySelector("[data-label]");
      if (label) label.textContent = data.in_compare ? "Comparando" : "Comparar";
    });
    const bar = $("#compare-bar");
    if (bar) {
      bar.classList.toggle("d-none", data.count === 0);
      const c = $("[data-compare-count]", bar);
      if (c) c.textContent = data.count;
    }
  });

  // Galeria com lightbox (teclado e gestos)
  const lb = $("#lightbox");
  if (lb) {
    const items = $$("[data-gallery]").map((a) => ({ src: a.getAttribute("href"), alt: a.dataset.alt || "" }));
    const img = $("img", lb);
    const count = $(".lb-count", lb);
    let idx = 0;
    const show = (i) => {
      idx = (i + items.length) % items.length;
      img.src = items[idx].src;
      img.alt = items[idx].alt;
      count.textContent = `${idx + 1} / ${items.length}`;
    };
    const open = (i) => { show(i); lb.classList.add("open"); document.body.style.overflow = "hidden"; };
    const close = () => { lb.classList.remove("open"); document.body.style.overflow = ""; };
    $$("[data-gallery]").forEach((a, i) => a.addEventListener("click", (e) => { e.preventDefault(); open(i); }));
    $$("[data-open-gallery]").forEach((b) => b.addEventListener("click", () => open(0)));
    $(".lb-close", lb).addEventListener("click", close);
    $(".lb-prev", lb).addEventListener("click", () => show(idx - 1));
    $(".lb-next", lb).addEventListener("click", () => show(idx + 1));
    lb.addEventListener("click", (e) => { if (e.target === lb) close(); });
    document.addEventListener("keydown", (e) => {
      if (!lb.classList.contains("open")) return;
      if (e.key === "Escape") close();
      if (e.key === "ArrowLeft") show(idx - 1);
      if (e.key === "ArrowRight") show(idx + 1);
    });
    let x0 = null;
    lb.addEventListener("touchstart", (e) => (x0 = e.touches[0].clientX), { passive: true });
    lb.addEventListener("touchend", (e) => {
      if (x0 === null) return;
      const dx = e.changedTouches[0].clientX - x0;
      if (Math.abs(dx) > 40) show(idx + (dx < 0 ? 1 : -1));
      x0 = null;
    });
  }

  // Compartilhamento
  document.addEventListener("click", async (ev) => {
    const copy = ev.target.closest("[data-copy]");
    if (copy) {
      ev.preventDefault();
      try { await navigator.clipboard.writeText(copy.dataset.copy); toast("Link copiado!"); }
      catch { window.prompt("Copie o link:", copy.dataset.copy); }
    }
    const share = ev.target.closest("[data-share]");
    if (share && navigator.share) {
      ev.preventDefault();
      navigator.share({ title: share.dataset.title, text: share.dataset.title, url: share.dataset.share }).catch(() => {});
    }
  });
  if (!navigator.share) $$("[data-share]").forEach((b) => b.classList.add("d-none"));

  // Máscara de telefone (BR)
  $$("[data-mask=phone]").forEach((input) => {
    input.addEventListener("input", () => {
      let d = input.value.replace(/\D/g, "").slice(0, 13);
      if (d.length > 11 && d.startsWith("55")) d = d.slice(2);
      if (d.length <= 10) input.value = d.replace(/(\d{0,2})(\d{0,4})(\d{0,4})/, (m, a, b, c) =>
        (a ? `(${a}` : "") + (a.length === 2 ? ") " : "") + b + (c ? `-${c}` : ""));
      else input.value = d.replace(/(\d{2})(\d{5})(\d{0,4})/, "($1) $2-$3");
    });
  });

  // CEP → endereço (ViaCEP, consulta feita pelo navegador do usuário)
  $$("[data-cep]").forEach((input) => {
    input.addEventListener("blur", async () => {
      const cep = input.value.replace(/\D/g, "");
      if (cep.length !== 8) return;
      input.value = cep.replace(/(\d{5})(\d{3})/, "$1-$2");
      try {
        const r = await fetch(`https://viacep.com.br/ws/${cep}/json/`);
        const j = await r.json();
        if (j.erro) return;
        const form = input.form;
        const set = (name, v) => { const f = form.querySelector(`[name=${name}]`); if (f && !f.value) f.value = v; };
        set("address", j.logradouro || ""); set("neighborhood", j.bairro || ""); set("city", j.localidade || ""); set("state", j.uf || "");
      } catch { /* sem conexão: preenchimento manual */ }
    });
  });

  // Horários disponíveis para agendamento de visita
  const slotsBox = $("[data-slots-url]");
  if (slotsBox) {
    const dateInput = $("[data-slots-date]");
    const timeSelect = $("[data-slots-time]");
    const grid = $("#slot-grid");
    const msg = $("#slot-msg");
    const load = async () => {
      if (!dateInput.value) return;
      grid.innerHTML = '<span class="text-muted small">Consultando agenda do corretor…</span>';
      const res = await fetch(`${slotsBox.dataset.slotsUrl}?date=${dateInput.value}`, { credentials: "same-origin" });
      const data = await res.json().catch(() => ({ slots: [] }));
      const current = timeSelect.value;
      timeSelect.innerHTML = '<option value="">Escolha um horário</option>';
      grid.innerHTML = "";
      (data.slots || []).forEach((s) => {
        const opt = document.createElement("option");
        opt.value = s; opt.textContent = s; if (s === current) opt.selected = true;
        timeSelect.appendChild(opt);
        const b = document.createElement("button");
        b.type = "button"; b.textContent = s; if (s === current) b.classList.add("active");
        b.addEventListener("click", () => {
          timeSelect.value = s;
          $$("button", grid).forEach((x) => x.classList.remove("active"));
          b.classList.add("active");
        });
        grid.appendChild(b);
      });
      msg.textContent = data.message || "";
    };
    dateInput.addEventListener("change", load);
    if (dateInput.value) load();
  }

  // Busca: auto-submit em ordenação, finalidade e cidade
  $$("[data-autosubmit]").forEach((el) => el.addEventListener("change", () => {
    if (el.name === "cidade") $$("input[type=hidden][name=bairro]", el.form).forEach((h) => h.remove());
    el.form.submit();
  }));

  // Menu de filtros: faixas de preço rápidas e aplicação automática no computador
  const filtersForm = $("#filtersForm");
  if (filtersForm) {
    const desktop = window.matchMedia("(min-width: 992px)");
    $$(".preset", filtersForm).forEach((b) => b.addEventListener("click", () => {
      const isArea = b.classList.contains("area-preset");
      const [minF, maxF] = isArea ? ["area_min", "area_max"] : ["preco_min", "preco_max"];
      const siblings = $$(isArea ? ".area-preset" : ".preset:not(.area-preset)", filtersForm);
      const active = b.classList.contains("active");
      filtersForm[minF].value = active ? "" : b.dataset.min;
      filtersForm[maxF].value = active ? "" : b.dataset.max;
      siblings.forEach((x) => x.classList.remove("active"));
      if (!active) b.classList.add("active");
      if (desktop.matches) filtersForm.requestSubmit();
    }));
    filtersForm.addEventListener("change", (e) => {
      if (e.target.name === "cidade") {  // nova cidade: zera o bairro
        $$("input[name=bairro]", filtersForm).forEach((r) => { r.checked = r.value === ""; });
      }
      if (!desktop.matches) return;
      if (e.target.matches("input[type=checkbox], input[type=radio], select")) filtersForm.requestSubmit();
    });
    // remove campos vazios da URL
    filtersForm.addEventListener("submit", () => {
      $$("input, select", filtersForm).forEach((el) => { if (!el.value && el.type !== "checkbox" && el.type !== "radio") el.disabled = true; });
    });
  }
})();
