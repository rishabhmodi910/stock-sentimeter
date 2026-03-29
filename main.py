import argparse
import json
import os
import sys

from dotenv import load_dotenv
from colorama import init as colorama_init, Fore, Style

from twitter_client import TwitterClient
from tweet_filter import TweetFilter
from source_classifier import SourceClassifier
from llm_analyzer import LLMAnalyzer
from signal_generator import SignalGenerator
from exporter import export_run


def main():
    colorama_init()
    load_dotenv()

    parser = argparse.ArgumentParser(
        description="Analyze Twitter/X sentiment about a company and predict stock direction."
    )
    parser.add_argument("company", nargs="?", default=None,
                        help="Company name to search for")
    parser.add_argument(
        "--ticker", default=None,
        help="Stock ticker symbol (e.g. AAPL, RELIANCE, TSLA)",
    )
    parser.add_argument(
        "-n", "--num-tweets", type=int, default=None,
        help="Number of tweets to analyze (default: 100)",
    )
    parser.add_argument(
        "-k", "--keywords", nargs="*", default=None,
        help="Additional keywords (e.g. product names, CEO name)",
    )
    parser.add_argument(
        "--json", dest="json_output", action="store_true",
        help="Output raw JSON instead of formatted report",
    )
    parser.add_argument(
        "--no-filter", dest="no_filter", action="store_true",
        help="Disable bot/spam filtering",
    )
    parser.add_argument(
        "--spam-threshold", type=int, default=60,
        help="Spam score threshold 0-100 (default: 60)",
    )
    args = parser.parse_args()

    # --- Interactive prompts ---

    if not args.company:
        args.company = _prompt("Enter company name: ", required=True)

    if args.ticker is None:
        t = _prompt("Stock ticker symbol (e.g. AAPL, or Enter to skip): ")
        args.ticker = t.upper() if t else None

    if args.keywords is None:
        kw = _prompt("Additional keywords (comma-separated, or Enter to skip): ")
        args.keywords = [k.strip() for k in kw.split(",") if k.strip()] if kw else []

    if args.num_tweets is None:
        n = _prompt("Number of tweets to analyze [100]: ")
        args.num_tweets = int(n) if n.isdigit() else 100

    # --- API key validation ---

    bearer_token = os.getenv("TWITTER_BEARER_TOKEN")
    if not bearer_token or bearer_token == "your_bearer_token_here":
        print(f"{Fore.RED}Error: TWITTER_BEARER_TOKEN not set.{Style.RESET_ALL}")
        print("1. Get a Bearer Token from https://developer.x.com/en/portal/dashboard")
        print("2. Copy .env.example to .env and paste your token there.")
        sys.exit(1)

    groq_api_key = os.getenv("GROQ_API_KEY")
    if not groq_api_key or groq_api_key == "your_groq_api_key_here":
        print(f"{Fore.RED}Error: GROQ_API_KEY not set.{Style.RESET_ALL}")
        print("1. Get a free API key from https://console.groq.com/keys")
        print("2. Add it to your .env file.")
        sys.exit(1)

    # --- Build search query ---

    search_terms = [args.company]
    if args.ticker:
        search_terms.append(f"${args.ticker}")
        search_terms.append(f"#{args.ticker}")
    if args.keywords:
        search_terms.extend(args.keywords)
    query = " OR ".join(f'"{term}"' for term in search_terms)

    ticker_display = f" (${args.ticker})" if args.ticker else ""
    print(f"\n{Fore.CYAN}Company:{Style.RESET_ALL} {args.company}{ticker_display}")
    print(f"{Fore.CYAN}Search query:{Style.RESET_ALL} {query}")
    print(f"{Fore.CYAN}Max tweets:{Style.RESET_ALL} {args.num_tweets}\n")

    # --- Fetch tweets ---

    twitter = TwitterClient(bearer_token)
    try:
        tweets = twitter.search_tweets(query, max_results=args.num_tweets)
    except Exception as e:
        print(f"{Fore.RED}Twitter API error: {e}{Style.RESET_ALL}")
        sys.exit(1)

    if not tweets:
        print(f"{Fore.YELLOW}No tweets found for '{args.company}'. Try different keywords.{Style.RESET_ALL}")
        sys.exit(0)

    print(f"{Fore.GREEN}Found {len(tweets)} tweets.{Style.RESET_ALL}")

    # --- Bot / spam filtering ---

    filter_stats = None
    if not args.no_filter:
        print(f"{Fore.CYAN}Filtering bots and spam (threshold: {args.spam_threshold})...{Style.RESET_ALL}")
        tweet_filter = TweetFilter(threshold=args.spam_threshold)
        filter_result = tweet_filter.filter_tweets(tweets)
        filter_stats = filter_result["stats"]

        print(colorize_report(tweet_filter.format_filter_report(filter_stats)))

        tweets_to_analyze = filter_result["clean_tweets"]
        if not tweets_to_analyze:
            print(f"{Fore.YELLOW}All tweets were filtered as spam/bot.{Style.RESET_ALL}")
            sys.exit(0)
    else:
        tweets_to_analyze = tweets

    # --- LLM-based relevance filtering + sentiment analysis ---

    print(f"\n{Fore.CYAN}Analyzing tweets with AI (Qwen via Groq)...{Style.RESET_ALL}")
    print(f"{Fore.CYAN}Relevance filtering + stock sentiment in one pass.{Style.RESET_ALL}\n")

    llm = LLMAnalyzer(api_key=groq_api_key)
    llm_result = llm.analyze(args.company, args.ticker, tweets_to_analyze)

    print(colorize_report(LLMAnalyzer.format_relevance_report(llm_result["stats"])))

    relevant_tweets = llm_result["relevant_tweets"]
    if not relevant_tweets:
        print(f"{Fore.YELLOW}No relevant tweets found about '{args.company}' after AI filtering.{Style.RESET_ALL}")
        sys.exit(0)

    # --- Classify by source type ---

    news_names = _load_config("news_sources.txt")
    analyst_names = _load_config("analysts.txt")
    classifier = SourceClassifier(
        news_usernames=news_names,
        research_usernames=analyst_names,
    )
    classification = classifier.classify(relevant_tweets)

    print(colorize_report(classifier.format_classification_report(classification["summary"])))

    print(f"\n{Fore.GREEN}Aggregating results for {len(relevant_tweets)} relevant tweets...{Style.RESET_ALL}\n")

    analysis = LLMAnalyzer.aggregate_categorized(classification["buckets"])

    # --- Generate signal report ---

    generator = SignalGenerator()
    report = generator.generate(args.company, args.ticker, analysis)

    if args.json_output:
        print(json.dumps(report, indent=2))
    else:
        formatted = generator.format_report(report)
        print(colorize_report(formatted))

    # --- Export results ---

    paths = export_run(
        company=args.company,
        ticker=args.ticker,
        query=query,
        num_requested=args.num_tweets,
        tweets_fetched=tweets,
        filter_stats=filter_stats,
        llm_stats=llm_result["stats"],
        classification_summary=classification["summary"],
        relevant_tweets=relevant_tweets,
        report=report,
    )

    print(f"\n{Fore.GREEN}Results saved:{Style.RESET_ALL}")
    print(f"  JSON : {paths['json_path']}")
    print(f"  CSV  : {paths['csv_path']}")


