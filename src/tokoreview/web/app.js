"use strict";

const el = id => document.getElementById(id);
const phases = {
  running: "Mengambil ulasan", waiting: "Perlu tindakan", done: "Selesai",
  stopping: "Menghentikan", stopped: "Dihentikan", error: "Terhenti"
};
let demo = false;
let page = 1;
let revision = -1;
let requestId = 0;
let timer;
let searchTimer;

function warn(message = "") {
  el("warning").textContent = message;
  el("warning").hidden = !message;
}

async function api(action, payload = {}) {
  const res = await fetch("/api/" + action, {
    method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(payload)
  });
  if (!res.ok) throw new Error((await res.json()).error || "Permintaan gagal.");
  return action === "download" ? res.blob() : res.json();
}

function filters() {
  return {
    demo, page, product: el("product").value, query: el("query").value, rating: el("rating").value
  };
}

function resetFilters() {
  el("product").value = "";
  el("query").value = "";
  el("rating").value = "";
  page = 1;
}

function cell(row, value) {
  const td = row.insertCell();
  td.textContent = value;
  return td;
}

function renderRow(item) {
  const row = el("rows").insertRow();
  cell(row, item.id);
  const product = cell(row, "");
  const title = document.createElement(demo ? "span" : "a");
  title.textContent = item.nama_produk;
  if (!demo && item.url_produk.startsWith("https://www.tokopedia.com/")) {
    title.href = item.url_produk;
    title.target = "_blank";
    title.rel = "noopener noreferrer";
  }
  const shop = document.createElement("small");
  shop.textContent = [item.merek, item.toko].filter(Boolean).join(" · ");
  product.append(title, shop);
  cell(row, item.rating ? "★ " + item.rating : "—");
  const body = cell(row, item.ulasan);
  if (item.catatan && item.catatan !== "tanpa ID situs") {
    const note = document.createElement("small");
    note.textContent = item.catatan;
    body.append(note);
  }
  cell(row, item.tanggal_tampil || "—");
}

async function refresh() {
  const id = ++requestId;
  const current = filters();
  const result = await api("rows", current);
  if (id !== requestId) return;
  el("product").replaceChildren(new Option("Semua produk", ""));
  for (const [url, name] of Object.entries(result.products)) {
    el("product").add(new Option(name, url));
  }
  el("product").value = current.product;
  page = result.page;
  const {total, rows} = result;
  for (const field of ["total", "mean", "short", "repeated"]) {
    el(field).textContent = result[field]?.toLocaleString("id-ID") ?? "—";
  }
  el("rows").replaceChildren();
  rows.forEach(renderRow);
  el("empty").hidden = total > 0;
  const filtered = current.query || current.product || current.rating;
  el("empty-title").textContent = filtered ? "Tidak ada hasil" : "Belum ada ulasan";
  el("empty-text").textContent = filtered ? "Coba ubah kata kunci atau filter." :
    "Tempel link produk di atas atau coba demo dengan data fiktif.";
  el("range").textContent = total ? (page * 10 - 9) + "–" + Math.min(page * 10, total) + " dari " + total + " ulasan" : "0 ulasan";
  el("prev").disabled = page <= 1;
  el("next").disabled = page * 10 >= total;
  el("download").disabled = !total;
  el("tag").hidden = !demo;
  el("demo").textContent = demo ? "Kembali ke data asli" : "Coba demo";
}

function renderState(state) {
  el("status").hidden = state.phase === "idle";
  el("phase").textContent = phases[state.phase] || "";
  el("numbers").textContent = state.count + (state.target ? " / " + state.target : "") +
    " ulasan · " + state.page + " laman · +" + state.added + " baru";
  for (const id of ["run", "demo", "url", "brand", "manual", "all"]) el(id).disabled = state.busy;
  el("target").disabled = state.busy || el("all").checked;
  el("stop").hidden = !state.busy;
  el("stop").disabled = state.phase === "stopping";
  el("message").textContent = state.message;
  el("bar").max = state.target || 1;
  if (state.target || !state.busy) el("bar").value = state.target ? state.count : 1;
  else el("bar").removeAttribute("value");
  el("actions").hidden = !state.waiting;
  el("continue").hidden = !state.preview.length;
  el("preview").replaceChildren();
  for (const row of state.preview) {
    const text = document.createElement("p");
    text.textContent = (row.rating || "—") + " ★   " + row.ulasan;
    el("preview").append(text);
  }
}

async function poll() {
  clearTimeout(timer);
  let interval = 1800;
  try {
    const state = await api("status");
    if (state.busy) interval = 750;
    if (state.version > revision) {
      if (revision === -1 && state.busy) demo = state.demo;
      revision = state.version;
      renderState(state);
      await refresh();
    }
  } catch (err) {
    warn("Dashboard lokal tidak merespons. Periksa terminal P4. " + err.message);
  } finally {
    clearTimeout(timer);
    timer = setTimeout(poll, interval);
  }
}

async function start(simulate) {
  warn();
  el("run").disabled = el("demo").disabled = true;
  try {
    const state = await api("start", {
      demo: simulate, url: el("url").value, brand: el("brand").value,
      target: el("all").checked ? 0 : Number(el("target").value), manual: el("manual").checked
    });
    demo = simulate;
    resetFilters();
    renderState(state);
    revision = -1;
    await poll();
  } catch (err) {
    el("run").disabled = el("demo").disabled = false;
    warn(err.message);
  }
}

el("form").onsubmit = event => { event.preventDefault(); start(false); };
el("demo").onclick = () => {
  if (!demo) return start(true);
  demo = false;
  resetFilters();
  el("status").hidden = true;
  warn();
  refresh().catch(err => warn(err.message));
};
el("help").onclick = () => el("guide").showModal();
el("close").onclick = () => el("guide").close();
el("all").onchange = () => { el("target").disabled = el("all").checked; };
for (const action of ["stop", "continue", "retry", "pick"]) {
  el(action).onclick = async () => {
    try {
      el("actions").hidden = true;
      await api("action", {action});
      await poll();
    } catch (err) { warn(err.message); }
  };
}
function reloadPage(n) {
  page = n;
  refresh().catch(err => warn(err.message));
}
el("query").oninput = () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => reloadPage(1), 250);
};
el("rating").onchange = el("product").onchange = () => reloadPage(1);
el("prev").onclick = () => reloadPage(page - 1);
el("next").onclick = () => reloadPage(page + 1);
el("download").onclick = async () => {
  const kind = el("kind").value;
  const prefix = demo ? "demo-" : "";
  el("download").disabled = true;
  try {
    const blob = await api("download", {...filters(), kind});
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = prefix + (kind === "labels" ? "anotasi.csv" : "ulasan." + kind);
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  } catch (err) { warn(err.message); }
  finally { el("download").disabled = false; }
};
poll();
