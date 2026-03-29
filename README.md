# Stock Sentimeter

Scans Twitter/X for real-time public reaction to company news and generates an AI-powered **stock sentiment signal** — bullish, bearish, or neutral — with a clear separation of **predictions vs. facts**.

## What It Does

Given a company name (and optionally a ticker), Stock Sentimeter:

1. Fetches recent tweets about the company from Twitter/X
2. Filters out bots, spam, and promotional junk
3. Uses an LLM (Qwen3 via Groq) to determine if each tweet is relevant and classify its **market sentiment** (bullish / bearish / neutral / mixed)
4. Classifies each tweet's **temporal direction** — is it a forward-looking prediction/recommendation, or reporting something that already happened?
5. Identifies what **topic** each tweet is about (earnings, product, management, legal, market, etc.)
6. Distinguishes **news** from **opinion** from **analysis**
7. Classifies sources into **news agencies** (configured), **research analysts** (configured), **influencers** (auto-detected), and **retail investors** (everyone else)
8. Generates a signal (Strong Buy → Strong Sell) with:
   - A **Forward-Looking Signal** based only on predictive tweets
   - A dedicated **Analyst Recommendation** spotlight with separate prediction vs. overall sentiment
   - Full breakdown by source type, topic, and tweet direction

## Predictions vs. Facts

A key challenge with sentiment analysis is distinguishing between:

- **"Nifty down 100 points"** — just reporting what happened (reactive, neutral)
- **"I expect Nifty to rally next week"** — a forward-looking prediction (predictive, bullish)
- **"Buy TCS, target 4500"** — an explicit recommendation (recommendation, bullish)

Stock Sentimeter's AI classifies every tweet into one of three directions:

| Direction | Meaning | Example |
|---|---|---|
| **Predictive** | Forward-looking forecast or expectation | "I expect the stock to rally post-earnings" |
| **Recommendation** | Explicit buy/sell/hold advice or price target | "Buy HDFC Bank, target 1800" |
| **Reactive** | Reporting or commenting on past events | "TCS Q3 results beat estimates" |

The **Forward-Looking Signal** and **Analyst Recommendation** use only predictive and recommendation tweets, so factual recaps don't dilute the actual outlook.

## Setup

### 1. Get API Keys

