# Product Requirements Document

## Stock Sentimeter

| Field | Value |
|---|---|
| **Document Owner** | Product Team |
| **Status** | Draft |
| **Version** | 1.0 |
| **Last Updated** | March 2026 |

---

## 1. Overview

### 1.1 Problem Statement

When news breaks about a publicly traded company — an earnings report, a product launch, a lawsuit, a leadership change — investors need to quickly gauge market reaction. Traditional financial data sources (Bloomberg terminals, broker research reports) are expensive, delayed, or limited in coverage. Meanwhile, real-time, unfiltered market sentiment lives on Twitter/X, where analysts, financial media, influencers, and retail investors share instant reactions within minutes.

However, raw social media data around stocks is extremely noisy:

- **Spam and bots** — crypto promoters, pump-and-dump schemes, and engagement-farming accounts hijack trending stock tickers
- **Irrelevant tweets** — people mention company names in unrelated contexts
- **Facts vs. predictions** — "Stock X fell 5% today" is a factual recap, not a bearish forecast; mixing these inflates or dilutes the actual sentiment signal
- **Source quality** — a research analyst's buy recommendation carries different weight than a random retail investor's tweet

Extracting a genuine, reliable sentiment signal from this noise — and distinguishing expert predictions from casual commentary — is a non-trivial problem.

### 1.2 Product Vision

**Stock Sentimeter** is an AI-powered tool that scans Twitter/X for real-time public sentiment around any company or stock and produces a structured **market signal** (Strong Buy to Strong Sell). It goes beyond simple sentiment counting by:

1. Employing a multi-stage pipeline that fetches tweets, removes bot/spam content, and uses a large language model to classify sentiment, temporal direction, topic, and tweet type
2. **Separating predictions from facts** — the system distinguishes forward-looking tweets (forecasts, recommendations, price targets) from backward-looking tweets (reporting what already happened), ensuring that factual recaps don't dilute the predictive signal
3. **Segmenting by source credibility** — configurable lists for news agencies and research analysts, plus auto-detection of influencers, provide distinct sentiment signals per source tier
4. Generating a comprehensive report with an overall signal, a forward-looking signal, a dedicated analyst recommendation spotlight, topic distribution, and highlighted tweets

### 1.3 Target Users

| User Persona | Use Case |
|---|---|
| **Retail investors** | Quick sentiment check before making a trade — "What's the buzz around TCS right now?" |
| **Financial analysts** | Supplement their research with real-time social sentiment data across sources |
| **Portfolio managers** | Monitor sentiment shifts across holdings and detect early warning signals |
| **Financial journalists** | Gauge market reaction to breaking news for reporting |
| **Trading desks** | Real-time sentiment pulse on a stock as a supplementary data point |
| **Fintech builders** | Integrate sentiment signals into trading dashboards, alerts, or bots via JSON export |

---

## 2. Goals and Success Metrics

### 2.1 Product Goals

1. **Signal Accuracy** — Produce sentiment signals that meaningfully correlate with short-term price direction (same-day or next-day)
2. **Noise Removal** — Remove at least 90% of bot, spam, and off-topic content before analysis
3. **Prediction Separation** — Correctly classify at least 85% of tweets as predictive vs. reactive
4. **Source Segmentation** — Provide distinct, useful signals per source tier (news, research analysts, influencers, retail)
5. **Speed** — Deliver a complete report within 60 seconds for a 100-tweet analysis
6. **Multilingual Coverage** — Accurately analyze tweets in English, Hindi, Hinglish, and other languages
7. **Actionable Output** — Every report includes a clear signal, a forward-looking signal, and an analyst recommendation (when analysts are configured)

### 2.2 Key Performance Indicators (KPIs)

| KPI | Target | Measurement |
|---|---|---|
| Bot/spam removal rate | > 90% of identifiable spam | Manual audit of flagged vs. unflagged samples |
| Off-topic tweet detection | > 85% precision | Compare LLM relevance labels against human-annotated sample |
| Sentiment classification accuracy | > 80% agreement with human labels | Blind annotation comparison on 200+ tweet sample |
| Direction classification accuracy | > 85% agreement with human labels | Blind annotation: predictive vs. reactive vs. recommendation |
| End-to-end latency (100 tweets) | < 60 seconds | Timed pipeline execution |
| Signal correlation with price movement | > 0.3 correlation coefficient | Post-hoc comparison of signal vs. next-day price change across 50+ runs |

