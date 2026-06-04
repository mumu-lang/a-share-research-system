let DATA_PACK = null;
let DATA_SOURCE = "";

const fmt = (x, d = 2) => (x === null || x === undefined || Number.isNaN(Number(x))) ? "-" : Number(x).toFixed(d);
const pct = x => (x === null || x === undefined || Number.isNaN(Number(x))) ? "-" : (Number(x) * 100).toFixed(1) + "%";
const esc = x => String(x ?? "-").replace(/[&<>"']/g, s => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;", "'": "&#39;" }[s]));

async function tryFetchJson(url) {
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) throw new Error(res.statusText);
  return await res.json();
}

async function loadPack() {
  const errors = [];
  DATA_PACK = null;
  if (location.protocol === "http:" || location.protocol === "https:") {
    try {
      DATA_PACK = await tryFetchJson("/api/data-pack");
      DATA_SOURCE = "本地后台";
    } catch (e) {
      errors.push("后台接口：" + e.message);
    }
    if (!DATA_PACK) {
      try {
        DATA_PACK = await tryFetchJson("data/latest_data_pack.json?ts=" + Date.now());
        DATA_SOURCE = "静态JSON";
      } catch (e) {
        errors.push("静态JSON：" + e.message);
      }
    }
  }
  if (!DATA_PACK && window.__A_SHARE_DATA_PACK__) {
    DATA_PACK = window.__A_SHARE_DATA_PACK__;
    DATA_SOURCE = "内嵌数据";
  }
  if (!DATA_PACK) {
    alert("没有读取到数据包。请双击 Start_macOS.command 启动，或重新生成 data/latest_data_pack.json。\n\n" + errors.join("\n"));
    return;
  }
  renderAll();
}

function rows() {
  return DATA_PACK?.predictions?.length ? DATA_PACK.predictions : (DATA_PACK?.scores || []);
}

function renderAll() {
  if (!DATA_PACK) return;
  renderKpis();
  renderTable();
  renderStockSelect();
  renderDiagnosis();
  renderBacktest();
  renderModelReport();
  renderAudit();
  drawBars();
  drawEquity();
}

function renderKpis() {
  const s = rows();
  const p = DATA_PACK.daily_prices || [];
  const top = s[0] || {};
  const model = DATA_PACK.prediction_model || {};
  const validation = model.metrics?.validation || {};
  const cards = [
    ["股票数量", DATA_PACK.stocks?.length || 0],
    ["日线记录", p.length],
    ["Top预测分", top.name ? `${top.name} ${fmt(top.prediction_score ?? top.opportunity_score)}` : "-"],
    ["训练样本", model.train_rows ?? "-"],
    ["验证胜率", validation.accuracy !== undefined ? pct(validation.accuracy) : "-"],
    ["数据来源", DATA_SOURCE || "-"],
  ];
  document.getElementById("kpis").innerHTML = cards.map(x => `<div class="card"><div class="label">${esc(x[0])}</div><div class="value">${esc(x[1])}</div></div>`).join("");
}

function filteredRows() {
  const q = (document.getElementById("search").value || "").trim().toLowerCase();
  let data = rows();
  if (q) data = data.filter(r => [r.code, r.name, r.industry, r.status, r.model_action, r.risk_level].join(" ").toLowerCase().includes(q));
  return data;
}

function renderTable() {
  const data = filteredRows();
  const cols = ["prediction_rank", "code", "name", "industry", "prediction_score", "ml_probability", "rule_opportunity_score", "risk_level", "model_action", "status", "risk_penalty"];
  const names = {
    prediction_rank: "预测排名",
    code: "代码",
    name: "名称",
    industry: "行业",
    prediction_score: "预测分",
    ml_probability: "跑赢概率",
    rule_opportunity_score: "规则机会分",
    risk_level: "风险",
    model_action: "模型动作",
    status: "规则状态",
    risk_penalty: "风险惩罚",
  };
  let html = "<thead><tr>" + cols.map(c => `<th>${names[c]}</th>`).join("") + "</tr></thead><tbody>";
  html += data.map(r => `<tr>${cols.map(c => cell(c, r[c])).join("")}</tr>`).join("");
  html += "</tbody>";
  document.getElementById("score-table").innerHTML = html;
}

function badgeClass(kind, value) {
  const text = String(value || "");
  if (kind === "risk") return `risk-${text}`;
  if (kind === "action") {
    if (text.includes("重点")) return "action-strong";
    if (text.includes("观察")) return "action-watch";
    if (text.includes("风险")) return "action-risk";
    if (text.includes("不足")) return "action-missing";
    return "action-avoid";
  }
  if (text.includes("重点")) return "status-strong";
  if (text.includes("回调")) return "status-wait";
  if (text.includes("观察")) return "status-watch";
  return "status-low";
}

