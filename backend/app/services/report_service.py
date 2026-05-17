"""Report Engine — generates Markdown daily and biweekly reports.

P0 only produces Markdown. No PDF, HTML, email, or push notifications.
"""

from datetime import date, datetime


class ReportEngine:
    """Generate Markdown reports for daily after-market and biweekly strategy review.

    Fixed 8-section structure for daily reports:
    1. 数据状态 (Data Status)
    2. 市场概览 (Market Overview)
    3. 策略候选 (Strategy Candidates)
    4. 观察池 Top 50 (Watchlist Top 50)
    5. AI 决策摘要 (AI Decision Summary)
    6. 模拟盘执行情况 (Paper Trading Execution)
    7. 风险提示 (Risk Warning)
    8. 明日观察 (Next Day Watch)
    """

    def __init__(self):
        pass

    def generate_daily_report(
        self,
        report_date: date,
        provider_status: dict,
        sync_result: dict,
        scan_result: dict,
        watchlist: list[dict],
        strategy_signals: list[dict],
        ai_decisions: list[dict],
        paper_accounts: list[dict],
    ) -> str:
        """Generate the daily after-market Markdown report."""
        lines = []
        lines.append(f"# 盘后报告 — {report_date.isoformat()}")
        lines.append("")
        lines.append(f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("")

        # Section 1: Data Status
        lines.append("## 1. 数据状态")
        lines.append("")
        for name, healthy in provider_status.items():
            status_icon = "✅" if healthy else "❌"
            lines.append(f"- {status_icon} {name}: {'可用' if healthy else '不可用'}")
        lines.append("")

        # Section 2: Market Overview
        lines.append("## 2. 市场概览")
        lines.append("")
        if scan_result:
            total = scan_result.get("total_stocks", 0)
            candidates = scan_result.get("candidates_count", 0)
            lines.append(f"- 扫描股票：{total} 只")
            lines.append(f"- 初筛通过：{candidates} 只")
        lines.append("")

        # Section 3: Strategy Candidates
        lines.append("## 3. 策略候选")
        lines.append("")
        if strategy_signals:
            lines.append("| 股票代码 | 策略名称 | 信号类型 | 评分 |")
            lines.append("|----------|----------|----------|------|")
            for sig in strategy_signals[:30]:
                lines.append(
                    f"| {sig.get('stock_code', '')} "
                    f"| {sig.get('strategy_name', '')} "
                    f"| {sig.get('signal_type', '')} "
                    f"| {sig.get('score', 0):.2f} |"
                )
        else:
            lines.append("本日无策略信号。")
        lines.append("")

        # Section 4: Watchlist Top 50
        lines.append("## 4. 观察池 Top 50")
        lines.append("")
        if watchlist:
            lines.append("| 排名 | 股票代码 | 来源 | 优先级评分 |")
            lines.append("|------|----------|------|------------|")
            for i, item in enumerate(watchlist[:50], 1):
                lines.append(
                    f"| {i} | {item.get('stock_code', '')} "
                    f"| {item.get('source_type', '')} "
                    f"| {item.get('ai_priority_score', 0):.3f} |"
                )
        lines.append("")

        # Section 5: AI Decision Summary
        lines.append("## 5. AI 决策摘要")
        lines.append("")
        if ai_decisions:
            for d in ai_decisions[:20]:
                lines.append(
                    f"- [{d.get('role_name', '')}] {d.get('stock_code', '')}: "
                    f"{d.get('action', 'hold')} (置信度: {d.get('confidence', 0):.0%})"
                )
        else:
            lines.append("本日无 AI 决策。")
        lines.append("")

        # Section 6: Paper Trading Execution
        lines.append("## 6. 模拟盘执行情况")
        lines.append("")
        for acct in paper_accounts:
            lines.append(
                f"- {acct.get('name', '')}: "
                f"总资产 ¥{acct.get('total_value', 0):,.2f}, "
                f"现金 ¥{acct.get('cash', 0):,.2f}"
            )
        lines.append("")

        # Section 7: Risk Warning
        lines.append("## 7. 风险提示")
        lines.append("")
        lines.append("> ⚠️ 本报告仅供个人研究参考，不构成投资建议。")
        lines.append("> 所有买卖信号均为模拟观察，不承诺收益。")
        lines.append("> 模拟盘结果不代表真实交易表现。")
        lines.append("")

        # Section 8: Next Day Watch
        lines.append("## 8. 明日观察")
        lines.append("")
        buy_signals = [s for s in strategy_signals if s.get("signal_type") == "buy_watch"]
        if buy_signals:
            for s in buy_signals[:10]:
                lines.append(
                    f"- {s.get('stock_code', '')}: {s.get('strategy_name', '')} — "
                    f"{', '.join(s.get('reasons', [])[:2])}"
                )
        else:
            lines.append("明日暂无重点观察标的。")
        lines.append("")

        return "\n".join(lines)

    def generate_biweekly_report(
        self,
        start_date: date,
        end_date: date,
        evaluations: list[dict],
    ) -> str:
        """Generate biweekly strategy review report."""
        lines = []
        lines.append(f"# 双周策略报告 — {start_date.isoformat()} 至 {end_date.isoformat()}")
        lines.append("")
        lines.append(f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("")

        lines.append("## 策略表现")
        lines.append("")
        lines.append("| 策略 | 收益率 | 胜率 | 盈亏比 | 最大回撤 | 交易次数 | 建议 |")
        lines.append("|------|--------|------|--------|----------|----------|------|")
        for ev in evaluations:
            suggestion = ev.get("suggestion", "keep")
            suggestion_text = {"keep": "保留", "watch": "观察", "freeze": "冻结", "deprecate": "建议废除"}.get(
                suggestion, suggestion
            )
            lines.append(
                f"| {ev.get('strategy_name', '')} "
                f"| {ev.get('total_return', 0):.2%} "
                f"| {ev.get('win_rate', 0):.1%} "
                f"| {ev.get('profit_loss_ratio', 0):.2f} "
                f"| {ev.get('max_drawdown', 0):.2%} "
                f"| {ev.get('total_trades', 0)} "
                f"| {suggestion_text} |"
            )
        lines.append("")

        lines.append("## 风险提示")
        lines.append("")
        lines.append("> ⚠️ 策略表现基于历史模拟盘数据，不构成未来收益保证。")
        lines.append("> 策略建议废除仅代表个人投研判断，不做物理删除。")
        lines.append("")

        return "\n".join(lines)