---

## 3. User Experience

### 3.1 User Input

| Input | Required | Method | Description |
|---|---|---|---|
| **Company name** | Yes | Interactive prompt or CLI positional arg | The company to search for (e.g., "Tesla", "Reliance Industries") |
| **Ticker** | No | Interactive prompt or CLI `--ticker` flag | Stock ticker (e.g., TSLA, RELIANCE). Adds $TICKER and #TICKER to search. |
| **Additional keywords** | No | Interactive prompt or CLI `-k` flag | Extra search terms (e.g., "Elon Musk", "iPhone 17") |
| **Number of tweets** | No | Interactive prompt or CLI `-n` flag | How many tweets to fetch. Defaults to 100. |

The system supports two interaction modes:

- **Interactive mode** — Run with no arguments; the system prompts step by step
- **CLI mode** — Pass all arguments on the command line for scripting and automation

### 3.2 What the User Does NOT Configure

The following are managed internally and invisible to the end user:

- **News source accounts** — A curated list of financial news media Twitter handles (`news_sources.txt`)
- **Research analyst accounts** — A curated list of certified research analysts, portfolio advisors, and research firms (`analysts.txt`)
- **Influencer detection thresholds** — Algorithmic criteria for auto-detecting financial influencers
- **Spam detection rules** — Bot/spam heuristic weights and score cutoffs
- **LLM model and prompts** — The AI model (Qwen3-32B via Groq) and prompt engineering
- **API credentials** — Twitter and Groq API keys, configured via `.env`

### 3.3 Output

The system produces a structured signal report containing:

1. **Signal header** — Company name, ticker, and tweet count
2. **Overall signal** (Strong Buy → Strong Sell) derived from all tweets
3. **Sentiment breakdown** — Percentage of bullish, bearish, neutral, and mixed tweets
4. **Tweet direction breakdown** — How many tweets are predictive vs. reactive, and how many are explicit recommendations
5. **Forward-looking signal** — Signal computed only from predictive and recommendation tweets
6. **Analyst recommendation** (when research analysts are configured):
   - Overall analyst signal (all analyst tweets)
   - Predictive analyst signal (only forward-looking analyst tweets)
   - Sample size and verdict
7. **Topic distribution** — What people are talking about (earnings, product, market, etc.)
8. **Source mix** — How many tweets are news, opinion, or analysis
9. **Breakdown by source category** — Separate sentiment, signal, and predictive data for:
   - News & Media
   - Research Analysts
   - Influencers
   - Retail Investors
10. **Verdict** — Natural-language summary paragraph
11. **Top bullish tweets** — The most bullish reactions with AI reasoning
12. **Top bearish tweets** — The most bearish reactions with AI reasoning
13. **Disclaimer** — Reminder that this is sentiment analysis, not financial advice

Output format options:
- **Color-coded terminal report** (default) — For human consumption
- **Structured JSON** (`--json` flag) — For programmatic consumption and dashboard integration

---

## 4. System Architecture

### 4.1 Pipeline Overview

```
[Stage 1]          [Stage 2]          [Stage 3]            [Stage 4]            [Stage 5]          [Stage 6]
 Fetch Tweets  -->  Filter Spam  -->  AI Analysis    -->  Classify Sources --> Generate     -->  Export
 (Twitter API)      (Rule-based)      (Qwen3 via Groq)    (Config + Rules)    Signal             (JSON + CSV)
```

Each stage narrows the dataset and enriches it:

| Stage | Input | Output | Data Reduction |
|---|---|---|---|
| 1. Fetch | Search query | Raw tweets + author profiles | None (collection) |
| 2. Filter Spam | Raw tweets | Clean tweets | ~10-25% removed |
| 3. AI Analysis | Clean tweets | Relevant tweets with sentiment, direction, topic | ~5-15% removed |
| 4. Classify Sources | Relevant tweets | Bucketed tweets (news/research/influencer/investor) | None (categorization) |
| 5. Generate Signal | Bucketed + analyzed tweets | Signal report with direction breakdown | Aggregation |
| 6. Export | Signal report + all data | JSON file + CSV row | Persistence |