**Twitter/X API:**
1. Go to the [X Developer Portal](https://developer.x.com/en/portal/dashboard)
2. Create a project and app
3. Generate a **Bearer Token**

**Groq API:**
1. Go to [Groq Console](https://console.groq.com/keys)
2. Create a free API key

### 2. Configure environment

```bash
cp .env.example .env
```

Open `.env` and paste both keys.

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. (Optional) Configure news sources and analysts

Add known financial news Twitter handles to `news_sources.txt`, one per line:

```
moneycontrolcom
NDTVProfitIndia
ETNOWlive
ETMarkets
CNBCTV18Live
livemint
```

Add known research analysts and investment advisors to `analysts.txt`:

```
PLIndiaOnline
AngelOne
PrakashGaba
MotilalOswalLtd
hdfcsec
ICICI_Direct
```

When research analyst handles are configured, the report includes a dedicated **Analyst Recommendation** section that separates their forward-looking predictions from factual recaps, giving you the expert signal without noise.

## Usage

### Interactive mode

```bash
python main.py
```

### CLI mode

```bash
# Basic — company name only
python main.py "Tesla"

# With ticker symbol (adds $TSLA and #TSLA to search)
python main.py "Tesla" --ticker TSLA -n 200

# Indian stock
python main.py "Reliance Industries" --ticker RELIANCE -n 300

# With extra keywords
python main.py "Apple" --ticker AAPL -k "iPhone" "Tim Cook" -n 200

# JSON output
python main.py "Tesla" --ticker TSLA --json

# Stricter spam filtering
python main.py "Infosys" --ticker INFY --spam-threshold 40
```

### All CLI flags

| Flag | Short | Description |
|---|---|---|
| `company` | | Company name (positional) |
| `--ticker` | | Stock ticker symbol (e.g. AAPL, TSLA, RELIANCE) |
| `--num-tweets` | `-n` | Number of tweets to fetch (default: 100) |
| `--keywords` | `-k` | Additional search keywords |
| `--json` | | Output raw JSON instead of formatted report |
| `--no-filter` | | Skip bot/spam filtering |
| `--spam-threshold` | | Spam score cutoff, 0-100 (default: 60) |

## How It Works

```
Fetch Tweets → Filter Spam → AI Analysis → Classify Sources → Generate Signal → Export
```

1. **Fetch** — Uses Twitter API v2 to find recent tweets matching the company name, ticker ($AAPL, #AAPL), and keywords.
2. **Filter Spam** — Rule-based scoring flags bots, spam accounts, and promotional content.
3. **AI Analysis** — Qwen3 (via Groq) determines relevance and classifies each tweet's market sentiment (bullish/bearish/neutral/mixed), temporal direction (predictive/recommendation/reactive), topic (earnings/product/legal/etc.), and type (news/opinion/analysis).
4. **Classify Sources** — Segments authors into news agencies (from config), research analysts (from config), influencers (auto-detected), and retail investors.
5. **Generate Signal** — Aggregates everything into a signal (Strong Buy to Strong Sell) with:
   - **Overall Signal** — based on all tweets
   - **Forward-Looking Signal** — based only on predictive and recommendation tweets
   - **Analyst Recommendation** — research analyst signal with separate prediction vs. overall view
   - Per-source breakdown, topic distribution, and highlighted tweets
6. **Export** — Saves full results to JSON and appends summary row to CSV.

## Signal Scale

| Bullish Tweet % | Signal | Direction |
|---|---|---|
| 70-100% | Strong Buy | Bullish |
| 55-69% | Buy | Bullish |
| 40-54% | Hold | Neutral |
| 25-39% | Sell | Bearish |
| 0-24% | Strong Sell | Bearish |

The signal is computed twice: once for **all tweets** and once for **forward-looking tweets only** (predictions + recommendations). The forward-looking signal is a better indicator of expected price movement, while the overall signal reflects current market mood.

## Source Classification

| Category | How Identified | Config File |
|---|---|---|
| News & Media | Configured usernames | `news_sources.txt` |
| Research Analysts | Configured usernames | `analysts.txt` |
| Influencers | Auto-detected (10k+ followers, high ratio, verified) | — |
| Retail Investors | Everyone else | — |

## Data Export

Every run automatically saves to the `runs/` directory:

- **JSON** — Full data dump per run (all tweets with sentiment, direction, topic, source type, and the complete signal report)
- **CSV** — One summary row per run appended to `runs/summary.csv` for easy cross-company comparison. Includes columns for predictive/reactive tweet counts, forward-looking signal, and analyst predictive signal.

## Project Structure

```
stock_sentimeter/
├── main.py                 # CLI entry point and pipeline orchestrator
├── twitter_client.py       # Twitter API v2 wrapper
├── tweet_filter.py         # Rule-based bot/spam detection
├── llm_analyzer.py         # Qwen3 via Groq — relevance + sentiment + direction
├── source_classifier.py    # Source categorization (news/research/influencer/investor)
├── signal_generator.py     # Signal generation and report formatting
├── exporter.py             # JSON + CSV export
├── runs/                   # Auto-generated run data
├── news_sources.txt        # Curated news agency Twitter handles
├── analysts.txt            # Curated research analyst / advisor handles
├── requirements.txt        # Python dependencies
├── .env.example            # Template for API credentials
├── LICENSE                 # MIT License
└── README.md               # This file
```

## Disclaimer

This tool performs **sentiment analysis**, not financial analysis. The signals it produces are based on public Twitter discussion and should **not** be used as the sole basis for investment decisions. Always do your own research and consult a qualified financial advisor.