function cell(c, v) {
  if (c === "risk_level") return `<td><span class="badge ${badgeClass("risk", v)}">${esc(v)}</span></td>`;
  if (c === "model_action") return `<td><span class="badge ${badgeClass("action", v)}">${esc(v)}</span></td>`;
  if (c === "status") return `<td><span class="badge ${badgeClass("status", v)}">${esc(v)}</span></td>`;
  if (["prediction_score", "ml_probability", "rule_opportunity_score", "risk_penalty"].includes(c)) return `<td>${fmt(v)}</td>`;
  return `<td>${esc(v)}</td>`;
}

function renderStockSelect() {
  const sel = document.getElementById("stock-select");
  sel.innerHTML = rows().map(r => `<option value="${esc(r.code)}">${esc(r.code)} ${esc(r.name)}</option>`).join("");
}

function renderDiagnosis() {
  const code = document.getElementById("stock-select").value || rows()[0]?.code;
  const r = rows().find(x => x.code === code) || rows()[0];
  if (!r) {
    document.getElementById("diagnosis").innerHTML = "暂无数据";
    return;
  }
  const items = [
    ["预测排名", r.prediction_rank],
    ["预测分", fmt(r.prediction_score)],
    ["跑赢概率", fmt(r.ml_probability) + "%"],
    ["规则机会分", fmt(r.rule_opportunity_score ?? r.opportunity_score)],
    ["综合分", fmt(r.comprehensive_score)],
    ["财务兑现分", fmt(r.financial_score)],
    ["产业逻辑分", fmt(r.base_logic_score)],
    ["技术趋势分", fmt(r.technical_score)],
    ["风险等级", r.risk_level],
    ["风险惩罚", fmt(r.risk_penalty)],
    ["模型动作", r.model_action],
  ];
  document.getElementById("diagnosis").innerHTML = `<h3>${esc(r.code)} ${esc(r.name)}</h3>` + items.map(i => `<div class="diag-row"><span>${esc(i[0])}</span><b>${esc(i[1])}</b></div>`).join("");
}

function renderBacktest() {
  const pred = DATA_PACK.prediction_backtests?.[0];
  const rule = DATA_PACK.backtests?.[0];
  const line = (label, bt) => {
    if (!bt) return `<p>${label}：暂无数据</p>`;
    const m = bt.metrics || {};
    return `<p>${label}：累计收益 <b>${pct(m.total_return)}</b>　年化 <b>${pct(m.annualized_return)}</b>　最大回撤 <b>${pct(m.max_drawdown)}</b>　胜率 <b>${pct(m.win_rate)}</b>　月份数 <b>${m.months || 0}</b></p>`;
  };
  document.getElementById("backtest").innerHTML = line("预测模型回测", pred) + line("原规则回测", rule);
}

function renderModelReport() {
  const model = DATA_PACK.prediction_model || {};
  const val = model.metrics?.validation || model.metrics || {};
  const train = model.metrics?.train || {};
  const target = DATA_PACK.meta?.prediction_target || model.target || "-";
  document.getElementById("model-report").innerHTML = [
    ["模型类型", model.model_type || "-"],
    ["预测目标", target],
    ["训练样本", model.train_rows ?? "-"],
    ["验证样本", model.validation_rows ?? "-"],
    ["训练胜率", train.accuracy !== undefined ? pct(train.accuracy) : "-"],
    ["验证胜率", val.accuracy !== undefined ? pct(val.accuracy) : "-"],
    ["验证Top20超额", val.top20_excess_forward_return !== undefined ? pct(val.top20_excess_forward_return) : "-"],
  ].map(i => `<div class="diag-row"><span>${esc(i[0])}</span><b>${esc(i[1])}</b></div>`).join("");
}

function renderAudit() {
  const data = rows();
  const lowQ = data.filter(r => (r.data_quality || 0) < 70).length;
  const highRisk = data.filter(r => r.risk_level === "高").length;
  const missing = data.filter(r => r.model_action === "数据不足").length;
  const meta = DATA_PACK.meta || {};
  const model = DATA_PACK.prediction_model || {};
  document.getElementById("audit").innerHTML = `<p>更新时间：${esc(meta.update_time)}；预测基准日：${esc(meta.prediction_asof_date)}；复权口径：${esc(meta.adjust)}；数据模式：${esc(meta.mode)}。</p><p>数据质量不足：${lowQ} 只；高风险：${highRisk} 只；预测数据不足：${missing} 只。</p><p class="warn">${model.is_fallback ? "当前训练样本不足，系统使用规则兜底概率。" : "模型使用历史月末可见数据训练，验证结果仅用于复盘，不代表未来收益保证。"}</p>`;
}

