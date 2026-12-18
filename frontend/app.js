let appState = null;

function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.add("show");
  setTimeout(() => el.classList.remove("show"), 3200);
}

async function apiGet(url) {
  const r = await fetch(url);
  return r.json();
}

async function apiPost(url, payload) {
  const r = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await r.json();
  if (!r.ok) throw new Error(data.error || "Error en la petició");
  return data;
}

function switchRole(role) {
  document.querySelectorAll(".role-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.role === role);
  });
  document.querySelectorAll(".role-view").forEach((v) => v.classList.remove("active"));
  document.getElementById(`view-${role}`).classList.add("active");

  if (role === "family") {
    loadFamilyView();
  } else if (role === "cfo") {
    loadCFOAnalytics();
  } else {
    refreshOverview();
  }
}

function openTabletSub(screen) {
  document.querySelectorAll(".tablet-screen").forEach((s) => s.classList.remove("active"));
  document.getElementById(`tablet-${screen}`).classList.add("active");
}

function toggleLargeText() {
  document.body.classList.toggle("large-text");
  document.getElementById("btn-textsize").classList.toggle("active");
}

function toggleHighContrast() {
  document.body.classList.toggle("high-contrast");
  document.getElementById("btn-contrast").classList.toggle("active");
}

function readCurrentView() {
  if (!("speechSynthesis" in window)) {
    showToast("El navegador no suporta lectura en veu alta.");
    return;
  }
  window.speechSynthesis.cancel();
  const activeView = document.querySelector(".role-view.active");
  const text = activeView ? activeView.innerText.slice(0, 450) : "SeniorLife";
  const utter = new SpeechSynthesisUtterance(text);
  utter.lang = "ca-ES";
  window.speechSynthesis.speak(utter);
  showToast("Llegint la pantalla en veu alta...");
}

async function refreshOverview() {
  appState = await apiGet("/api/overview");
  renderAll();
}

function renderAll() {
  if (!appState) return;
  const u = appState.usuari;
  document.getElementById("t-user-name").textContent = u.nom;
  document.getElementById("t-profile-badge").textContent = `Perfil Mèdic: ${u.perfil_medic_estat} · Cita: ${u.cita_videoconf || "Cap"}`;
  document.getElementById("d-hc-badge").textContent = `HC: ${u.codi_historia_clinica}`;
  document.getElementById("reg-rgpd").checked = u.consentiment_rgpd;
  document.getElementById("reg-malalties").value = u.malalties || "";

  renderMeds();
  renderGroups();
  renderContactsAndChat();
  renderTabletHealth();
  renderPrivacy();
  renderDoctor();
}

function renderMeds() {
  const box = document.getElementById("meds-list");
  box.innerHTML = appState.medicaments
    .map(
      (m) => `
      <div class="item-card">
        <div>
          <strong>${m.franja} · ${m.hora} h — ${m.nom}</strong>
          <div class="muted">${m.dosi}</div>
        </div>
        <div class="btn-row">
          ${
            m.presa_avui
              ? `<span class="status-pill">✓ Presa confirmada</span>
                 <button class="btn-secondary" onclick="markMed(${m.id_med}, false)">↶ Desfer</button>`
              : `<button class="btn-primary" onclick="markMed(${m.id_med}, true)">✓ JA L'HE PRESA</button>`
          }
        </div>
      </div>`
    )
    .join("");
}

async function markMed(idMed, presa) {
  appState = await apiPost("/api/medication/take", { id_med: idMed, presa });
  renderAll();
  showToast(presa ? "Presa confirmada!" : "Acció desfeta correctament.");
}

function renderGroups() {
  const q = (document.getElementById("group-filter").value || "").trim().toLowerCase();
  const filtered = appState.grups.filter(
    (g) => !q || g.nom.toLowerCase().includes(q) || g.zona.toLowerCase().includes(q) || g.interessos.toLowerCase().includes(q)
  );
  const box = document.getElementById("groups-list");
  if (!filtered.length) {
    box.innerHTML = `<div class="info-banner">No s'han trobat coincidències exactes. Prova 'Sarrià', 'lectura' o 'cuina' per veure grups propers!</div>`;
    return;
  }
  box.innerHTML = filtered
    .map(
      (g) => `
      <div class="item-card">
        <div>
          <strong>${g.nom}</strong>
          <div class="muted">Zona: ${g.zona} · Interessos: ${g.interessos} · ${g.membres} membres</div>
        </div>
        <div>
          ${
            g.unit
              ? `<button class="btn-secondary" onclick="toggleGroup(${g.id_grup}, false)">✓ Membre (Sortir)</button>`
              : `<button class="btn-primary" onclick="toggleGroup(${g.id_grup}, true)">Unir-me al grup</button>`
          }
        </div>
      </div>`
    )
    .join("");
}

