import csv
import json
import os
import re
from datetime import datetime


RUNS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "runs")
SUMMARY_CSV = os.path.join(RUNS_DIR, "summary.csv")

CSV_COLUMNS = [
    "timestamp", "company", "ticker",
    "tweets_fetched", "spam_filtered", "spam_pct",
    "off_topic_filtered", "off_topic_pct", "relevant_tweets",
    "news_sources", "research_analysts", "influencers", "investors",
    "bullish_pct", "bearish_pct", "neutral_pct", "mixed_pct",
    "predictive_tweets", "reactive_tweets", "recommendations",
    "fwd_bullish_pct", "fwd_bearish_pct", "fwd_signal",
    "signal", "signal_direction",
    "analyst_signal", "analyst_predictive_signal",
    "top_topic", "news_count", "opinion_count", "analysis_count",
    "verdict",
]


def _safe_filename(name: str) -> str:
    name = re.sub(r"[^\w\s-]", "", name).strip().lower()
    name = re.sub(r"[\s]+", "_", name)
    return name[:60]


def export_run(
    company: str,
    ticker: str | None,
    query: str,
    num_requested: int,
    tweets_fetched: list[dict],
    filter_stats: dict | None,
    llm_stats: dict,
    classification_summary: dict,
    relevant_tweets: list[dict],
    report: dict,
) -> dict[str, str]:
    os.makedirs(RUNS_DIR, exist_ok=True)
    now = datetime.now()
    ts = now.strftime("%Y-%m-%d_%H-%M-%S")
    safe_name = _safe_filename(ticker or company)

    # --- Full JSON export ---
    json_filename = f"{safe_name}_{ts}.json"
    json_path = os.path.join(RUNS_DIR, json_filename)

    run_data = {
        "meta": {
            "timestamp": now.isoformat(),
            "company": company,
            "ticker": ticker,
            "search_query": query,
            "tweets_requested": num_requested,
            "tweets_fetched": len(tweets_fetched),
        },
        "pipeline_stats": {
            "spam_filter": filter_stats,
            "relevance_filter": llm_stats,
            "classification": classification_summary,
        },
        "report": report,
        "tweets": [_slim_tweet(t) for t in relevant_tweets],
    }

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(run_data, f, indent=2, ensure_ascii=False)

    # --- Append to summary CSV ---
    topics = report.get("topic_distribution", {})
    top_topic = next(iter(topics), "") if topics else ""

    row = {
        "timestamp": now.isoformat(),
        "company": company,
        "ticker": ticker or "",
        "tweets_fetched": len(tweets_fetched),
        "spam_filtered": filter_stats.get("flagged", 0) if filter_stats else 0,
        "spam_pct": round(filter_stats.get("flagged_pct", 0), 1) if filter_stats else 0,
        "off_topic_filtered": llm_stats.get("irrelevant", 0),
        "off_topic_pct": round(llm_stats.get("irrelevant_pct", 0), 1),
        "relevant_tweets": llm_stats.get("relevant", 0),
        "news_sources": classification_summary.get("news", 0),
        "research_analysts": classification_summary.get("research", 0),
        "influencers": classification_summary.get("influencer", 0),
        "investors": classification_summary.get("investor", 0),
        "bullish_pct": report.get("sentiment_breakdown", {}).get("bullish", "0%").rstrip("%"),
        "bearish_pct": report.get("sentiment_breakdown", {}).get("bearish", "0%").rstrip("%"),
        "neutral_pct": report.get("sentiment_breakdown", {}).get("neutral", "0%").rstrip("%"),
        "mixed_pct": report.get("sentiment_breakdown", {}).get("mixed", "0%").rstrip("%"),
        "predictive_tweets": report.get("direction_breakdown", {}).get("predictive", 0),
        "reactive_tweets": report.get("direction_breakdown", {}).get("reactive", 0),
        "recommendations": report.get("direction_breakdown", {}).get("recommendations", 0),
        "fwd_bullish_pct": report.get("forward_looking", {}).get("bullish_pct", "0%").rstrip("%"),
        "fwd_bearish_pct": report.get("forward_looking", {}).get("bearish_pct", "0%").rstrip("%"),
        "fwd_signal": report.get("forward_looking", {}).get("signal", ""),
        "signal": report.get("signal", ""),
        "signal_direction": report.get("signal_direction", ""),
        "analyst_signal": report.get("analyst_recommendation", {}).get("signal_all", ""),
        "analyst_predictive_signal": report.get("analyst_recommendation", {}).get("predictive_signal", ""),
        "top_topic": top_topic,
        "news_count": report.get("source_mix", {}).get("news", 0),
        "opinion_count": report.get("source_mix", {}).get("opinion", 0),
        "analysis_count": report.get("source_mix", {}).get("analysis", 0),
        "verdict": report.get("verdict", "")[:200],
    }

    write_header = not os.path.exists(SUMMARY_CSV)
    with open(SUMMARY_CSV, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        if write_header:
            writer.writeheader()
        writer.writerow(row)

    return {"json_path": json_path, "csv_path": SUMMARY_CSV}


def _slim_tweet(tweet: dict) -> dict:
    return {
        "id": tweet.get("id"),
        "text": tweet.get("text"),
        "created_at": tweet.get("created_at"),
        "metrics": tweet.get("metrics", {}),
        "author_username": tweet.get("author", {}).get("username"),
        "author_followers": tweet.get("author", {}).get("followers"),
        "author_verified": tweet.get("author", {}).get("verified"),
        "category": tweet.get("category"),
        "sentiment": tweet.get("llm_sentiment"),
        "direction": tweet.get("llm_direction"),
        "topic": tweet.get("llm_topic"),
        "is_news": tweet.get("llm_is_news"),
        "confidence": tweet.get("llm_confidence"),
        "reason": tweet.get("llm_reason"),
    }
