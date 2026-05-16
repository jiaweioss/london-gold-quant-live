# London Gold Quant System

一个面向伦敦金 / XAUUSD 的本地量化研究与展示系统。它会拉取黄金价格、宏观金融指标和 GLD 期权链代理数据，生成短线与中长线信号、回测结果、风控位和 GitHub Pages 静态仪表盘。

> 重要提示：本项目用于研究、记录和辅助决策，不构成投资建议，也不保证收益。实盘前请先做更长周期的样本外测试、滑点/手续费压力测试和人工复核。

## 功能

- 短线分析：EMA 趋势、MACD、RSI、Donchian 突破、ATR 波动风控。
- 中长线分析：SMA/EMA 趋势、126 日动量、宏观机会成本因子。
- 关键指标：10 年期美债收益率、10 年期实际利率、美元广义指数、VIX、布伦特原油。
- 中枢价值：用滚动宏观回归估算黄金“公允/中枢价值”与当前偏离。
- 最大痛苦值：用 GLD 期权链计算 max pain，并按 GLD 与 XAUUSD 比例换算为黄金现货代理值。
- 回测：长仓/空仓或可选做空，输出收益、波动、夏普、最大回撤、交易次数。
- 网页展示：`docs/` 可直接用于 GitHub Pages。
- 高频更新：GitHub Actions 每 5 分钟生成并部署最新报告，页面每 30 秒自动拉取一次。

## 快速开始

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
python -m xau_quant run --config config/default.json
python -m http.server 8000 --directory docs
```

打开 <http://localhost:8000> 查看页面。

## 常用命令

```bash
# 生成最新数据与网页 JSON
python -m xau_quant run

# 只看配置
python -m xau_quant run --config config/default.json

# 使用更长历史
python -m xau_quant run --period 15y
```

## 数据源

系统的数据源按以下顺序降级：

1. `TWELVEDATA_API_KEY` 环境变量存在时，优先用 Twelve Data 的 `XAU/USD` 日线。
2. Yahoo Finance 的 `XAUUSD=X`。
3. Yahoo Finance 的 `GC=F` 黄金期货。
4. FRED / FreeGoldAPI 兜底历史数据。

如果页面提示价格数据过旧，请在 GitHub 仓库 Secrets 中配置 `TWELVEDATA_API_KEY`，或把 `src/xau_quant/data.py` 替换成你的券商/行情商接口。

## GitHub Pages 部署

1. 将本仓库推到 GitHub。
2. 在仓库 Secrets 中配置 `TWELVEDATA_API_KEY`，用于获取更及时的 `XAU/USD` 日线/盘中数据。
3. 在仓库设置里启用 GitHub Pages，选择 GitHub Actions。
4. 手动触发或等待 `.github/workflows/update-report.yml`。

静态页面会读取 `docs/data/latest.json`。GitHub Actions 官方支持的最短定时周期是 5 分钟，且实际运行可能受队列延迟影响；如果你需要秒级强实时，需要额外部署后端服务或行情 WebSocket。

## 目录

```text
config/default.json          策略与数据源配置
src/xau_quant/               Python 量化系统
docs/                        GitHub Pages 静态页面
.github/workflows/           定时更新与部署工作流
```

## 后续可调整方向

- 替换为付费 XAUUSD tick/minute 数据源，实现更接近实时的短线模型。
- 增加 COT、央行购金、ETF 持仓、黄金租赁利率、COMEX 库存等因子。
- 接入真实券商或交易所 API 前，先加入权限、人工确认、风控熔断和日志审计。
- 增加参数网格搜索、滚动样本外验证、Walk-forward 优化。
- 将 GLD max pain 替换为 CME 黄金期权 max pain，减少代理偏差。