async function toggleGroup(idGrup, unit) {
  appState = await apiPost("/api/groups/join", { id_grup: idGrup, unit });
  renderAll();
  showToast(unit ? "T'has unit al grup!" : "Has sortit del grup.");
}

function renderContactsAndChat() {
  const xarxa = appState.xarxes_socials[0];
  document.getElementById("xarxa-summary").textContent = xarxa
    ? `Xarxa #${xarxa.num_identificacio}: "${xarxa.titol}" · Comptador emmagatzemat /numPersones (P8): ${xarxa.num_persones} persones`
    : "Sense xarxa social";

  document.getElementById("contacts-list").innerHTML = appState.persones_xarxa
    .map(
      (p) => `
      <div class="item-card">
        <div>
          <strong>${p.nom}</strong> <span class="muted">(${p.rol})</span>
          <div class="muted">${p.detall} · Tel: ${p.telefons}</div>
        </div>
        <button class="btn-primary" onclick="startVideoCall('${p.nom}')">📹 Videotrucar</button>
      </div>`
    )
    .join("");

  document.getElementById("chat-feed").innerHTML = (appState.missatges || [])
    .map(
      (m) => `
      <div class="audit-row">
        <strong>${m.autor} &rarr; ${m.destinatari}</strong> <span class="muted">(${m.tipus} · ${m.hora})</span><br/>
        ${m.contingut}
      </div>`
    )
    .join("");
}

function startVideoCall(nom) {
  document.getElementById("vc-title").textContent = `📹 Videotrucada activa amb ${nom}`;
  document.getElementById("videocall-room").style.display = "block";
  showToast(`Trucant per videoconferència a ${nom}...`);
}

function endVideoCall() {
  document.getElementById("videocall-room").style.display = "none";
  showToast("Videotrucada finalitzada.");
}

async function addNetworkPerson() {
  try {
    appState = await apiPost("/api/network/add-person", {
      dni: document.getElementById("np-dni").value,
      nom: document.getElementById("np-nom").value,
      rol: document.getElementById("np-rol").value,
      telefon: document.getElementById("np-tel").value,
      extra: document.getElementById("np-extra").value,
      data_naix_iso: document.getElementById("np-naix").value,
    });
    renderAll();
    showToast("Persona afegida i /numPersones actualitzat automàticament!");
  } catch (e) {
    showToast("Restricció P8: " + e.message);
  }
}

async function sendChatMessage(autor) {
  try {
    appState = await apiPost("/api/messages", {
      destinatari: document.getElementById("msg-dest").value,
      autor,
      tipus: document.getElementById("msg-type").value,
      contingut: document.getElementById("msg-text").value,
    });
    document.getElementById("msg-text").value = "";
    renderAll();
    showToast("Missatge enviat!");
  } catch (e) {
    showToast("Error: " + e.message);
  }
}