def _prompt(message: str, required: bool = False) -> str:
    while True:
        value = input(f"{Fore.YELLOW}{message}{Style.RESET_ALL}").strip()
        if value or not required:
            return value
        print(f"{Fore.RED}  This field is required.{Style.RESET_ALL}")


def _load_config(filename: str) -> list[str]:
    """Load a list of usernames from a config file (one per line, # comments)."""
    config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)
    names = []
    try:
        with open(config_path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    names.append(line)
    except FileNotFoundError:
        pass
    return names


def colorize_report(report: str) -> str:
    lines = report.split("\n")
    colored = []
    for line in lines:
        if line.startswith("="):
            colored.append(f"{Fore.CYAN}{line}{Style.RESET_ALL}")
        elif "STOCK SIGNAL:" in line:
            colored.append(f"{Fore.CYAN}{Style.BRIGHT}{line}{Style.RESET_ALL}")
        elif line.strip().startswith("VERDICT"):
            colored.append(f"{Fore.YELLOW}{Style.BRIGHT}{line}{Style.RESET_ALL}")
        elif line.strip().startswith("DISCLAIMER"):
            colored.append(f"{Fore.RED}{line}{Style.RESET_ALL}")
        elif "TOP BULLISH" in line:
            colored.append(f"{Fore.GREEN}{Style.BRIGHT}{line}{Style.RESET_ALL}")
        elif "TOP BEARISH" in line:
            colored.append(f"{Fore.RED}{Style.BRIGHT}{line}{Style.RESET_ALL}")
        elif line.strip().startswith("TWEET QUALITY"):
            colored.append(f"{Fore.MAGENTA}{Style.BRIGHT}{line}{Style.RESET_ALL}")
        elif line.strip().startswith("AI RELEVANCE"):
            colored.append(f"{Fore.MAGENTA}{Style.BRIGHT}{line}{Style.RESET_ALL}")
        elif line.strip().startswith("SOURCE CLASSIFICATION"):
            colored.append(f"{Fore.MAGENTA}{Style.BRIGHT}{line}{Style.RESET_ALL}")
        elif line.strip().startswith("BREAKDOWN BY SOURCE"):
            colored.append(f"{Fore.MAGENTA}{Style.BRIGHT}{line}{Style.RESET_ALL}")
        elif "Off-topic removed" in line:
            colored.append(f"{Fore.RED}{line}{Style.RESET_ALL}")
        elif "Relevant to" in line:
            colored.append(f"{Fore.GREEN}{line}{Style.RESET_ALL}")
        elif "Tweet Direction:" in line:
            colored.append(f"{Fore.MAGENTA}{Style.BRIGHT}{line}{Style.RESET_ALL}")
        elif "Predictive" in line and "forward-looking" in line:
            colored.append(f"{Fore.CYAN}{line}{Style.RESET_ALL}")
        elif "Forward-Looking Signal" in line:
            colored.append(f"{Fore.CYAN}{Style.BRIGHT}{line}{Style.RESET_ALL}")
        elif "Predictions" in line and ":" in line:
            colored.append(f"{Fore.CYAN}{line}{Style.RESET_ALL}")
        elif "ANALYST RECOMMENDATION" in line:
            colored.append(f"{Fore.GREEN}{Style.BRIGHT}{line}{Style.RESET_ALL}")
        elif line.strip().startswith("[NEWS"):
            colored.append(f"{Fore.YELLOW}{Style.BRIGHT}{line}{Style.RESET_ALL}")
        elif line.strip().startswith("[RESEARCH"):
            colored.append(f"{Fore.GREEN}{Style.BRIGHT}{line}{Style.RESET_ALL}")
        elif line.strip().startswith("[INFLUENCER"):
            colored.append(f"{Fore.CYAN}{Style.BRIGHT}{line}{Style.RESET_ALL}")
        elif line.strip().startswith("[RETAIL"):
            colored.append(f"{Fore.BLUE}{Style.BRIGHT}{line}{Style.RESET_ALL}")
        elif "Flagged as spam" in line:
            colored.append(f"{Fore.RED}{line}{Style.RESET_ALL}")
        elif "Clean tweets kept" in line:
            colored.append(f"{Fore.GREEN}{line}{Style.RESET_ALL}")
        elif "Signal" in line and ":" in line:
            if "Strong Buy" in line or "Buy" in line:
                colored.append(f"{Fore.GREEN}{Style.BRIGHT}{line}{Style.RESET_ALL}")
            elif "Strong Sell" in line or "Sell" in line:
                colored.append(f"{Fore.RED}{Style.BRIGHT}{line}{Style.RESET_ALL}")
            else:
                colored.append(f"{Fore.YELLOW}{line}{Style.RESET_ALL}")
        elif line.startswith("-"):
            colored.append(f"{Fore.CYAN}{line}{Style.RESET_ALL}")
        elif "Bullish" in line and ":" in line:
            colored.append(f"{Fore.GREEN}{line}{Style.RESET_ALL}")
        elif "Bearish" in line and ":" in line:
            colored.append(f"{Fore.RED}{line}{Style.RESET_ALL}")
        else:
            colored.append(line)
    return "\n".join(colored)


if __name__ == "__main__":
    main()
