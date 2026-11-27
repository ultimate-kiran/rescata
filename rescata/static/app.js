"use strict";

const COLORES = {
  "Coordinador": "#5d6a63", "Recepción": "#2f6fb0", "Inocuidad": "#b23a48", "Emparejamiento": "#1f5f3f",
  "Logística": "#8a5a00", "Comunicación": "#6b4bb8", "Impacto": "#e2552d",
};
const EJEMPLOS = [
  "Hola, soy Panadería La Espiga en Chapultepec. Tengo 15 kg de pan dulce que vence hoy en la noche y 8 kg de bolillo para mañana.",
  "Buenas tardes, somos el Restaurante Mar y Tierra de Providencia. Nos sobraron 4 charolas de arroz con pollo de la comida (aguantan unas 5 horas) y 6 litros de leche que caducan en 3 días.",
  "Somos Frutería Don Chuy en el Abastos: 520 kg de jitomate, 160 kg de plátano maduro y 2 kg de fresas que ya vencieron.",
];

const $ = (s) => document.querySelector(s);
const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = (n) => Number(n || 0).toLocaleString("es-MX", { maximumFractionDigits: 1 });
let estado = null;

// ------------------------------------------------------------------ mapa
let mapa = null, capa = null;
function iniciarMapa() {
  if (!window.L) { $("#mapa").textContent = "Mapa no disponible sin conexión."; return; }
  mapa = L.map("mapa", { scrollWheelZoom: false }).setView([20.66, -103.35], 11);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 18, attribution: "&copy; OpenStreetMap",
  }).addTo(mapa);
  capa = L.layerGroup().addTo(mapa);
}
const punto = (coords, color, texto, r = 8) =>
  L.circleMarker(coords, { radius: r, color: "#fff", weight: 2, fillColor: color, fillOpacity: 1 }).bindTooltip(texto);

function dibujarMapa(donacion) {
  if (!mapa) return;
  capa.clearLayers();
  const css = getComputedStyle(document.documentElement);
  const verde = css.getPropertyValue("--verde").trim(), tomate = "#e2552d", azul = "#2f6fb0";
  estado.receptores.forEach((r) => punto(r.coords, verde, `${r.nombre} · ${r.capacidad_restante_kg} kg libres`).addTo(capa));
  estado.voluntarios.forEach((v) => punto(v.coords, azul, `${v.nombre} · ${v.vehiculo}`, 6).addTo(capa));
  if (!donacion) return;
  punto(donacion.coords, tomate, `${donacion.donante}`, 11).addTo(capa).openTooltip();
  const limites = [donacion.coords];
  donacion.asignaciones.forEach((a) => {
    if (a.ruta?.length) {
      L.polyline(a.ruta, { color: tomate, weight: 4, opacity: .85, dashArray: "8 6" }).addTo(capa);
      limites.push(...a.ruta);
    }
  });
  mapa.fitBounds(limites, { padding: [50, 50], maxZoom: 13 });
}

// ------------------------------------------------------------- resúmenes
function resumirPaso(ev) {
  const s = ev.salida || {};
  if (ev.error) return `⚠️ ${ev.error} — el agente corrige y reintenta.`;
  switch (ev.herramienta) {
    case "registrar_donacion": {
      const items = ev.entrada.items.map((i) => `${fmt(i.cantidad_kg)} kg de ${i.nombre} (${i.horas_para_caducar} h)`).join(", ");
      return `Entendí: <b>${esc(ev.entrada.donante)}</b> en ${esc(s.zona_detectada)} dona ${esc(items)}.`;
    }
    case "verificar_inocuidad":
      return s.alimentos.map((a) => `${a.apto ? "✅" : "❌"} ${esc(a.nombre)}: ${esc(a.motivo)}`).join("<br>");
    case "buscar_receptores":
      return s.candidatos.length
        ? "Candidatos: " + s.candidatos.map((c) => `${esc(c.nombre)} (${c.puntaje} pts, ${c.distancia_km} km${c.tiene_refrigeracion ? ", ❄️" : ""})`).join(" · ")
        : esc(s.aviso);
    case "asignar_receptores":
      return s.asignaciones.map((a) => `→ <b>${esc(a.receptor)}</b>: ${fmt(a.kg)} kg`).join("<br>") + (ev.entrada.justificacion ? `<br><i>${esc(ev.entrada.justificacion)}</i>` : "");
    case "programar_recoleccion":
      return s.rutas.map((r) => r.voluntario
        ? `🚚 ${esc(r.voluntario)} (${esc(r.vehiculo)}) → ${esc(r.receptor)}: ${r.distancia_km} km, ~${r.eta_min} min ${r.estado === "a_tiempo" ? "✅ a tiempo" : "⚠️ riesgo"}`
        : `⚠️ ${esc(r.receptor)}: ${esc(r.aviso)}`).join("<br>");
    case "enviar_notificaciones":
      return `📲 ${s.enviados} mensajes enviados.<br><i>“${esc(ev.entrada.mensaje_donante)}”</i>`;
    case "calcular_impacto":
      return `🌱 ${fmt(s.kg_rescatados)} kg · ~${s.comidas_estimadas} comidas · ${fmt(s.co2e_evitado_kg)} kg CO₂e · ${s.personas_alcanzadas} personas en los receptores`;
    default: return "";
  }
}

