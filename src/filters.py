import re
from abc import ABC, abstractmethod
from typing import List, Dict, Set, Tuple
from src.models import Post, User, RankingContext


class BasePostFilter(ABC):
    """Abstract base class for all ranking system filters."""

    @abstractmethod
    def filter(self, posts: List[Post], context: RankingContext) -> Tuple[List[Post], Dict[str, str]]:
        """Filters posts based on specific rules.

        Returns:
            A tuple of (list of allowed posts, dict of filtered post IDs mapped to filter reason).
        """
        pass


class BlocklistFilter(BasePostFilter):
    """Filters posts written by users whom the viewer has blocked."""

    def filter(self, posts: List[Post], context: RankingContext) -> Tuple[List[Post], Dict[str, str]]:
        if not context.viewer or not context.viewer.blocked_user_ids:
            return posts, {}

        allowed = []
        filtered = {}
        blocked_ids = context.viewer.blocked_user_ids

        for post in posts:
            if post.author_id in blocked_ids:
                filtered[post.id] = f"Author {post.author_id} is in viewer's blocklist."
            else:
                allowed.append(post)

        return allowed, filtered


class SpamFilter(BasePostFilter):
    """Filters posts that match typical spam characteristics (hashtags, links, keyword patterns)."""

    SPAM_PATTERNS = [
        re.compile(pattern, re.IGNORECASE)
        for pattern in [
            r"buy now",
            r"make money (fast|online)",
            r"free (giveaway|gift|promo)",
            r"click (here|link|below)",
            r"crypto (pump|moon|airdrop)",
            r"guaranteed profit",
            r"get rich quick",
            r"double your money",
        ]
    ]

    def __init__(self, max_hashtags: int = 5, max_links: int = 3):
        self.max_hashtags = max_hashtags
        self.max_links = max_links

    def filter(self, posts: List[Post], context: RankingContext) -> Tuple[List[Post], Dict[str, str]]:
        allowed = []
        filtered = {}

        for post in posts:
            # Check hashtag limits
            if post.hashtag_count > self.max_hashtags:
                filtered[post.id] = f"Excessive hashtags ({post.hashtag_count} > {self.max_hashtags})."
                continue

            # Check link limits
            if post.link_count > self.max_links:
                filtered[post.id] = f"Excessive links ({post.link_count} > {self.max_links})."
                continue

            # Check text patterns
            is_spam = False
            for pattern in self.SPAM_PATTERNS:
                if pattern.search(post.content):
                    filtered[post.id] = f"Spam content matched: '{pattern.pattern}'."
                    is_spam = True
                    break

            if not is_spam:
                allowed.append(post)

        return allowed, filtered


class BotFilter(BasePostFilter):
    """Filters posts written by automated accounts (bots) or highly suspicious users."""

    def __init__(self, bot_probability_threshold: float = 0.8, min_reputation: float = 0.1):
        self.bot_probability_threshold = bot_probability_threshold
        self.min_reputation = min_reputation

    def filter(self, posts: List[Post], context: RankingContext) -> Tuple[List[Post], Dict[str, str]]:
        # This requires details about authors. Let's assume we can map author_id.
        # We can extract author info if we have context or cache.
        # For this engine, we'll assume author profiles might be passed in context metadata 
        # or we look at a helper mapping. Let's design context to contain a dict of authors.
        # Let's add users dictionary to RankingContext if we want, or we can look it up.
        # Let's extend our models or logic to lookup user profiles.
        # We'll expect the caller to pass author data. Let's assume context has `author_profiles: Dict[str, User]`.
        author_profiles: Dict[str, User] = getattr(context, "author_profiles", {})
        
        allowed = []
        filtered = {}

        for post in posts:
            author = author_profiles.get(post.author_id)
            if not author:
                # If author info is missing, default to allow, or apply standard check if we can.
                allowed.append(post)
                continue

            # Flag direct bot indicators
            if author.is_bot:
                filtered[post.id] = f"Author {author.id} is flagged as a bot."
                continue

            if author.bot_probability > self.bot_probability_threshold:
                filtered[post.id] = f"Author {author.id} bot probability ({author.bot_probability}) exceeds threshold ({self.bot_probability_threshold})."
                continue

            # Flag bot behavior (extreme follower/following ratio combined with low reputation)
            if author.reputation_score < self.min_reputation and author.follower_ratio < 0.001 and author.following_count > 100:
                filtered[post.id] = f"Author {author.id} exhibits automated spam follower-ratio characteristics."
                continue

            allowed.append(post)

        return allowed, filtered


class ToxicityFilter(BasePostFilter):
    """Filters toxic, abusive, or profane content."""

    TOXIC_WORDS = {
        "scum", "idiot", "hate", "trash", "die", "kill yourself", "worthless", 
        "destroy", "retard", "moron", "asshole", "bitch", "bastard"
    }

    def filter(self, posts: List[Post], context: RankingContext) -> Tuple[List[Post], Dict[str, str]]:
        allowed = []
        filtered = {}

        for post in posts:
            cleaned_content = re.sub(r"[^\w\s]", "", post.content.lower())
            words = set(cleaned_content.split())
            
            toxic_matches = self.TOXIC_WORDS.intersection(words)
            if toxic_matches:
                filtered[post.id] = f"Toxic content detected. Flagged words: {sorted(list(toxic_matches))}."
            else:
                allowed.append(post)

        return allowed, filtered


class FilterPipeline:
    """Manages execution of multiple sequential filters and records filtering reasons."""

    def __init__(self, filters: List[BasePostFilter] = None):
        if filters is None:
            self.filters = [
                BlocklistFilter(),
                SpamFilter(),
                BotFilter(),
                ToxicityFilter()
            ]
        else:
            self.filters = filters

    def process(self, posts: List[Post], context: RankingContext) -> Tuple[List[Post], Dict[str, str]]:
        current_posts = list(posts)
        all_filtered = {}

        for post_filter in self.filters:
            current_posts, filtered_here = post_filter.filter(current_posts, context)
            all_filtered.update(filtered_here)

        return current_posts, all_filtered
