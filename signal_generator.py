class SignalGenerator:
    """Generates a stock sentiment signal from aggregated tweet analysis."""

    SIGNAL_SCALE = {
        (70, 101): ("Strong Buy", "bullish"),
        (55, 70):  ("Buy", "bullish"),
        (40, 55):  ("Hold", "neutral"),
        (25, 40):  ("Sell", "bearish"),
        (0, 25):   ("Strong Sell", "bearish"),
    }

    CATEGORY_LABELS = {
        "news": "News & Media",
        "research": "Research Analysts",
        "influencer": "Influencers",
        "investor": "Retail Investors",
    }

    def generate(self, company: str, ticker: str | None, analysis: dict) -> dict:
        total = analysis["total"]
        bull_pct = analysis["bullish_pct"]
        bear_pct = analysis["bearish_pct"]
        neu_pct = analysis["neutral_pct"]

        signal_label, signal_direction = self._get_signal(bull_pct)
        verdict = self._build_verdict(company, bull_pct, bear_pct, neu_pct, total)

        mixed_pct = analysis.get("mixed_pct", 0)

        sentiment_breakdown = {
            "bullish": f"{bull_pct:.1f}%",
            "bearish": f"{bear_pct:.1f}%",
            "neutral": f"{neu_pct:.1f}%",
        }
        if mixed_pct > 0:
            sentiment_breakdown["mixed"] = f"{mixed_pct:.1f}%"

        # Direction breakdown (predictive vs reactive)
        fwd_total = analysis.get("forward_total", 0)
        fwd_bull_pct = analysis.get("forward_bullish_pct", 0)
        fwd_bear_pct = analysis.get("forward_bearish_pct", 0)

        direction_breakdown = {
            "predictive": analysis.get("predictive_count", 0),
            "reactive": analysis.get("reactive_count", 0),
            "recommendations": analysis.get("recommendation_count", 0),
        }

        # Forward-looking signal (based only on predictive/recommendation tweets)
        fwd_signal_label, fwd_signal_dir = (
            self._get_signal(fwd_bull_pct) if fwd_total > 0 else ("N/A", "neutral")
        )

        report = {
            "company": company,
            "ticker": ticker,
            "tweets_analyzed": total,
            "signal": signal_label,
            "signal_direction": signal_direction,
            "sentiment_breakdown": sentiment_breakdown,
            "direction_breakdown": direction_breakdown,
            "forward_looking": {
                "total": fwd_total,
                "bullish_pct": f"{fwd_bull_pct:.1f}%",
                "bearish_pct": f"{fwd_bear_pct:.1f}%",
                "signal": fwd_signal_label,
                "signal_direction": fwd_signal_dir,
            },
            "topic_distribution": analysis.get("topic_distribution", {}),
            "source_mix": {
                "news": analysis.get("news_count", 0),
                "opinion": analysis.get("opinion_count", 0),
                "analysis": analysis.get("analysis_count", 0),
            },
            "verdict": verdict,
            "highlights": self._extract_highlights(analysis),
        }

        per_category = analysis.get("per_category")
        if per_category:
            report["category_breakdown"] = {}
            for cat, cat_analysis in per_category.items():
                if cat_analysis["total"] == 0:
                    continue
                cat_bull = cat_analysis["bullish_pct"]
                cat_label, cat_dir = self._get_signal(cat_bull)
                cat_fwd_total = cat_analysis.get("forward_total", 0)
                cat_fwd_bull = cat_analysis.get("forward_bullish_pct", 0)
                cat_fwd_bear = cat_analysis.get("forward_bearish_pct", 0)
                cat_fwd_signal, cat_fwd_dir = (
                    self._get_signal(cat_fwd_bull) if cat_fwd_total > 0
                    else ("N/A", "neutral")
                )

                report["category_breakdown"][cat] = {
                    "label": self.CATEGORY_LABELS.get(cat, cat),
                    "tweets": cat_analysis["total"],
                    "bullish": f"{cat_analysis['bullish_pct']:.1f}%",
                    "bearish": f"{cat_analysis['bearish_pct']:.1f}%",
                    "neutral": f"{cat_analysis['neutral_pct']:.1f}%",
                    "signal": cat_label,
                    "signal_direction": cat_dir,
                    "predictive_tweets": cat_fwd_total,
                    "predictive_signal": cat_fwd_signal,
                    "predictive_bullish": f"{cat_fwd_bull:.1f}%",
                    "predictive_bearish": f"{cat_fwd_bear:.1f}%",
                    "verdict": self._build_category_verdict(cat, cat_analysis),
                }

            # Analyst recommendation spotlight (uses forward-looking data when available)
            research = report["category_breakdown"].get("research")
            if research and research["tweets"] > 0:
                r_fwd = research["predictive_tweets"]
                report["analyst_recommendation"] = {
                    "signal_all": research["signal"],
                    "direction_all": research["signal_direction"],
                    "bullish_all": research["bullish"],
                    "bearish_all": research["bearish"],
                    "sample_size": research["tweets"],
                    "predictive_tweets": r_fwd,
                    "predictive_signal": research["predictive_signal"],
                    "predictive_bullish": research["predictive_bullish"],
                    "predictive_bearish": research["predictive_bearish"],
                    "verdict": research["verdict"],
                }

        return report

    def _get_signal(self, bullish_pct: float) -> tuple[str, str]:
        for (low, high), (label, direction) in self.SIGNAL_SCALE.items():
            if low <= bullish_pct < high:
                return label, direction
        return "Hold", "neutral"

    def _build_verdict(
        self, company: str, bull: float, bear: float, neu: float, total: int
    ) -> str:
        if total == 0:
            return f"Not enough tweets found about '{company}' to form a signal."

        if bull >= 65:
            tone = f"Social sentiment is strongly bullish on {company}."
            detail = (
                f"An overwhelming {bull:.0f}% of tweets are bullish. "
                f"The market mood on Twitter suggests strong positive momentum."
            )
        elif bull >= 50:
            tone = f"Sentiment leans bullish for {company}."
            detail = (
                f"{bull:.0f}% of tweets are bullish while {bear:.0f}% are bearish. "
                f"General optimism, but not universal conviction."
            )
        elif bull >= 35:
            tone = f"Sentiment on {company} is divided."
            detail = (
                f"With {bull:.0f}% bullish, {bear:.0f}% bearish, and {neu:.0f}% neutral, "
                f"there's no clear consensus. The market is undecided."
            )
        elif bear >= 50:
            tone = f"Sentiment is turning bearish on {company}."
            detail = (
                f"A significant {bear:.0f}% of tweets express bearish sentiment. "
                f"Negative news or outlook is dominating the conversation."
            )
        else:
            tone = f"Sentiment on {company} is subdued."
            detail = (
                f"With {neu:.0f}% neutral tweets and only {bull:.0f}% bullish, "
                f"there's little excitement in either direction."
            )

        stats = f"Based on {total} tweets analyzed by AI."
        return f"{tone} {detail} {stats}"

    def _build_category_verdict(self, category: str, analysis: dict) -> str:
        total = analysis["total"]
        bull = analysis["bullish_pct"]
        bear = analysis["bearish_pct"]

        if total == 0:
            return "No tweets in this category."

        if category == "news":
            if bull >= 55:
                return f"News coverage is predominantly positive — {bull:.0f}% bullish tone."
            elif bear >= 40:
                return f"News coverage skews negative — {bear:.0f}% bearish stories."
            else:
                return f"News coverage is mostly neutral — factual reporting dominates."

        if category == "research":
            if bull >= 65:
                return f"Analysts recommend BUY — {bull:.0f}% bullish across {total} analyst tweets."
            elif bull >= 45:
                return f"Analyst opinion is divided — {bull:.0f}% bullish, {bear:.0f}% bearish."
            elif bear >= 50:
                return f"Analysts lean bearish — {bear:.0f}% bearish. Caution advised."
            else:
                return f"Analysts are neutral — {bull:.0f}% bullish, mostly wait-and-watch."

        if category == "influencer":
            if bull >= 55:
                return f"Influencers are optimistic — {bull:.0f}% bullish."
            elif bull >= 35:
                return f"Influencer opinion is split — {bull:.0f}% bullish, {bear:.0f}% bearish."
            else:
                return f"Influencers are cautious — only {bull:.0f}% bullish."

        # investor
        if bull >= 55:
            return f"Retail investors are excited — {bull:.0f}% bullish from {total} tweets."
        elif bull >= 35:
            return f"Retail sentiment is mixed — {bull:.0f}% bullish, {bear:.0f}% bearish."
        else:
            return f"Retail investors are worried — only {bull:.0f}% bullish from {total} tweets."

    def _extract_highlights(self, analysis: dict) -> dict:
        top_bull = [
            {
                "text": t["text"],
                "topic": t.get("llm_topic", ""),
                "reason": t.get("llm_reason", ""),
            }
            for t in analysis.get("top_bullish", [])
        ]
        top_bear = [
            {
                "text": t["text"],
                "topic": t.get("llm_topic", ""),
                "reason": t.get("llm_reason", ""),
            }
            for t in analysis.get("top_bearish", [])
        ]
        return {
            "most_bullish_tweets": top_bull,
            "most_bearish_tweets": top_bear,
        }

    def format_report(self, report: dict) -> str:
        company = report["company"]
        ticker_str = f" (${report['ticker']})" if report.get("ticker") else ""

        lines = [
            "",
            "=" * 60,
            f"  STOCK SIGNAL: {company.upper()}{ticker_str}",
            "=" * 60,
            "",
            f"  Tweets Analyzed : {report['tweets_analyzed']}",
            f"  Signal          : {report['signal']} ({report['signal_direction'].upper()})",
            "",
            "  Sentiment Breakdown:",
            f"    Bullish  : {report['sentiment_breakdown']['bullish']}",
            f"    Bearish  : {report['sentiment_breakdown']['bearish']}",
            f"    Neutral  : {report['sentiment_breakdown']['neutral']}",
        ]
        if "mixed" in report.get("sentiment_breakdown", {}):
            lines.append(f"    Mixed    : {report['sentiment_breakdown']['mixed']}")

        lines.append("")

        # Direction breakdown
        db = report.get("direction_breakdown", {})
        fwd = report.get("forward_looking", {})
        if db.get("predictive", 0) + db.get("reactive", 0) > 0:
            lines.append("  Tweet Direction:")
            lines.append(
                f"    Predictive (forward-looking) : {db.get('predictive', 0)}"
                f"  ({db.get('recommendations', 0)} explicit recommendations)"
            )
            lines.append(f"    Reactive (reporting past)    : {db.get('reactive', 0)}")
            if fwd.get("total", 0) > 0:
                lines.append(
                    f"    Forward-Looking Signal       : {fwd['signal']}"
                    f"  (Bullish: {fwd['bullish_pct']}, Bearish: {fwd['bearish_pct']})"
                )
            lines.append("")

        # Analyst recommendation spotlight (if research analysts are configured)
        ar = report.get("analyst_recommendation")
        if ar:
            lines.append("=" * 60)
            lines.append("  ANALYST RECOMMENDATION")
            lines.append("=" * 60)
            lines.append(
                f"  Overall Signal : {ar['signal_all']} ({ar['direction_all'].upper()})"
                f"  — from {ar['sample_size']} analyst tweets"
            )
            lines.append(f"  All tweets     : Bullish {ar['bullish_all']}  |  Bearish {ar['bearish_all']}")
            if ar.get("predictive_tweets", 0) > 0:
                lines.append(
                    f"  Predictions    : {ar['predictive_signal']}"
                    f"  — Bullish {ar['predictive_bullish']}, Bearish {ar['predictive_bearish']}"
                    f"  ({ar['predictive_tweets']} forward-looking tweets)"
                )
            else:
                lines.append("  Predictions    : No forward-looking tweets from analysts")
            lines.append(f"  {ar['verdict']}")
            lines.append("")

        # Topic distribution
        topics = report.get("topic_distribution", {})
        if topics:
            lines.append("  What people are talking about:")
            for topic, count in list(topics.items())[:6]:
                lines.append(f"    {topic:15s}: {count}")
            lines.append("")

        # Source mix
        src = report.get("source_mix", {})
        if any(src.values()):
            lines.append(
                f"  Tweet types: {src.get('news', 0)} news, "
                f"{src.get('analysis', 0)} analysis, "
                f"{src.get('opinion', 0)} opinion"
            )
            lines.append("")

        # Per-category breakdown
        categories = report.get("category_breakdown", {})
        if categories:
            lines.append("=" * 60)
            lines.append("  BREAKDOWN BY SOURCE")
            lines.append("=" * 60)

            category_order = ["news", "research", "influencer", "investor"]
            for cat in category_order:
                cat_data = categories.get(cat)
                if not cat_data:
                    continue
                lines.append("")
                lines.append(f"  [{cat_data['label'].upper()}]  ({cat_data['tweets']} tweets)")
                lines.append(
                    f"    Bullish: {cat_data['bullish']}  |  "
                    f"Bearish: {cat_data['bearish']}  |  "
                    f"Neutral: {cat_data['neutral']}"
                )
                lines.append(f"    Signal: {cat_data['signal']}")
                p_count = cat_data.get("predictive_tweets", 0)
                if p_count > 0:
                    lines.append(
                        f"    Predictions ({p_count}): {cat_data['predictive_signal']}"
                        f"  — Bullish {cat_data['predictive_bullish']}"
                        f", Bearish {cat_data['predictive_bearish']}"
                    )
                lines.append(f"    {cat_data['verdict']}")

            lines.append("")

        lines.extend([
            "-" * 60,
            "  VERDICT",
            "-" * 60,
            f"  {report['verdict']}",
            "",
        ])

        highlights = report.get("highlights", {})

        bull_tweets = highlights.get("most_bullish_tweets", [])
        if bull_tweets:
            lines.append("-" * 60)
            lines.append("  TOP BULLISH TWEETS")
            lines.append("-" * 60)
            for i, t in enumerate(bull_tweets, 1):
                lines.append(f"  {i}. {t['text'][:120]}")
                if t.get("reason"):
                    lines.append(f"     AI: {t['reason']}")
            lines.append("")

        bear_tweets = highlights.get("most_bearish_tweets", [])
        if bear_tweets:
            lines.append("-" * 60)
            lines.append("  TOP BEARISH TWEETS")
            lines.append("-" * 60)
            for i, t in enumerate(bear_tweets, 1):
                lines.append(f"  {i}. {t['text'][:120]}")
                if t.get("reason"):
                    lines.append(f"     AI: {t['reason']}")
            lines.append("")

        lines.append("=" * 60)
        lines.append("  DISCLAIMER: This is sentiment analysis, not financial advice.")
        lines.append("  Do not make investment decisions based solely on this signal.")
        lines.append("=" * 60)
        return "\n".join(lines)
