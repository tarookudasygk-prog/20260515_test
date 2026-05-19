// 1 AU in lunar distances (LD). 1 AU ≈ 149,597,870.7 km; 1 LD ≈ 384,400 km.
const AU_IN_LD = 389.17;

const els = {
  days: document.getElementById("days"),
  distMax: document.getElementById("distMax"),
  phaOnly: document.getElementById("phaOnly"),
  reload: document.getElementById("reload"),
  status: document.getElementById("status"),
  tbody: document.querySelector("#cad-table tbody"),
  sbdbForm: document.getElementById("sbdb-form"),
  sbdbQ: document.getElementById("sbdb-q"),
  sbdbOut: document.getElementById("sbdb-out"),
};

function setStatus(msg, isError = false) {
  els.status.textContent = msg;
  els.status.classList.toggle("error", !!isError);
}

function fmtNum(x, digits = 2) {
  const n = Number(x);
  if (!isFinite(n)) return "—";
  return n.toLocaleString(undefined, {
    maximumFractionDigits: digits,
    minimumFractionDigits: digits,
  });
}

function parseRow(fields, row) {
  const obj = {};
  fields.forEach((f, i) => {
    obj[f] = row[i];
  });
  return obj;
}

async function loadCAD() {
  const days = els.days.value;
  const distMax = els.distMax.value;
  const phaOnly = els.phaOnly.checked;

  const params = new URLSearchParams({
    "date-min": "now",
    "date-max": `+${days}`,
    "dist-max": distMax,
    sort: "date",
    limit: "100",
    fullname: "true",
  });
  if (phaOnly) params.set("pha", "true");

  setStatus("読み込み中…");
  els.tbody.innerHTML = "";

  try {
    const r = await fetch(`/api/cad?${params.toString()}`);
    if (!r.ok) {
      const text = await r.text();
      throw new Error(`HTTP ${r.status}: ${text.slice(0, 200)}`);
    }
    const data = await r.json();
    renderCAD(data);
  } catch (err) {
    setStatus(`エラー: ${err.message || err}`, true);
  }
}

function renderCAD(data) {
  const fields = data.fields || [];
  const rows = data.data || [];

  if (!rows.length) {
    setStatus("条件に一致する接近イベントは見つかりませんでした。");
    return;
  }
  setStatus(`${rows.length} 件のイベント (出典: ${data.signature?.source || "JPL SSD"})`);

  const idx = {
    des: fields.indexOf("des"),
    fullname: fields.indexOf("fullname"),
    cd: fields.indexOf("cd"),
    dist: fields.indexOf("dist"),
    distMin: fields.indexOf("dist_min"),
    v_rel: fields.indexOf("v_rel"),
    h: fields.indexOf("h"),
    pha: fields.indexOf("pha") >= 0 ? fields.indexOf("pha") : -1,
  };

  const frag = document.createDocumentFragment();
  for (const row of rows) {
    const tr = document.createElement("tr");
    const name = (idx.fullname >= 0 && row[idx.fullname]) || row[idx.des];
    const des = row[idx.des];
    const distAU = Number(row[idx.dist]);
    const distLD = isFinite(distAU) ? distAU * AU_IN_LD : NaN;
    const vrel = Number(row[idx.v_rel]);
    const h = Number(row[idx.h]);
    const isPHA = idx.pha >= 0 && String(row[idx.pha]).toUpperCase() === "Y";
    if (isPHA) tr.classList.add("pha");

    const sbdbLink = `https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=${encodeURIComponent(
      des,
    )}`;

    tr.innerHTML = `
      <td>${escapeHTML(String(name).trim())}</td>
      <td>${escapeHTML(row[idx.cd])}</td>
      <td>${fmtNum(distLD, 2)}</td>
      <td>${fmtNum(vrel, 2)}</td>
      <td>${isFinite(h) ? fmtNum(h, 1) : "—"}</td>
      <td><a href="${sbdbLink}" target="_blank" rel="noopener">詳細 ↗</a></td>
    `;
    frag.appendChild(tr);
  }
  els.tbody.appendChild(frag);
}

function escapeHTML(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[c]);
}

els.reload.addEventListener("click", loadCAD);
els.days.addEventListener("change", loadCAD);
els.distMax.addEventListener("change", loadCAD);
els.phaOnly.addEventListener("change", loadCAD);

els.sbdbForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const q = els.sbdbQ.value.trim();
  if (!q) return;
  els.sbdbOut.hidden = false;
  els.sbdbOut.textContent = "検索中…";
  try {
    const r = await fetch(`/api/sbdb?sstr=${encodeURIComponent(q)}`);
    const data = await r.json();
    els.sbdbOut.textContent = JSON.stringify(data, null, 2);
  } catch (err) {
    els.sbdbOut.textContent = `エラー: ${err.message || err}`;
  }
});

loadCAD();
