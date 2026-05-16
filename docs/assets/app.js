const state = {
  charts: {}
};

const fmt = {
  price: (value) => value == null ? "--" : Number(value).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }),
  pct: (value) => value == null ? "--" : `${(Number(value) * 100).toFixed(2)}%`,
  num: (value, digits = 2) => value == null ? "--" : Number(value).toFixed(digits)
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
    BUY: "买入",
    SELL: "卖出",
    REDUCE: "减仓",
    HOLD_LONG: "持有多头",
    HOLD_HALF: "半仓持有",
    AVOID: "规避",
    WAIT: "等待"
  };
  return labels[action] || action || "--";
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
        lineDataset("XAUUSD", priceRows.map((row) => row.close), "#b8872d", 2.4),
        lineDataset("SMA 50", priceRows.map((row) => row.sma_50), "#197b7a", 1.6),
        lineDataset("SMA 200", priceRows.map((row) => row.sma_200), "#6956a5", 1.6)
      ]
    },
    options: baseOptions("价格")
  });

  chart("scoreChart", {
    type: "line",
    data: {
      labels: scoreRows.map((row) => row.date),
      datasets: [
        lineDataset("短线", scoreRows.map((row) => row.short_score), "#197b7a", 1.8),
        lineDataset("中长线", scoreRows.map((row) => row.medium_score), "#6956a5", 1.8),
        lineDataset("综合", scoreRows.map((row) => row.combined_score), "#b8872d", 2.2)
      ]
    },
    options: baseOptions("得分")
  });

  chart("equityChart", {
    type: "line",
    data: {
      labels: equityRows.map((row) => row.date),
      datasets: [
        lineDataset("策略", equityRows.map((row) => row.strategy_equity), "#2f7d48", 2.2),
        lineDataset("买入持有", equityRows.map((row) => row.asset_equity), "#b33c36", 1.5)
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

  setText("action", actionLabel(signal.action));
  setText("confidence", `置信度 ${signal.confidence}`);
  setText("price", `$${fmt.price(signal.price)}`);
  setText("asOf", `数据日期 ${report.data_as_of}`);
  setText("position", `${Math.round(signal.target_position * 100)}%`);
  setText("score", `综合分 ${fmt.num(signal.combined_score, 1)}`);
  setText("sourceSymbol", report.source_symbol);

  setText("fairGap", fv ? fmt.pct(fv.gap_pct) : "--");
  setClass("fairGap", fv ? -fv.gap_pct : 0);
  setText("fairValue", fv ? `中枢 $${fmt.price(fv.fair_value)} · R² ${fmt.num(fv.r2, 2)}` : "暂无");

  setText("maxPain", mp && mp.spot_equivalent ? `$${fmt.price(mp.spot_equivalent)}` : "--");
  setText("maxPainMeta", mp ? `${mp.proxy_symbol} ${mp.expiry}` : "暂无");

  setText("stopLoss", signal.stop_loss ? `$${fmt.price(signal.stop_loss)}` : "--");
  setText("takeProfit", signal.take_profit ? `$${fmt.price(signal.take_profit)}` : "--");
  setText("atr", ind.atr_14 ? `$${fmt.price(ind.atr_14)} · ${fmt.pct(ind.atr_pct)}` : "--");
  setText("rsi", fmt.num(ind.rsi_14, 1));

  setText("realYield", macro.us_10y_real_yield == null ? "--" : `${fmt.num(macro.us_10y_real_yield, 2)}%`);
  setText("usdIndex", fmt.num(macro.broad_usd_index, 2));
  setText("vix", fmt.num(macro.vix, 2));
  setText("macroScore", fmt.num(macro.macro_score, 1));
  setClass("macroScore", macro.macro_score);

  setText("annReturn", fmt.pct(bt.annualized_return));
  setText("maxDrawdown", fmt.pct(bt.max_drawdown));
  setText("sharpe", fmt.num(bt.sharpe, 2));
  setText("trades", String(bt.trades ?? "--"));
  setText("updatedAt", `生成 ${new Date(report.generated_at).toLocaleString()}`);

  const notes = document.getElementById("notes");
  notes.innerHTML = "";
  [...(report.warnings || []), ...(report.notes || [])].forEach((text) => {
    const li = document.createElement("li");
    li.textContent = text;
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
  window.setInterval(loadReport, 5 * 60 * 1000);
});