function renderTabletHealth() {
  const passos = appState.ultimes_mesures["Passos"] ? appState.ultimes_mesures["Passos"].valors[0] : 0;
  const falten = Math.max(0, 5000 - Math.round(passos));
  document.getElementById("motivation-banner").innerHTML =
    falten > 0
      ? `💪 Activitat d'avui: <strong>${Math.round(passos)} passos</strong> — Només et falten ${falten} passos per a l'objectiu! Anima't a passejar amb el teu grup.`
      : `🌟 Enhorabona! Ja has superat els 5.000 passos d'avui (${Math.round(passos)} passos)!`;

  const vitals = Object.values(appState.ultimes_mesures);
  document.getElementById("tablet-vitals").innerHTML = vitals
    .map(
      (m) => `
      <div class="metric-card">
        <div><strong>${m.constant_nom}</strong></div>
        <div class="metric-val">${m.valors.join(", ")} ${m.unitats}</div>
        <div class="muted">${m.data_legacy} · ${m.hora}</div>
      </div>`
    )
    .join("");
}

async function saveMedicalRegister(estat) {
  const consentiment = document.getElementById("reg-rgpd").checked;
  const malalties = document.getElementById("reg-malalties").value;
  const cita_videoconf = document.getElementById("reg-cita").value;
  appState = await apiPost("/api/medical/register", { consentiment, malalties, estat, cita_videoconf });
  renderAll();
  showToast(`Registre mèdic actualitzat: ${appState.usuari.perfil_medic_estat}`);
}

function renderPrivacy() {
  const p = appState.usuari.permisos;
  const defs = [
    { key: "activitat", label: "Activitat física (passos diaris)" },
    { key: "son", label: "Hores i cicles de son" },
    { key: "constants", label: "Constants vitals del wearable i ECG" },
    { key: "rgpd", label: "Consentiment general RGPD (seguiment)" },
  ];
  document.getElementById("privacy-toggles").innerHTML = defs
    .map((d) => {
      const val = d.key === "rgpd" ? appState.usuari.consentiment_rgpd : p[d.key];
      return `
        <div class="toggle-row">
          <div><strong>${d.label}</strong></div>
          <button class="${val ? "btn-primary" : "btn-danger"}" onclick="togglePrivacy('${d.key}', ${!val})">
            ${val ? "ACTIU (Pausar)" : "PAUSAT (Activar)"}
          </button>
        </div>`;
    })
    .join("");

  document.getElementById("tablet-audit").innerHTML = renderAuditRows(appState.auditoria);
}

async function togglePrivacy(modul, actiu) {
  appState = await apiPost("/api/privacy/toggle", { modul, actiu });
  renderAll();
  showToast(`Privacitat actualitzada: ${modul} -> ${actiu ? "ACTIU" : "PAUSAT"}`);
}

function renderAuditRows(rows) {
  return rows
    .map((a) => `<div class="audit-row"><strong>${a.data_legacy} ${a.hora}</strong> · ${a.actor} — ${a.accio}</div>`)
    .join("");
}

async function loadFamilyView() {
  const data = await apiGet("/api/family/view");
  const banner = document.getElementById("family-status-banner");
  const grid = document.getElementById("family-metrics-grid");

  if (!data.autoritzat) {
    banner.innerHTML = `<div class="alert-card"><strong>Accés bloquejat (RGPD):</strong> ${data.motiu}</div>`;
    grid.innerHTML = "";
  } else {
    banner.innerHTML = `<div class="info-banner">Seguiment de <strong>${data.usuari_nom}</strong> · Perfil: <strong>${data.perfil_medic_estat}</strong> · Consulta auditada correctament.</div>`;
    const cards = [];
    for (const [nom, m] of Object.entries(data.dades)) {
      if (!m) continue;
      cards.push(`
        <div class="metric-card">
          <div><strong>${nom}</strong></div>
          <div class="metric-val">${m.valors.join(", ")} ${m.unitats}</div>
          <div class="muted">${m.data_legacy} · ${m.hora}</div>
        </div>`);
    }
    for (const pausedName of data.pausats) {
      cards.push(`
        <div class="metric-card paused">
          <div><strong>${pausedName}</strong></div>
          <div class="metric-val" style="color:#991b1b; font-size:1.1rem;">🔒 Pausat per privacitat</div>
          <div class="muted">L'usuari ha desactivat temporalment aquesta dada.</div>
        </div>`);
    }
    grid.innerHTML = cards.join("");
  }
  document.getElementById("family-audit").innerHTML = renderAuditRows(data.auditoria || []);
}