function agregarPaso(ev) {
  const li = document.createElement("li");
  li.className = "paso" + (ev.error ? " error" : "");
  li.innerHTML = `<div class="cab"><span class="chip" style="background:${COLORES[ev.agente] || "#555"}">Agente ${esc(ev.agente)}</span><code>${esc(ev.herramienta)}()</code></div>
    <p>${resumirPaso(ev)}</p>
    <details><summary>Ver datos</summary><pre>${esc(JSON.stringify({ entrada: ev.entrada, salida: ev.salida ?? ev.error }, null, 2))}</pre></details>`;
  $("#pasos").appendChild(li);
  li.scrollIntoView({ block: "nearest", behavior: "smooth" });
}

// ----------------------------------------------------------------- envío
async function enviar(e) {
  e.preventDefault();
  const mensaje = $("#mensaje").value.trim();
  if (!mensaje) return;
  $("#enviar").disabled = true;
  $("#enviar").textContent = "Los agentes están trabajando…";
  $("#pasos").innerHTML = "";
  $("#resumen").hidden = true;
  const pensando = document.createElement("li");
  pensando.className = "pensando";
  pensando.textContent = "El Coordinador está analizando el mensaje…";
  try {
    const resp = await fetch("/api/donaciones", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ mensaje }),
    });
    if (!resp.ok) throw new Error(`Error ${resp.status}`);
    const lector = resp.body.getReader();
    const dec = new TextDecoder();
    let buf = "";
    for (;;) {
      const { value, done } = await lector.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let i;
      while ((i = buf.indexOf("\n")) >= 0) {
        const linea = buf.slice(0, i); buf = buf.slice(i + 1);
        if (linea.trim()) await manejar(JSON.parse(linea), pensando);
      }
    }
  } catch (err) {
    mostrarResumen(`No se pudo procesar: ${err.message}`);
  } finally {
    pensando.remove();
    $("#enviar").disabled = false;
    $("#enviar").textContent = "Enviar a los agentes";
  }
}

const pausa = (ms) => new Promise((r) => setTimeout(r, ms));
async function manejar(ev, pensando) {
  if (ev.tipo === "pensando") $("#pasos").appendChild(pensando);
  else if (ev.tipo === "paso") { pensando.remove(); agregarPaso(ev); if (estado?.motor === "local") await pausa(450); }
  else if (ev.tipo === "error") mostrarResumen("⚠️ " + ev.mensaje);
  else if (ev.tipo === "fin") {
    mostrarResumen(ev.resumen);
    await cargar();
    dibujarMapa(ev.donacion);
  }
}
function mostrarResumen(t) { $("#resumen").hidden = false; $("#resumen").textContent = t; }

// ------------------------------------------------------------- pestañas
function pintarEntregas() {
  const ds = estado.donaciones;
  if (!ds.length) { $("#tab-entregas").innerHTML = `<p class="vacio-tabla">Aún no hay donaciones. Prueba un ejemplo arriba.</p>`; return; }
  const rec = Object.fromEntries(estado.receptores.map((r) => [r.id, r.nombre]));
  const vol = Object.fromEntries(estado.voluntarios.map((v) => [v.id, v.nombre]));
  let filas = "";
  ds.forEach((d) => {
    if (!d.asignaciones.length) {
      filas += `<tr><td>${d.id}</td><td>${esc(d.donante)}</td><td colspan="4">Sin asignación (${esc(d.estado)})</td></tr>`;
    }
    d.asignaciones.forEach((a) => {
      filas += `<tr><td>${d.id}</td><td>${esc(d.donante)}</td><td>${esc(rec[a.receptor_id])}</td>
        <td>${a.items.map((i) => `${fmt(i.cantidad_kg)} kg ${esc(i.nombre)}`).join("<br>")}</td>
        <td>${esc(vol[a.voluntario_id] || "—")}${a.eta_min ? ` · ~${a.eta_min} min` : ""}</td>
        <td>${a.entregada ? `<span class="ok">Entregada ✓</span>` : `<button class="btn-mini" data-d="${d.id}" data-r="${a.receptor_id}">Confirmar entrega</button>`}</td></tr>`;
    });
  });
  $("#tab-entregas").innerHTML = `<table><thead><tr><th>ID</th><th>Donante</th><th>Receptor</th><th>Alimentos</th><th>Voluntario</th><th>Estado</th></tr></thead><tbody>${filas}</tbody></table>`;
}