function drawBars() {
  const canvas = document.getElementById("bar-chart");
  const ctx = canvas.getContext("2d");
  const data = rows().slice(0, 8);
  const ratio = window.devicePixelRatio || 1;
  canvas.width = canvas.clientWidth * ratio;
  canvas.height = 260 * ratio;
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.scale(ratio, ratio);
  const cw = canvas.clientWidth;
  ctx.font = "12px sans-serif";
  ctx.fillStyle = "#334155";
  data.forEach((r, i) => {
    const y = 24 + i * 28;
    const score = Number(r.prediction_score ?? r.opportunity_score ?? 0);
    const bw = score / 100 * Math.max(60, cw - 160);
    ctx.fillText(`${r.name || r.code}`, 10, y + 12);
    ctx.fillStyle = "#0f766e";
    ctx.fillRect(118, y, bw, 14);
    ctx.fillStyle = "#334155";
    ctx.fillText(fmt(score), 126 + bw, y + 12);
  });
}

function drawEquity() {
  const canvas = document.getElementById("equity-chart");
  const ctx = canvas.getContext("2d");
  const data = DATA_PACK.prediction_backtests?.[0]?.monthly || DATA_PACK.backtests?.[0]?.monthly || [];
  const ratio = window.devicePixelRatio || 1;
  canvas.width = canvas.clientWidth * ratio;
  canvas.height = 230 * ratio;
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.scale(ratio, ratio);
  const cw = canvas.clientWidth;
  const ch = 230;
  ctx.font = "12px sans-serif";
  ctx.fillStyle = "#334155";
  if (!data.length) {
    ctx.fillText("暂无回测曲线", 20, 30);
    return;
  }
  const vals = data.map(r => r.equity || 1);
  const min = Math.min(...vals, 1);
  const max = Math.max(...vals, 1);
  ctx.beginPath();
  ctx.strokeStyle = "#0f766e";
  ctx.lineWidth = 2;
  vals.forEach((v, i) => {
    const x = 32 + i * (cw - 64) / Math.max(1, vals.length - 1);
    const y = ch - 32 - (v - min) / (max - min || 1) * (ch - 64);
    if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
  });
  ctx.stroke();
  ctx.fillText(`预测回测净值 ${fmt(vals[vals.length - 1], 2)}`, 34, 24);
}

function download(name, text) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type: "text/plain;charset=utf-8" }));
  a.download = name;
  a.click();
  URL.revokeObjectURL(a.href);
}

async function downloadUrl(url, fallback, filename) {
  if (location.protocol === "http:" || location.protocol === "https:") {
    try {
      const res = await fetch(url, { cache: "no-store" });
      if (!res.ok) throw new Error(res.statusText);
      const blob = await res.blob();
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = filename || "";
      a.click();
      URL.revokeObjectURL(a.href);
      return;
    } catch (e) {
      fallback();
      return;
    }
  }
  fallback();
}

function exportCSV() {
  const data = rows();
  if (!data.length) return;
  const cols = Object.keys(data[0]);
  const csv = [cols.join(",")].concat(data.map(r => cols.map(c => JSON.stringify(r[c] ?? "")).join(","))).join("\n");
  download("a_share_predictions.csv", csv);
}

document.getElementById("btn-load").onclick = loadPack;
document.getElementById("btn-export-csv").onclick = () => downloadUrl("/api/export/predictions.csv", exportCSV, "a_share_predictions.csv");
document.getElementById("btn-export-json").onclick = () => DATA_PACK && downloadUrl("/api/export/latest_data_pack.json", () => download("latest_data_pack.json", JSON.stringify(DATA_PACK, null, 2)), "latest_data_pack.json");
document.getElementById("search").oninput = renderTable;
document.getElementById("stock-select").onchange = renderDiagnosis;
document.getElementById("file-json").onchange = e => {
  const f = e.target.files[0];
  if (!f) return;
  const reader = new FileReader();
  reader.onload = () => {
    DATA_PACK = JSON.parse(reader.result);
    renderAll();
  };
  reader.readAsText(f, "utf-8");
};
window.addEventListener("resize", () => {
  if (DATA_PACK) {
    drawBars();
    drawEquity();
  }
});
loadPack();