async function quickFamilyMessage() {
  await apiPost("/api/messages", {
    destinatari: "Antonio Garcia",
    autor: "Antonio Garcia (Fill)",
    tipus: "text",
    contingut: "Hola mama! Acabo de mirar els teus passos i estàs feta una campiona!",
  });
  showToast("Missatge d'ànim enviat al xat de la Maria!");
}

function assistMedicalRegisterAsFamily() {
  switchRole("tablet");
  openTabletSub("register");
  showToast("Mode assistència familiar (herència Familiar → Persona gran): ajudant la Maria en el Registre Mèdic (CU-01).");
}

function renderDoctor() {
  const alertsEl = document.getElementById("doctor-alerts");
  if (!appState.alertes.length) {
    alertsEl.innerHTML = `<div class="muted">Cap alerta disparada encara. Prem un botó del simulador IoT!</div>`;
  } else {
    alertsEl.innerHTML = appState.alertes
      .map((a) => {
        const extra =
          a.tipus === "Serveis d'Urgència"
            ? `Ambulància: ${a.detall.necessita_ambulancia ? "SÍ" : "NO"} · HC: <strong>${a.detall.codi_historia_clinica}</strong>`
            : a.tipus === "Personal Mèdic"
            ? `Clau 24h: <code>${a.detall.clau_acces_temporal}</code> · ${a.detall.missatge_descriptiu}`
            : `${a.detall.missatge_instruccions}`;
        return `
          <div class="alert-card ${a.nivell_risc}">
            <strong>[${a.id_alerta}] ${a.tipus} — Risc ${a.nivell_risc.toUpperCase()}</strong> (Tel: ${a.telefon_contacte})<br/>
            ${extra}
          </div>`;
      })
      .join("");
  }

  document.getElementById("doctor-meds-editor").innerHTML = appState.medicaments
    .map(
      (m) => `
      <div class="toggle-row" style="margin-bottom:6px;">
        <div><strong>${m.nom}</strong> (${m.hora}) — ${m.dosi}</div>
        <button class="btn-secondary" onclick="editMedPrompt(${m.id_med}, '${m.dosi}', '${m.hora}')">Ajustar Posologia (CU-10)</button>
      </div>`
    )
    .join("");

  document.getElementById("doctor-visits").innerHTML = appState.visites
    .map(
      (v) => `
      <div class="audit-row">
        <strong>${v.data_legacy}</strong> · ${v.nom_sanitari} (${v.hospital})<br/>
        ${v.tipus_visita} [<em>${v.modalitat}</em>] — Prescripció: ${v.prescripcio || "Cap"}
      </div>`
    )
    .join("");
}

async function editMedPrompt(idMed, curDosi, curHora) {
  const newDosi = prompt("Nova posologia (CU-10):", curDosi);
  if (!newDosi) return;
  const newHora = prompt("Nova hora del recordatori (HH:MM):", curHora) || curHora;
  appState = await apiPost("/api/medication/edit", { id_med: idMed, dosi: newDosi, hora: newHora });
  renderAll();
  showToast("Posologia actualitzada i notificació de recordatori sincronitzada!");
}

async function updateThreshold() {
  try {
    appState = await apiPost("/api/thresholds", {
      constant_nom: document.getElementById("th-const").value,
      minim: parseFloat(document.getElementById("th-min").value),
      maxim: parseFloat(document.getElementById("th-max").value),
    });
    renderAll();
    showToast("Llindar actualitzat correctament (CU-11)!");
  } catch (e) {
    showToast("Restricció P9: " + e.message);
  }
}

