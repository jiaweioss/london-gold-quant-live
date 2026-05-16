const state = {
  charts: {}
};

const fmt = {
  price: (value) => value == null ? "--" : Number(value).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }),
  pct: (value) => value == null ? "--" : `${(Number(value) * 100).toFixed(2)}%`,
  num: (value, digits = 2) => value == null ? "--" : Number(value).toFixed(digits),
  cny: (value) => value == null ? "--" : `¥${Number(value).toLocaleString("zh-CN", { maximumFractionDigits: 0 })}`
};

function setText(id, value) {
  const el = document.getElementById(id);
  if (el) el.textContent = value;
}

function setClass(id, value) {
  const el = document.getElementById(id);
  if (!el) return;
  el.classList.remove("positive", "negative", "neutral");
  if (value > 0) el.classList.add("positive");
  else if (value < 0) el.classList.add("negative");
  else el.classList.add("neutral");
}

function actionLabel(action) {
  const labels = {
    BUY: "买入 / 加仓",
    SELL: "卖出 / 降仓",
    REDUCE: "降低仓位",
    HOLD_LONG: "继续持有",
    HOLD_HALF: "半仓观察",
    AVOID: "暂避观望",
    WAIT: "等待确认"
  };
  return labels[action] || action || "--";
}

function confidenceLabel(confidence) {
  const labels = {
    high: "高",
    medium: "中等",
    low: "偏低"
  };
  return labels[confidence] || confidence || "--";
}

function sourceLabel(source) {
  if (!source) return "--";
  if (source.startsWith("TWELVEDATA")) return "Twelve Data 伦敦金现货";
  if (source === "XAUUSD=X") return "Yahoo 伦敦金现货";
  if (source === "GC=F") return "Yahoo 黄金期货代理";
  if (source.startsWith("FRED")) return "FRED 黄金定盘价";
  if (source.startsWith("FREEGOLDAPI")) return "FreeGoldAPI 历史数据";
  return source;
}

function translateMessage(text) {
  if (!text) return "";
  if (text.includes("Primary symbol XAUUSD=X failed")) return "伦敦金现货源暂不可用，系统已切换到黄金期货代理数据。";
  if (text.includes("Fallback symbol GC=F failed")) return "黄金期货代理源暂不可用，系统已尝试使用备用历史数据。";
  if (text.includes("FRED gold series")) return "FRED 黄金序列暂不可用，系统已切换到 FreeGoldAPI 历史数据。";
  if (text.includes("Proxy ETF GLD failed")) return "GLD 代理价格暂不可用，期权最大痛点换算可能缺失。";
  if (text.includes("Price data is")) return text.replace("Price data is", "价格数据已滞后").replace("days old; refresh source credentials or use a live market data API.", "天；请配置实时行情 API 以提升时效。");
  if (text.includes("GLD max pain unavailable")) return "GLD 期权最大痛点暂不可用，可能是数据源限流或期权链缺失。";
  if (text.includes("Signals are generated")) return "信号基于收盘后数据生成，回测默认按下一根K线执行。";
  if (text.includes("GLD max pain is a proxy")) return "GLD 最大痛点只是黄金期权情绪代理，不等同于伦敦金或 COMEX 官方最大痛点。";
  if (text.includes("GitHub Pages is static")) return "GitHub Pages 是静态页面，强实时行情需要额外接入后端或行情 WebSocket。";
  return text;
}

function chart(id, config) {
  if (state.charts[id]) {
    state.charts[id].destroy();
  }
  state.charts[id] = new Chart(document.getElementById(id), config);
}

function lineDataset(label, data, color, width = 2) {
  return {
    label,
    data,
    borderColor: color,
    backgroundColor: color,
    borderWidth: width,
    tension: 0.25,
    pointRadius: 0
  };
}

function renderCharts(report) {
  const priceRows = report.series.price;
  const scoreRows = report.series.scores;
  const equityRows = report.series.equity;

  chart("priceChart", {
    type: "line",
    data: {
      labels: priceRows.map((row) => row.date),
      datasets: [
        lineDataset("黄金价格", priceRows.map((row) => row.close), "#b8872d", 2.4),
        lineDataset("50日均线", priceRows.map((row) => row.sma_50), "#197b7a", 1.6),
        lineDataset("200日均线", priceRows.map((row) => row.sma_200), "#6956a5", 1.6)
      ]
    },
    options: baseOptions("价格")
  });

  chart("scoreChart", {
    type: "line",
    data: {
      labels: scoreRows.map((row) => row.date),
      datasets: [
        lineDataset("短线信号", scoreRows.map((row) => row.short_score), "#197b7a", 1.8),
        lineDataset("中长期信号", scoreRows.map((row) => row.medium_score), "#6956a5", 1.8),
        lineDataset("综合信号", scoreRows.map((row) => row.combined_score), "#b8872d", 2.2)
      ]
    },
    options: baseOptions("得分")
  });

  chart("equityChart", {
    type: "line",
    data: {
      labels: equityRows.map((row) => row.date),
      datasets: [
        lineDataset("模型策略", equityRows.map((row) => row.strategy_equity), "#2f7d48", 2.2),
        lineDataset("单纯持有", equityRows.map((row) => row.asset_equity), "#b33c36", 1.5)
      ]
    },
    options: baseOptions("净值")
  });
}

