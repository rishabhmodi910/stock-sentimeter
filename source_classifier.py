class SourceClassifier:
    """
    Classifies tweets into four buckets:
      - news       : Configured news agency / financial media accounts
      - research   : Configured professional investment advisors and research analysts
      - influencer : Auto-detected financial influencers (by follower count / ratio)
      - investor   : Everyone else (retail investors, general public)
    """

    INFLUENCER_MIN_FOLLOWERS = 10_000
    INFLUENCER_MIN_FOLLOWER_RATIO = 3.0

    CATEGORY_NEWS = "news"
    CATEGORY_RESEARCH = "research"
    CATEGORY_INFLUENCER = "influencer"
    CATEGORY_INVESTOR = "investor"
    ALL_CATEGORIES = [CATEGORY_NEWS, CATEGORY_RESEARCH, CATEGORY_INFLUENCER, CATEGORY_INVESTOR]

    CATEGORY_LABELS = {
        "news": "News & Media",
        "research": "Research Analysts",
        "influencer": "Influencers",
        "investor": "Retail Investors",
    }

    def __init__(
        self,
        news_usernames: list[str] | None = None,
        research_usernames: list[str] | None = None,
    ):
        self.news_usernames = {
            name.lower().lstrip("@") for name in (news_usernames or [])
        }
        self.research_usernames = {
            name.lower().lstrip("@") for name in (research_usernames or [])
        }

    def classify(self, tweets: list[dict]) -> dict:
        buckets = {cat: [] for cat in self.ALL_CATEGORIES}
        summary = {cat: 0 for cat in self.ALL_CATEGORIES}

        for tweet in tweets:
            category = self._categorize(tweet)
            tweet_with_cat = {**tweet, "category": category}
            buckets[category].append(tweet_with_cat)
            summary[category] += 1

        return {
            "buckets": buckets,
            "summary": {
                "total": len(tweets),
                **{cat: summary[cat] for cat in self.ALL_CATEGORIES},
            },
        }

    def _categorize(self, tweet: dict) -> str:
        author = tweet.get("author", {})
        username = author.get("username", "").lower()

        if username and username in self.news_usernames:
            return self.CATEGORY_NEWS

        if username and username in self.research_usernames:
            return self.CATEGORY_RESEARCH

        if self._is_influencer(author):
            return self.CATEGORY_INFLUENCER

        return self.CATEGORY_INVESTOR

    def _is_influencer(self, author: dict) -> bool:
        if not author:
            return False

        followers = author.get("followers", 0)
        following = author.get("following", 1)

        if followers >= self.INFLUENCER_MIN_FOLLOWERS:
            return True

        if author.get("verified") and followers >= 5_000:
            return True

        ratio = followers / max(following, 1)
        if ratio >= self.INFLUENCER_MIN_FOLLOWER_RATIO and followers >= 5_000:
            return True

        return False

    def format_classification_report(self, summary: dict) -> str:
        total = summary["total"]
        lines = [
            "",
            "-" * 60,
            "  SOURCE CLASSIFICATION",
            "-" * 60,
            f"  Total tweets       : {total}",
        ]
        for cat in self.ALL_CATEGORIES:
            count = summary.get(cat, 0)
            pct = count / total * 100 if total else 0
            label = self.CATEGORY_LABELS.get(cat, cat)
            lines.append(f"  {label:25s}: {count:4d}  ({pct:.1f}%)")

        lines.append("-" * 60)
        return "\n".join(lines)
