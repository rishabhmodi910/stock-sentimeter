import json
import os
import sys
import time

from groq import Groq

SYSTEM_PROMPT = """\
You are a financial tweet analysis engine. You will receive a batch of tweets and \
the name of a company (and optionally its stock ticker).
For EACH tweet, determine:

1. **relevant**: Is this tweet genuinely about the company or its stock? (true/false)
   - true if the tweet discusses the company's business, stock, products, earnings, \
management, partnerships, lawsuits, industry position, or market performance
   - false if the tweet merely uses the company name/ticker but is actually about \
something else (spam, unrelated hashtag hijacking, crypto scams, etc.)

2. **sentiment**: The tweet's market sentiment (only if relevant is true):
   - "bullish" — positive for the stock (strong earnings, product launch, expansion, \
upgrade, positive outlook)
   - "bearish" — negative for the stock (missed earnings, scandal, lawsuit, downgrade, \
layoffs, executive departure)
   - "neutral" — factual reporting with no clear directional signal
   - "mixed" — contains both bullish and bearish elements

3. **direction**: Is this tweet forward-looking or backward-looking? (only if relevant):
   - "predictive" — makes a forecast, prediction, price target, recommendation, or \
expresses an expectation about future performance (e.g. "I expect Nifty to rally", \
"Buy TCS target 4500", "stock looks set to break out")
   - "reactive" — reports or comments on something that already happened (e.g. \
"Nifty down 100 points", "Q3 results beat estimates", "stock fell 5% today")
   - "recommendation" — explicitly advises buy/sell/hold or gives a price target, \
regardless of whether it references past events

4. **topic**: What aspect of the company is this about? Pick ONE:
   - "earnings" — financial results, revenue, profit, guidance
   - "product" — product launches, features, reviews
   - "management" — CEO, leadership changes, executive moves
   - "legal" — lawsuits, regulatory, compliance
   - "market" — stock price movement, analyst ratings, market cap
   - "partnership" — deals, mergers, acquisitions, collaborations
   - "competition" — competitive landscape, market share
   - "workforce" — hiring, layoffs, culture
   - "other" — anything else

5. **is_news**: Is this tweet reporting news/facts or expressing an opinion? \
("news", "opinion", or "analysis")

6. **confidence**: How confident you are: "high", "medium", or "low"

7. **reason**: One short sentence explaining your classification (max 15 words).

IMPORTANT:
- Understand tweets in ANY language
- Detect sarcasm and irony
- $TICKER and $CASHTAG formats indicate stock discussion
- "Nifty down 200 points today" is REACTIVE + NEUTRAL (just reporting what happened)
- "I think Nifty will bounce back strongly" is PREDICTIVE + BULLISH
- "Buy HDFC Bank, target 1800" is RECOMMENDATION + BULLISH
- If a tweet is not relevant, set sentiment, direction, topic, and is_news to null
- Respond with ONLY a JSON array, no markdown fences, no extra text\
"""


def _build_user_prompt(company: str, ticker: str | None, tweets: list[dict]) -> str:
    tweet_lines = []
    for i, tweet in enumerate(tweets):
        tweet_lines.append(f'{i}: """{tweet["text"]}"""')

    company_line = f'Company: "{company}"'
    if ticker:
        company_line += f' (Ticker: ${ticker})'

    return (
        f"{company_line}\n\n"
        f"Tweets:\n" + "\n".join(tweet_lines) + "\n\n"
        f"Return a JSON array with {len(tweets)} objects in the same order. "
        f"Each object must have keys: index (int), relevant (bool), "
        f"sentiment (string or null), direction (string or null), "
        f"topic (string or null), "
        f"is_news (string or null), confidence (string), reason (string)."
    )