### 4.2 Stage 1 — Tweet Collection

**Module:** `twitter_client.py`
**External dependency:** Twitter/X API v2 (via Tweepy)

Responsibilities:
- Search recent tweets (last 7 days) matching the company name, ticker ($SYMBOL, #SYMBOL), and optional keywords using OR logic
- Exclude retweets at the API level
- Sort by relevancy (Twitter's ranking)
- Fetch author profile data: username, follower count, following count, tweet count, account age, verification status, bio, profile image
- Paginate automatically to collect the requested number
- Handle rate limiting gracefully

### 4.3 Stage 2 — Bot and Spam Filtering

**Module:** `tweet_filter.py`
**External dependencies:** None (rule-based)

Each tweet is assigned a **spam score (0-100)** based on weighted signals:

**Account-level signals:**

| Signal | Condition | Score |
|---|---|---|
| Very low followers | < 5 followers | +20 |
| Low followers | < 20 followers | +10 |
| Suspicious follow ratio | Following/followers > 50 | +20 |
| High follow ratio | Following/followers > 10 | +10 |
| No bio | Empty description | +10 |
| Default profile image | No custom avatar | +10 |
| Very new account | < 30 days old | +25 |
| New account | < 90 days old | +10 |
| Bot-like username | Ends with 6+ digits | +15 |
| Volume anomaly | 10K+ tweets but < 50 followers | +15 |

**Tweet content signals:**

| Signal | Condition | Score |
|---|---|---|
| Excessive hashtags | > 5 hashtags | +20 |
| Many hashtags | > 3 hashtags | +8 |
| Multiple URLs | > 2 URLs | +15 |
| Excessive mentions | > 4 @mentions | +15 |
| Thin content | < 10 chars after stripping URLs/hashtags/mentions | +15 |
| ALL CAPS | Entire text uppercase | +10 |
| Promotional language | "follow me", "check out my link", "use code", "DM me for", giveaway/prize language | +20 |

**Behavioral signals:**

| Signal | Condition | Score |
|---|---|---|
| Author flooding | Same author 3+ times in results | +5 per occurrence (max +25) |
| Near-duplicate text | > 85% similarity with another tweet | +25 |

Tweets at or above the threshold (default: 60) are removed.

### 4.4 Stage 3 — AI-Powered Analysis

**Module:** `llm_analyzer.py`
**External dependency:** Groq API (running Qwen3-32B)

This is the core intelligence layer. For each tweet, the LLM determines seven fields in a single pass:

**1. Relevance** — Is this tweet genuinely about the company/stock?

**2. Market sentiment:**
- **Bullish** — positive for the stock
- **Bearish** — negative for the stock
- **Neutral** — factual, no directional signal
- **Mixed** — contains both bullish and bearish elements

**3. Temporal direction (the key differentiator):**
- **Predictive** — forward-looking forecast or expectation ("I expect the stock to rally post-earnings")
- **Recommendation** — explicit buy/sell/hold advice or price target ("Buy HDFC Bank, target 1800")
- **Reactive** — reports or comments on past events ("Nifty down 100 points today", "Q3 results beat estimates")

This classification is critical because:
- An analyst tweeting "Nifty down 200 points" is **reactive + neutral** — just reporting what happened
- The same analyst tweeting "Expect Nifty to bounce back, buy on dips" is **predictive + bullish** — an actual forecast
- Without direction classification, both would be treated equally, diluting the predictive signal

**4. Topic** — What aspect of the company: earnings, product, management, legal, market, partnership, competition, workforce, or other

**5. Tweet type** — news (reporting facts), opinion (personal view), or analysis (reasoned assessment)

**6. Confidence** — high, medium, or low

**7. Reason** — One-sentence explanation of the classification

**Batching strategy:** Tweets are sent in batches of 25 per API call. Each batch returns a structured JSON array. Up to 3 retries with exponential backoff per batch. If all retries fail, conservative fallback marks tweets as relevant + neutral + reactive.

### 4.5 Stage 4 — Source Classification

**Module:** `source_classifier.py`
**External dependencies:** None

Classifies each tweet's author into one of four tiers:

**News & Media (configuration-driven)**
- Matched by username against `news_sources.txt`
- Intended for verified financial news outlets (e.g., moneycontrolcom, ETNOWlive, livemint)

**Research Analysts (configuration-driven)**
- Matched by username against `analysts.txt`
- Intended for SEBI-registered research analysts, portfolio advisors, brokerage research desks (e.g., PLIndiaOnline, AngelOne, ICICI_Direct)
- Their collective sentiment is surfaced as the **Analyst Recommendation** in the report

**Influencers (algorithm-driven)**
An author is classified as an influencer if any of:
- Follower count >= 10,000
- Verified account with >= 5,000 followers
- Follower-to-following ratio >= 3.0 with >= 5,000 followers

**Retail Investors (default)**
All authors not matching the above three categories.

**Why four tiers?**
A research analyst's "Buy, target 4500" carries fundamentally different weight than a retail investor's "stock going to moon." News coverage sets the narrative. Influencers amplify sentiment. Retail investors represent crowd mood. Seeing each layer separately gives a multi-dimensional view of market sentiment.

### 4.6 Stage 5 — Signal Generation

**Module:** `signal_generator.py`
**External dependencies:** None

Aggregates all per-tweet AI analysis into a structured signal report.

**Signal scale:**

| Bullish Tweet % | Signal | Direction |
|---|---|---|
| 70-100% | Strong Buy | Bullish |
| 55-69% | Buy | Bullish |
| 40-54% | Hold | Neutral |
| 25-39% | Sell | Bearish |
| 0-24% | Strong Sell | Bearish |

**Three signal computations:**

1. **Overall signal** — computed from all relevant tweets
2. **Forward-looking signal** — computed only from predictive + recommendation tweets (reactive tweets excluded)
3. **Analyst recommendation signal** — computed from research analyst tweets, with a separate predictive-only view

**Per-category breakdown:**
Each source tier (news, research, influencer, investor) gets its own sentiment breakdown, signal, and predictive tweet stats.

**Verdict generation:**
Natural-language paragraphs generated from sentiment distribution with template-driven logic that varies tone based on data (strongly bullish → divided → bearish).

**Highlights:**
The top 5 most bullish and top 5 most bearish tweets are surfaced with the AI's reasoning, sorted by engagement (likes).

### 4.7 Stage 6 — Data Export

**Module:** `exporter.py`
**External dependencies:** None

Every run persists results to the `runs/` directory in two formats:

**JSON export (one file per run):**
- Filename: `{ticker}_{timestamp}.json`
- Contains: metadata, all pipeline stats, full signal report, every relevant tweet with sentiment, direction, topic, source category, confidence, and AI reasoning
- Structured for database import (Streamlit dashboards, SQL, etc.)

**CSV summary (one row per run, appended):**
- File: `runs/summary.csv`
- Key metrics per run: company, ticker, tweet counts, sentiment percentages, predictive/reactive counts, forward-looking signal, overall signal, analyst signal, analyst predictive signal, top topic, verdict
- 32 columns for comprehensive cross-company comparison

---

## 5. Technical Requirements

### 5.1 External Service Dependencies

| Service | Purpose | Tier Required | Rate Limits |
|---|---|---|---|
| **Twitter/X API v2** | Tweet search + user data | Free tier (500K reads/month) or Basic ($100/month) | 450 requests/15 min |
| **Groq API** | LLM inference (Qwen3-32B) | Free tier available | ~30 requests/minute on free tier |

### 5.2 Python Dependencies

| Package | Version | Purpose |
|---|---|---|
| `tweepy` | >= 4.14.0 | Twitter API v2 client with pagination and rate-limit handling |
| `groq` | >= 0.12.0 | Groq API client for LLM inference |
| `python-dotenv` | >= 1.0.0 | Environment variable management from `.env` files |
| `colorama` | >= 0.4.6 | Cross-platform terminal color output |

### 5.3 Configuration

| Configuration | Location | Managed By |
|---|---|---|
| Twitter Bearer Token | `.env` (`TWITTER_BEARER_TOKEN`) | Ops/Engineering |
| Groq API Key | `.env` (`GROQ_API_KEY`) | Ops/Engineering |
| News source handles | `news_sources.txt` | Operations team |
| Research analyst handles | `analysts.txt` | Operations team |
| Spam threshold, influencer thresholds | Source code constants | Engineering |

### 5.4 System Requirements

- Python 3.10+
- Internet connectivity (Twitter API + Groq API)
- Terminal with color support (for formatted output; JSON mode works without)

---

## 6. Data Flow Diagram

```
User Input (company name, ticker, keywords, num tweets)
        |
        v
+-------------------+
| Twitter API v2    |  --> Fetches N tweets + author profile data
+-------------------+      Filters: English, no retweets, sorted by relevancy
        |
        | Raw tweets (N)
        v
+-------------------+
| Spam/Bot Filter   |  --> Rule-based scoring (0-100 per tweet)
| (tweet_filter.py) |      Removes: bots, spam, duplicates, promoters
+-------------------+
        |
        | Clean tweets (N - spam)
        v
+-------------------+
| AI Analyzer       |  --> Qwen3-32B via Groq (batches of 25)
| (llm_analyzer.py) |      Determines: relevance, sentiment, direction,
+-------------------+      topic, is_news, confidence, reason
        |
        | Relevant tweets with 7-field AI classification
        v
+------------------------+
| Source Classifier      |  --> News (config), Research (config),
| (source_classifier.py) |     Influencers (algorithm), Retail (default)
+------------------------+
        |
        | Categorized + analyzed tweets
        v
+------------------------+
| Signal Generator       |  --> Overall signal + Forward-looking signal
| (signal_generator.py)  |      Analyst recommendation (overall + predictive)
+------------------------+      Per-category breakdown, verdict, highlights
        |
        v
+-------------------+
| Exporter          |  --> Saves to runs/{ticker}_{timestamp}.json
| (exporter.py)     |      Appends summary row to runs/summary.csv
+-------------------+
        |
        v
  Signal Report (terminal or JSON) + Saved Data Files
```

---

## 7. The Prediction vs. Fact Problem

### 7.1 Why It Matters

Consider a scenario where an analyst tweets three times about TCS:

1. "TCS Q3 results: revenue up 8% YoY, beat estimates" — **reactive + bullish** (reporting good news)
2. "TCS stock down 2% in early trade" — **reactive + neutral** (reporting price movement)
3. "We maintain Buy on TCS, revised target 4500" — **recommendation + bullish** (actual prediction)

Without direction classification, tweets 1 and 2 would be weighted equally with tweet 3. Tweet 2 might even be misclassified as bearish (stock went down), when it's simply a factual observation. Only tweet 3 represents the analyst's actual forward-looking view.

### 7.2 How Stock Sentimeter Solves This

The LLM classifies every tweet into one of three directions:

- **Predictive** — forward-looking forecasts, expectations, outlook
- **Recommendation** — explicit buy/sell/hold, price targets
- **Reactive** — reporting or commenting on past events

The signal generator then computes:

- **Overall signal** — uses all tweets (represents current market mood including reactions)
- **Forward-looking signal** — uses only predictive + recommendation tweets (represents expected direction)
- **Analyst predictive signal** — uses only forward-looking tweets from configured research analysts (the expert outlook)

The LLM prompt includes explicit examples to calibrate the model:
- "Nifty down 200 points today" → REACTIVE + NEUTRAL
- "I think Nifty will bounce back strongly" → PREDICTIVE + BULLISH
- "Buy HDFC Bank, target 1800" → RECOMMENDATION + BULLISH

### 7.3 Limitations

- The LLM's direction classification is not perfect — ambiguous tweets like "Great results, stock should do well" blur the line between reactive and predictive
- Some reactive tweets carry implicit forward-looking sentiment ("Results were terrible" implies bearish outlook) — these are captured by the sentiment field but classified as reactive by direction
- The system does not weight recommendations more heavily than predictions; both are treated equally in the forward-looking signal

---

## 8. Assumptions and Constraints

### 8.1 Assumptions

1. **Twitter as primary data source** — Twitter/X is where real-time financial commentary happens publicly. The product does not currently analyze other platforms (Reddit, StockTwits, Telegram, etc.).
2. **Recency window** — Twitter API free/basic tier limits searches to the **last 7 days**. Best suited for recent-news sentiment, not historical analysis.
3. **English search, multilingual analysis** — Search uses `lang:en`, but the LLM understands tweets in any language that appears in results.
4. **Analyst list completeness** — The quality of the Analyst Recommendation depends on the completeness of `analysts.txt`. An unlisted analyst will be classified as an influencer or retail investor.
5. **News list completeness** — Similarly, unlisted news outlets will be auto-classified based on follower heuristics.
6. **Groq availability** — Conservative fallback (mark all as relevant + neutral + reactive) if Groq is down.

### 8.2 Constraints

1. **Twitter API rate limits** — 450 search requests per 15-minute window on free tier.
2. **Groq free tier limits** — ~30 requests/minute. A 100-tweet analysis (4 batches) completes comfortably; 500 tweets (20 batches) may hit limits.
3. **7-day search window** — Cannot analyze sentiment around events older than a week on free/basic tier.
4. **No price data integration** — The tool analyzes sentiment only. It does not fetch actual stock prices, charts, or financial data. Signal correlation with price movement requires external validation.

---

## 9. Future Roadmap

The following capabilities are out of scope for v1.0 but identified for future iterations:

### 9.1 Phase 2 — Enhanced Analysis

| Feature | Description | Rationale |
|---|---|---|
| **Engagement-weighted signals** | Weight tweets by likes/retweets — a tweet with 10K likes should matter more than one with 2 | Prevents low-engagement tweets from skewing the signal |
| **Temporal tracking** | Track how sentiment shifts hour by hour after a news event | Detects if initial bullishness fades or bearishness deepens |
| **Aspect-based sentiment** | Break down sentiment by aspect: earnings quality, management confidence, product outlook | "Good earnings but bad guidance" has different implications per aspect |
| **Price data integration** | Fetch actual stock price alongside sentiment for correlation | Enables signal validation and back-testing |

### 9.2 Phase 3 — Multi-Platform and Scale

| Feature | Description | Rationale |
|---|---|---|
| **StockTwits integration** | Analyze posts from StockTwits, a finance-specific social platform | Higher signal-to-noise ratio for stock discussion |
| **Reddit integration** | Analyze r/wallstreetbets, r/IndianStreetBets, company-specific subreddits | Retail investor sentiment hub |
| **News article analysis** | Analyze full news articles, not just tweets | Deeper context than 280-character tweets |
| **Web dashboard** | Browser-based UI with charts, comparison views, historical trends | Enables team-wide access and non-technical users |
| **Alerting** | Notify when sentiment crosses a threshold (e.g., sudden bearish spike) | Real-time monitoring for traders |

### 9.3 Phase 4 — Intelligence

| Feature | Description | Rationale |
|---|---|---|
| **Back-testing engine** | Compare historical signals against actual price movements | Validates and improves signal quality |
| **Portfolio sentiment** | Monitor multiple stocks simultaneously, aggregate portfolio-level sentiment | For portfolio managers tracking holdings |
| **Comparison mode** | Compare sentiment between two companies side by side | Competitive analysis and sector comparison |
| **LLM-generated research note** | Have the AI synthesize all tweets into a paragraph-form research note | More natural and publishable output |

---

## 10. Appendix

### 10.1 Project Structure

```
stock_sentimeter/
├── main.py                 # CLI entry point and pipeline orchestrator
├── twitter_client.py       # Twitter API v2 wrapper (Stage 1)
├── tweet_filter.py         # Rule-based bot/spam detection (Stage 2)
├── llm_analyzer.py         # Qwen3 via Groq — relevance + sentiment + direction (Stage 3)
├── source_classifier.py    # Source categorization (Stage 4)
├── signal_generator.py     # Signal generation and report formatting (Stage 5)
├── exporter.py             # JSON + CSV export (Stage 6)
├── runs/                   # Auto-generated run data (JSON per run + summary CSV)
├── news_sources.txt        # Curated list of financial news Twitter handles
├── analysts.txt            # Curated list of research analyst / advisor handles
├── requirements.txt        # Python package dependencies
├── .env.example            # Template for API credentials
├── LICENSE                 # MIT License
├── README.md               # Setup and usage instructions
└── PRD.md                  # This document
```

### 10.2 Example Usage

```bash
# Interactive mode
python main.py

# Indian blue-chip with ticker
python main.py "Reliance Industries" --ticker RELIANCE -n 300

# US tech stock with extra keywords
python main.py "Apple" --ticker AAPL -k "iPhone" "Tim Cook" -n 200

# JSON output for pipeline integration
python main.py "Tesla" --ticker TSLA --json

# With stricter spam filtering
python main.py "Infosys" --ticker INFY --spam-threshold 40
```

### 10.3 Example Report Sections

```
============================================================
  STOCK SIGNAL: RELIANCE INDUSTRIES ($RELIANCE)
============================================================

  Tweets Analyzed : 187
  Signal          : Buy (BULLISH)

  Sentiment Breakdown:
    Bullish  : 58.3%
    Bearish  : 22.5%
    Neutral  : 15.0%
    Mixed    : 4.3%

  Tweet Direction:
    Predictive (forward-looking) : 72  (18 explicit recommendations)
    Reactive (reporting past)    : 115
    Forward-Looking Signal       : Strong Buy  (Bullish: 73.6%, Bearish: 12.5%)

============================================================
  ANALYST RECOMMENDATION
============================================================
  Overall Signal : Buy (BULLISH) — from 14 analyst tweets
  All tweets     : Bullish 64.3%  |  Bearish 14.3%
  Predictions    : Strong Buy — Bullish 80.0%, Bearish 10.0%  (10 forward-looking tweets)
  Analysts recommend BUY — 65% bullish across 14 analyst tweets.

============================================================
  BREAKDOWN BY SOURCE
============================================================

  [NEWS & MEDIA]  (28 tweets)
    Bullish: 42.9%  |  Bearish: 25.0%  |  Neutral: 32.1%
    Signal: Hold
    Predictions (8): Buy — Bullish 62.5%, Bearish 12.5%
    News coverage is mostly neutral — factual reporting dominates.

  [RESEARCH ANALYSTS]  (14 tweets)
    Bullish: 64.3%  |  Bearish: 14.3%  |  Neutral: 21.4%
    Signal: Buy
    Predictions (10): Strong Buy — Bullish 80.0%, Bearish 10.0%
    Analysts recommend BUY — 65% bullish across 14 analyst tweets.

  [INFLUENCERS]  (31 tweets)
    Bullish: 61.3%  |  Bearish: 22.6%  |  Neutral: 12.9%
    Signal: Buy
    Predictions (15): Buy — Bullish 66.7%, Bearish 13.3%
    Influencers are optimistic — 61% bullish.

  [RETAIL INVESTORS]  (114 tweets)
    Bullish: 57.9%  |  Bearish: 24.6%  |  Neutral: 12.3%
    Signal: Buy
    Predictions (39): Buy — Bullish 64.1%, Bearish 17.9%
    Retail investors are excited — 58% bullish from 114 tweets.

------------------------------------------------------------
  VERDICT
------------------------------------------------------------
  Sentiment leans bullish for Reliance Industries. 58% of tweets
  are bullish while 23% are bearish. General optimism, but not
  universal conviction. Based on 187 tweets analyzed by AI.

============================================================
  DISCLAIMER: This is sentiment analysis, not financial advice.
  Do not make investment decisions based solely on this signal.
============================================================
```

### 10.4 Glossary

| Term | Definition |
|---|---|
| **Signal** | A summary rating (Strong Buy to Strong Sell) derived from the percentage of bullish tweets |
| **Forward-looking signal** | Signal computed only from predictive and recommendation tweets, excluding reactive ones |
| **Predictive tweet** | A tweet that makes a forecast, expresses an expectation, or implies a future outlook |
| **Reactive tweet** | A tweet that reports or comments on something that already happened |
| **Recommendation tweet** | A tweet that explicitly advises buy/sell/hold or gives a price target |
| **Bullish** | Positive market sentiment — expected price increase |
| **Bearish** | Negative market sentiment — expected price decrease |
| **Research analyst** | A professional investment advisor or research firm whose Twitter handle is configured in `analysts.txt` |
| **Influencer** | A Twitter account with significant financial reach, auto-detected by follower count and ratio |
| **Spam score** | A 0-100 numeric value indicating the likelihood a tweet is spam or from a bot |
| **Topic** | The business aspect a tweet discusses: earnings, product, management, legal, market, partnership, competition, workforce |
| **Batch** | A group of 25 tweets sent together to the LLM in a single API call |