function pintarReceptores() {
  const cats = estado.categorias;
  const cab = Object.values(cats).map((c) => `<th>${esc(c)}</th>`).join("");
  const filas = estado.receptores.map((r) => `<tr><td><b>${esc(r.nombre)}</b><br><small>${esc(r.poblacion)} · ${esc(r.zona)}${r.tiene_refrigeracion ? " · ❄️" : ""}</small></td>
    <td>${fmt(r.capacidad_restante_kg)} / <input type="number" min="0" max="5000" value="${r.capacidad_kg_dia}" data-cap="${r.id}" style="width:64px"> kg</td>
    ${Object.keys(cats).map((c) => `<td><input type="range" min="0" max="1" step="0.1" value="${r.necesidades[c]}" data-r="${r.id}" data-c="${c}" aria-label="Necesidad de ${esc(cats[c])} en ${esc(r.nombre)}"> <small>${Math.round(r.necesidades[c] * 100)}%</small></td>`).join("")}</tr>`).join("");
  $("#tab-receptores").innerHTML = `<p class="ayuda">Cada receptor indica qué necesita hoy; el Agente de Emparejamiento lo usa en tiempo real.</p>
    <table><thead><tr><th>Receptor</th><th>Capacidad libre / diaria</th>${cab}</tr></thead><tbody>${filas}</tbody></table>`;
}

function pintarNotifs() {
  const ns = estado.notificaciones;
  $("#tab-notifs").innerHTML = ns.length
    ? `<table><thead><tr><th>Donación</th><th>Para</th><th>Rol</th><th>Mensaje</th></tr></thead><tbody>${ns.map((n) => `<tr><td>${n.donacion_id}</td><td>${esc(n.para)}</td><td>${esc(n.rol)}</td><td>${esc(n.mensaje)}</td></tr>`).join("")}</tbody></table>`
    : `<p class="vacio-tabla">Sin mensajes todavía.</p>`;
}

async function cargar() {
  estado = await (await fetch("/api/estado")).json();
  const m = $("#motor");
  m.textContent = { claude: "Motor: Claude (IA)", openai: "Motor: OpenAI (IA)" }[estado.motor] || "Motor: reglas locales";
  m.className = "motor " + estado.motor;
  const i = estado.impacto;
  $("#k-kg").textContent = fmt(i.kg_programados);
  $("#k-comidas").textContent = fmt(i.comidas);
  $("#k-co2").textContent = fmt(i.co2e_evitado_kg);
  $("#k-rec").textContent = i.receptores_beneficiados;
  $("#k-ent").textContent = fmt(i.kg_entregados);
  pintarEntregas(); pintarReceptores(); pintarNotifs();
}

// -------------------------------------------------------------- eventos
document.addEventListener("click", async (e) => {
  const t = e.target;
  if (t.matches(".btn-mini[data-d]")) {
    t.disabled = true;
    await fetch(`/api/donaciones/${t.dataset.d}/entregas/${t.dataset.r}`, { method: "POST" });
    await cargar();
  } else if (t.matches(".tabs button")) {
    document.querySelectorAll(".tabs button").forEach((b) => b.setAttribute("aria-selected", b === t));
    document.querySelectorAll(".tab").forEach((p) => { p.hidden = p.id !== "tab-" + t.dataset.tab; });
  }
});
document.addEventListener("change", async (e) => {
  const t = e.target;
  if (t.matches("input[type=range][data-r]")) {
    await fetch(`/api/receptores/${t.dataset.r}`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ necesidades: { [t.dataset.c]: Number(t.value) } }) });
    await cargar();
  } else if (t.matches("input[data-cap]")) {
    await fetch(`/api/receptores/${t.dataset.cap}`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ capacidad_kg_dia: Number(t.value) }) });
    await cargar();
  }
});
$("#form").addEventListener("submit", enviar);
$("#reiniciar").addEventListener("click", async () => {
  await fetch("/api/reiniciar", { method: "POST" });
  $("#pasos").innerHTML = `<li class="vacio">Demo reiniciada.</li>`; $("#resumen").hidden = true;
  await cargar(); dibujarMapa(null);
});
EJEMPLOS.forEach((t, i) => {
  const b = document.createElement("button");
  b.type = "button"; b.textContent = ["🥖 Panadería", "🍲 Restaurante", "🍅 Frutería (incluye producto vencido)"][i];
  b.title = t;
  b.addEventListener("click", () => { $("#mensaje").value = t; $("#mensaje").focus(); });
  $("#ejemplos").appendChild(b);
});

iniciarMapa();
cargar().then(() => dibujarMapa(null));