class LLMAnalyzer:
    """
    Uses Qwen via Groq to perform relevance filtering and stock sentiment
    analysis on tweets in a single pass.
    """

    MODEL = "qwen/qwen3-32b"
    BATCH_SIZE = 25
    MAX_RETRIES = 3

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.getenv("GROQ_API_KEY")
        if not self.api_key:
            raise ValueError("GROQ_API_KEY not set")
        self.client = Groq(api_key=self.api_key)

    def analyze(self, company: str, ticker: str | None, tweets: list[dict]) -> dict:
        all_results = []
        total_batches = (len(tweets) + self.BATCH_SIZE - 1) // self.BATCH_SIZE

        for batch_idx in range(total_batches):
            start = batch_idx * self.BATCH_SIZE
            end = start + self.BATCH_SIZE
            batch = tweets[start:end]

            batch_results = self._analyze_batch(
                company, ticker, batch, batch_idx + 1, total_batches
            )
            all_results.extend(batch_results)

        return self._compile_results(tweets, all_results)

    def _analyze_batch(
        self, company: str, ticker: str | None,
        batch: list[dict], batch_num: int, total: int,
    ) -> list[dict]:
        user_prompt = _build_user_prompt(company, ticker, batch)

        for attempt in range(1, self.MAX_RETRIES + 1):
            try:
                response = self.client.chat.completions.create(
                    model=self.MODEL,
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=0.1,
                    max_tokens=4096,
                )

                content = response.choices[0].message.content.strip()
                parsed = self._parse_response(content, len(batch))
                return parsed

            except json.JSONDecodeError:
                if attempt < self.MAX_RETRIES:
                    time.sleep(1 * attempt)
                    continue
                return self._fallback_results(len(batch))

            except Exception as e:
                if attempt < self.MAX_RETRIES:
                    time.sleep(2 * attempt)
                    continue
                print(f"  Warning: Batch {batch_num}/{total} failed after retries: {e}",
                      file=sys.stderr)
                return self._fallback_results(len(batch))

        return self._fallback_results(len(batch))

    def _parse_response(self, content: str, expected_count: int) -> list[dict]:
        if content.startswith("```"):
            lines = content.split("\n")
            lines = [l for l in lines if not l.startswith("```")]
            content = "\n".join(lines)

        start = content.find("[")
        end = content.rfind("]")
        if start == -1 or end == -1:
            raise json.JSONDecodeError("No JSON array found", content, 0)
        content = content[start:end + 1]

        results = json.loads(content)
        if not isinstance(results, list):
            raise json.JSONDecodeError("Expected JSON array", content, 0)

        validated = []
        for item in results:
            validated.append({
                "relevant": bool(item.get("relevant", True)),
                "sentiment": item.get("sentiment"),
                "direction": item.get("direction"),
                "topic": item.get("topic"),
                "is_news": item.get("is_news"),
                "confidence": item.get("confidence", "medium"),
                "reason": item.get("reason", ""),
            })

        while len(validated) < expected_count:
            validated.append({
                "relevant": True, "sentiment": "neutral", "direction": "reactive",
                "topic": "other", "is_news": "opinion", "confidence": "low",
                "reason": "LLM did not return result for this tweet",
            })

        return validated[:expected_count]

    def _fallback_results(self, count: int) -> list[dict]:
        return [
            {"relevant": True, "sentiment": "neutral", "direction": "reactive",
             "topic": "other", "is_news": "opinion", "confidence": "low",
             "reason": "Fallback — LLM call failed"}
            for _ in range(count)
        ]

    def _compile_results(self, tweets: list[dict], llm_results: list[dict]) -> dict:
        relevant = []
        irrelevant = []

        for tweet, llm in zip(tweets, llm_results):
            enriched = {
                **tweet,
                "llm_relevant": llm["relevant"],
                "llm_sentiment": llm.get("sentiment"),
                "llm_direction": llm.get("direction"),
                "llm_topic": llm.get("topic"),
                "llm_is_news": llm.get("is_news"),
                "llm_confidence": llm["confidence"],
                "llm_reason": llm["reason"],
            }
            if llm["relevant"]:
                relevant.append(enriched)
            else:
                irrelevant.append(enriched)

        return {
            "relevant_tweets": relevant,
            "irrelevant_tweets": irrelevant,
            "stats": {
                "total": len(tweets),
                "relevant": len(relevant),
                "irrelevant": len(irrelevant),
                "irrelevant_pct": len(irrelevant) / len(tweets) * 100 if tweets else 0,
            },
        }

    @staticmethod
    def aggregate(tweets: list[dict]) -> dict:
        results = []
        for tweet in tweets:
            sentiment = tweet.get("llm_sentiment") or "neutral"
            label = sentiment if sentiment in ("bullish", "bearish", "neutral") else "mixed"
            direction = tweet.get("llm_direction") or "reactive"

            results.append({
                "tweet_id": tweet["id"],
                "text": tweet["text"],
                "label": label,
                "direction": direction,
                "llm_sentiment": sentiment,
                "llm_direction": direction,
                "llm_topic": tweet.get("llm_topic", "other"),
                "llm_is_news": tweet.get("llm_is_news", "opinion"),
                "llm_confidence": tweet.get("llm_confidence", "medium"),
                "llm_reason": tweet.get("llm_reason", ""),
                "metrics": tweet.get("metrics", {}),
                "category": tweet.get("category"),
                "author": tweet.get("author", {}),
            })

        if not results:
            return _empty_aggregate()

        bullish = [r for r in results if r["label"] == "bullish"]
        bearish = [r for r in results if r["label"] == "bearish"]
        neutral = [r for r in results if r["label"] == "neutral"]
        mixed = [r for r in results if r["label"] == "mixed"]

        # Direction breakdown
        predictive = [r for r in results if r["direction"] in ("predictive", "recommendation")]
        reactive = [r for r in results if r["direction"] == "reactive"]
        recommendations = [r for r in results if r["direction"] == "recommendation"]

        # Sentiment among forward-looking tweets only
        fwd = predictive
        fwd_bullish = [r for r in fwd if r["label"] == "bullish"]
        fwd_bearish = [r for r in fwd if r["label"] == "bearish"]
        fwd_total = len(fwd)

        topic_counts = {}
        for r in results:
            t = r.get("llm_topic", "other")
            topic_counts[t] = topic_counts.get(t, 0) + 1

        news_count = sum(1 for r in results if r.get("llm_is_news") == "news")
        opinion_count = sum(1 for r in results if r.get("llm_is_news") == "opinion")
        analysis_count = sum(1 for r in results if r.get("llm_is_news") == "analysis")

        return {
            "total": len(results),
            "bullish_count": len(bullish),
            "bearish_count": len(bearish),
            "neutral_count": len(neutral),
            "mixed_count": len(mixed),
            "bullish_pct": len(bullish) / len(results) * 100,
            "bearish_pct": len(bearish) / len(results) * 100,
            "neutral_pct": len(neutral) / len(results) * 100,
            "mixed_pct": len(mixed) / len(results) * 100,
            "predictive_count": len(predictive),
            "reactive_count": len(reactive),
            "recommendation_count": len(recommendations),
            "predictive_pct": len(predictive) / len(results) * 100,
            "forward_bullish_count": len(fwd_bullish),
            "forward_bearish_count": len(fwd_bearish),
            "forward_bullish_pct": len(fwd_bullish) / fwd_total * 100 if fwd_total else 0,
            "forward_bearish_pct": len(fwd_bearish) / fwd_total * 100 if fwd_total else 0,
            "forward_total": fwd_total,
            "topic_distribution": dict(
                sorted(topic_counts.items(), key=lambda x: x[1], reverse=True)
            ),
            "news_count": news_count,
            "opinion_count": opinion_count,
            "analysis_count": analysis_count,
            "results": results,
            "top_bullish": sorted(bullish, key=lambda x: x["metrics"].get("like_count", 0), reverse=True)[:5],
            "top_bearish": sorted(bearish, key=lambda x: x["metrics"].get("like_count", 0), reverse=True)[:5],
        }

    @staticmethod
    def aggregate_categorized(buckets: dict[str, list[dict]]) -> dict:
        all_tweets = []
        per_category = {}

        for category, tweets in buckets.items():
            if not tweets:
                per_category[category] = _empty_aggregate()
                per_category[category]["category"] = category
                continue

            cat_agg = LLMAnalyzer.aggregate(tweets)
            cat_agg["category"] = category
            per_category[category] = cat_agg
            all_tweets.extend(tweets)

        overall = LLMAnalyzer.aggregate(all_tweets) if all_tweets else _empty_aggregate()
        overall["per_category"] = per_category
        return overall

    @staticmethod
    def format_relevance_report(stats: dict) -> str:
        lines = [
            "",
            "-" * 60,
            "  AI RELEVANCE FILTER (Qwen)",
            "-" * 60,
            f"  Total tweets analyzed : {stats['total']}",
            f"  Relevant to company   : {stats['relevant']}",
            f"  Off-topic removed     : {stats['irrelevant']} ({stats['irrelevant_pct']:.1f}%)",
            "-" * 60,
        ]
        return "\n".join(lines)


def _empty_aggregate() -> dict:
    return {
        "total": 0,
        "bullish_count": 0, "bearish_count": 0,
        "neutral_count": 0, "mixed_count": 0,
        "bullish_pct": 0, "bearish_pct": 0,
        "neutral_pct": 0, "mixed_pct": 0,
        "predictive_count": 0, "reactive_count": 0, "recommendation_count": 0,
        "predictive_pct": 0,
        "forward_bullish_count": 0, "forward_bearish_count": 0,
        "forward_bullish_pct": 0, "forward_bearish_pct": 0,
        "forward_total": 0,
        "topic_distribution": {},
        "news_count": 0, "opinion_count": 0, "analysis_count": 0,
        "results": [],
        "top_bullish": [], "top_bearish": [],
    }