async function simulateIoT(constantNom, valor) {
  try {
    const res = await apiPost("/api/iot/measure", { constant_nom: constantNom, valor });
    appState = res.estat;
    renderAll();
    const n = res.alertes_generades.length;
    showToast(
      n > 0
        ? `Lectura ${valor} enregistrada: ${n} alertes generades via Observer + Factory!`
        : `Lectura normal (${valor}) enregistrada sense alertes.`
    );
  } catch (e) {
    showToast("Error: " + e.message);
  }
}

function simulateCustomIoT() {
  simulateIoT(document.getElementById("sim-const").value, parseFloat(document.getElementById("sim-val").value));
}

async function submitVisit() {
  try {
    appState = await apiPost("/api/visits", {
      nom_sanitari: "Dr. Pascual Peña",
      rol_sanitari: "PersonalMedic",
      hospital: "Hospital Clínic de Barcelona",
      data_iso: document.getElementById("v-data").value,
      tipus_visita: document.getElementById("v-tipus").value,
      modalitat: document.getElementById("v-mod").value,
      prescripcio: document.getElementById("v-presc").value,
    });
    renderAll();
    showToast("Visita desada amb format Data legacy (Adapter)!");
  } catch (e) {
    showToast("Error: " + e.message);
  }
}

async function loadCFOAnalytics() {
  const d = await apiGet("/api/analytics");
  const t = d.totals;
  document.getElementById("cfo-kpis").innerHTML = `
    <div class="metric-card"><div><strong>Mesures IoT Preses</strong></div><div class="metric-val">${t.mesures_iot}</div></div>
    <div class="metric-card"><div><strong>Alertes Disparades</strong></div><div class="metric-val">${t.alertes_disparades}</div></div>
    <div class="metric-card"><div><strong>Missatges Socials</strong></div><div class="metric-val">${t.missatges_enviats}</div></div>
    <div class="metric-card"><div><strong>Visites + Auditoria</strong></div><div class="metric-val">${t.visites_sanitaries} / ${t.registres_auditoria}</div></div>
  `;

  document.getElementById("cfo-roles").innerHTML = d.us_per_rol
    .map(
      (r) => `
      <div class="item-card">
        <div><strong>${r.rol}</strong><div class="muted">${r.sessions_setmanals} sessions/setmana · ${r.minuts_mitjans} min/sessió</div></div>
        <span class="status-pill">${r.sessions_setmanals * r.minuts_mitjans} min/set</span>
      </div>`
    )
    .join("");

  const maxI = Math.max(...d.funcionalitats_mes_usades.map((f) => f.interaccions), 1);
  document.getElementById("cfo-features").innerHTML = d.funcionalitats_mes_usades
    .map(
      (f) => `
      <div class="panel" style="padding:10px;">
        <div style="display:flex; justify-content:space-between;"><strong>${f.nom}</strong><span>${f.interaccions} usos</span></div>
        <div class="bar-wrap"><div class="bar-fill" style="width:${Math.round((f.interaccions / maxI) * 100)}%"></div></div>
      </div>`
    )
    .join("");

  const s = d.sostenibilitat_ong;
  document.getElementById("cfo-finance").innerHTML = `
    <strong>Model de Viabilitat CarePulse / SeniorLife:</strong><br/>
    • ${s.mvp_subvencio_ue}<br/>
    • ${s.anuncis_interfície_gent_gran}<br/>
    • ${s.model_recurrent}
  `;
}

async function triggerSOS() {
  await simulateIoT("Freqüència cardíaca", 142);
  showToast("Avís SOS enviat al metge, al familiar i a emergències (112)!");
}

window.addEventListener("DOMContentLoaded", refreshOverview);