function baseOptions(title) {
  return {
    responsive: true,
    maintainAspectRatio: false,
    interaction: { intersect: false, mode: "index" },
    plugins: {
      legend: {
        labels: { usePointStyle: true, boxWidth: 8, color: "#23211d" }
      },
      tooltip: { enabled: true },
      title: { display: false, text: title }
    },
    scales: {
      x: {
        ticks: { autoSkip: true, maxRotation: 0, maxTicksLimit: 6, color: "#6b655b" },
        grid: { color: "rgba(222, 215, 202, 0.52)" }
      },
      y: {
        ticks: { color: "#6b655b" },
        grid: { color: "rgba(222, 215, 202, 0.72)" }
      }
    }
  };
}

function render(report) {
  const signal = report.latest_signal;
  const fv = report.fair_value;
  const mp = report.max_pain;
  const macro = report.macro;
  const ind = report.indicators;
  const bt = report.backtest;
  const personal = report.personal_advice;

  setText("action", actionLabel(signal.action));
  setText("confidence", `信号强度：${confidenceLabel(signal.confidence)}`);
  setText("price", `$${fmt.price(signal.price)}`);
  setText("asOf", `行情日期：${report.data_as_of}`);
  setText("position", `${Math.round(signal.target_position * 100)}%`);
  setText("score", `综合评分：${fmt.num(signal.combined_score, 1)}`);
  setText("sourceSymbol", sourceLabel(report.source_symbol));

  setText("fairGap", fv ? fmt.pct(fv.gap_pct) : "--");
  setClass("fairGap", fv ? -fv.gap_pct : 0);
  setText("fairValue", fv ? `估算中枢 $${fmt.price(fv.fair_value)} · 拟合度 ${fmt.num(fv.r2, 2)}` : "暂无数据");

  setText("maxPain", mp && mp.spot_equivalent ? `$${fmt.price(mp.spot_equivalent)}` : "--");
  setText("maxPainMeta", mp ? `${mp.proxy_symbol} 到期日 ${mp.expiry}` : "暂无数据");

  setText("stopLoss", signal.stop_loss ? `$${fmt.price(signal.stop_loss)}` : "--");
  setText("takeProfit", signal.take_profit ? `$${fmt.price(signal.take_profit)}` : "--");
  setText("atr", ind.atr_14 ? `$${fmt.price(ind.atr_14)} · ${fmt.pct(ind.atr_pct)}` : "--");
  setText("rsi", fmt.num(ind.rsi_14, 1));

  setText("realYield", macro.us_10y_real_yield == null ? "--" : `${fmt.num(macro.us_10y_real_yield, 2)}%`);
  setText("usdIndex", fmt.num(macro.broad_usd_index, 2));
  setText("vix", fmt.num(macro.vix, 2));
  setText("macroScore", fmt.num(macro.macro_score, 1));
  setClass("macroScore", macro.macro_score);

  setText("personalExposure", personal ? `${fmt.cny(personal.current_exposure_cny)}（${Math.round(personal.current_position_pct * 100)}%）` : "--");
  setText("personalTarget", personal ? `${fmt.cny(personal.target_exposure_cny)}（${Math.round(personal.target_position_pct * 100)}%）` : "--");
  setText("personalAdjust", personal ? personal.adjustment_text : "--");
  setText("personalRisk", personal ? personal.risk_level : "--");
  setClass("personalAdjust", personal ? -personal.adjustment_cny : 0);

  setText("annReturn", fmt.pct(bt.annualized_return));
  setText("maxDrawdown", fmt.pct(bt.max_drawdown));
  setText("sharpe", fmt.num(bt.sharpe, 2));
  setText("trades", String(bt.trades ?? "--"));
  setText("updatedAt", `更新时间：${new Date(report.generated_at).toLocaleString()}`);

  const notes = document.getElementById("notes");
  notes.innerHTML = "";
  [...(report.warnings || []), ...(report.notes || [])].forEach((text) => {
    const li = document.createElement("li");
    li.textContent = translateMessage(text);
    notes.appendChild(li);
  });

  renderCharts(report);
  if (window.lucide) window.lucide.createIcons();
}

async function loadReport() {
  const response = await fetch(`data/latest.json?t=${Date.now()}`, { cache: "no-store" });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  render(await response.json());
}

document.addEventListener("DOMContentLoaded", () => {
  document.getElementById("refreshBtn").addEventListener("click", loadReport);
  loadReport().catch((err) => {
    setText("action", "加载失败");
    setText("confidence", err.message);
  });
  window.setInterval(loadReport, 30 * 1000);
});
