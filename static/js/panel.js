/* Painel — notificações em tempo real e funil Kanban */
(function () {
  "use strict";
  const csrf = () => (document.cookie.match(/(?:^|; )csrftoken=([^;]+)/) || [])[1] || "";
  const esc = (s) => String(s || "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  // Sino de notificações (atualiza a cada 60s)
  const list = document.getElementById("bellList");
  const btn = document.getElementById("bellBtn");
  async function loadFeed() {
    if (!window.SSI_FEED_URL || !list) return;
    try {
      const r = await fetch(window.SSI_FEED_URL, { credentials: "same-origin" });
      const data = await r.json();
      list.innerHTML = data.items.length ? data.items.map((n) =>
        `<a class="dropdown-item py-2 border-bottom text-wrap" href="${window.SSI_NOTIF_BASE}${n.id}/abrir/">
           <strong class="d-block small">${esc(n.title)}</strong><span class="small text-muted">${esc(n.message)}</span></a>`).join("")
        : '<p class="small text-muted p-3 mb-0">Nenhuma notificação nova.</p>';
      let badge = document.getElementById("bellCount");
      if (data.count && !badge && btn) {
        badge = document.createElement("span"); badge.id = "bellCount"; badge.className = "badge-dot"; btn.appendChild(badge);
      }
      if (badge) { badge.textContent = data.count; badge.style.display = data.count ? "" : "none"; }
    } catch { /* offline */ }
  }
  loadFeed();
  setInterval(loadFeed, 60000);

  // Kanban: arrastar e soltar entre etapas
  let dragged = null;
  document.querySelectorAll(".kcard[draggable=true]").forEach((card) => {
    card.addEventListener("dragstart", () => { dragged = card; card.classList.add("dragging"); });
    card.addEventListener("dragend", () => { card.classList.remove("dragging"); dragged = null; });
  });
  document.querySelectorAll(".kanban-col .drop").forEach((zone) => {
    zone.addEventListener("dragover", (e) => { e.preventDefault(); zone.classList.add("over"); });
    zone.addEventListener("dragleave", () => zone.classList.remove("over"));
    zone.addEventListener("drop", async (e) => {
      e.preventDefault();
      zone.classList.remove("over");
      if (!dragged) return;
      const card = dragged;
      const stage = zone.closest(".kanban-col").dataset.stage;
      const origin = card.parentElement;
      let lostReason = "";
      if (stage === "lost") {
        lostReason = window.prompt("Motivo da perda (opcional):", "") || "";
      }
      zone.prepend(card);
      const r = await fetch(card.dataset.moveUrl, {
        method: "POST", credentials: "same-origin",
        headers: { "X-CSRFToken": decodeURIComponent(csrf()), "X-Requested-With": "XMLHttpRequest" },
        body: new URLSearchParams({ stage, lost_reason: lostReason }),
      });
      if (!r.ok) { origin.prepend(card); alert("Não foi possível mover a oportunidade."); return; }
      document.querySelectorAll(".kanban-col").forEach((col) => {
        const n = col.querySelector(".n"); if (n) n.textContent = col.querySelectorAll(".kcard").length;
      });
    });
  });
})();
