import math
from datetime import datetime
from typing import Optional, Dict
from src.models import Post, User, RankingContext


class FeatureExtractor:
    """Extracts raw post features and scales them into normalized scores [0.0, 1.0]."""

    def __init__(
        self,
        half_life_hours: float = 4.0,
        like_weight: float = 1.0,
        comment_weight: float = 3.0,
        repost_weight: float = 4.0,
        media_bonus_multiplier: float = 1.1,
    ):
        self.half_life_hours = half_life_hours
        self.like_weight = like_weight
        self.comment_weight = comment_weight
        self.repost_weight = repost_weight
        self.media_bonus_multiplier = media_bonus_multiplier

        # Calculate exponential decay constant: lambda = ln(2) / half_life
        self.decay_lambda = math.log(2.0) / self.half_life_hours

    def calculate_recency_score(self, post: Post, current_time: datetime) -> float:
        """Calculates recency score using exponential decay.

        Score decreases from 1.0 (newest) to 0.0 (oldest).
        """
        age_delta = current_time - post.created_at
        age_seconds = age_delta.total_seconds()
        
        # Handle potential clock skew (future posts treated as brand new)
        if age_seconds < 0:
            age_seconds = 0.0
            
        age_hours = age_seconds / 3600.0
        
        # S = e^(-lambda * t)
        return math.exp(-self.decay_lambda * age_hours)

    def calculate_engagement_score(self, post: Post) -> float:
        """Calculates the engagement intensity normalized by views.

        Formula: (w_l * likes + w_c * comments + w_r * reposts) / (views + 1)
        We then scale this score using log normalization to bound it between [0.0, 1.0].
        """
        weighted_interactions = (
            (post.likes * self.like_weight)
            + (post.comments * self.comment_weight)
            + (post.reposts * self.repost_weight)
        )
        
        views_factor = post.views if post.views > 0 else (weighted_interactions / 2.0 + 1)
        raw_engagement_rate = weighted_interactions / (views_factor + 1)
        
        # Use log-scaling to compress extreme outliers and normalize to [0.0, 1.0] range.
        # Log scaling: ln(1 + x) / ln(1 + max_expected_engagement_rate)
        # Assuming a very high expected engagement rate of 5.0 (500% engagement)
        max_rate = 5.0
        scaled_engagement = math.log1p(raw_engagement_rate) / math.log1p(max_rate)
        
        return min(1.0, max(0.0, scaled_engagement))

    def calculate_author_score(self, author: Optional[User]) -> float:
        """Calculates author reputation score based on reputation, verification status, and follower ratio.

        Returns a score in [0.0, 1.0].
        """
        if not author:
            return 0.3  # Default baseline score for unknown authors

        # 1. Reputation Score (given directly in User model)
        base_rep = author.reputation_score

        # 2. Verification status (0.2 bonus)
        verified_bonus = 0.2 if author.is_verified else 0.0

        # 3. Follower volume popularity (log scaled up to 1,000,000 followers)
        max_followers = 1_000_000
        follower_popularity = (
            math.log1p(author.follower_count) / math.log1p(max_followers)
            if author.follower_count > 0 else 0.0
        )
        follower_popularity = min(1.0, follower_popularity)

        # Blend scores: 50% reputation, 30% follower volume, 20% verification status
        blended_score = (0.5 * base_rep) + (0.3 * follower_popularity) + verified_bonus
        
        return min(1.0, max(0.0, blended_score))

    def extract_features(
        self, post: Post, context: RankingContext
    ) -> Dict[str, float]:
        """Extracts and returns all computed scores for a post."""
        # Find author profile in context if available
        author_profiles = getattr(context, "author_profiles", {})
        author = author_profiles.get(post.author_id)

        recency = self.calculate_recency_score(post, context.current_time)
        engagement = self.calculate_engagement_score(post)
        author_score = self.calculate_author_score(author)
        media_multiplier = self.media_bonus_multiplier if post.has_media else 1.0

        return {
            "recency": recency,
            "engagement": engagement,
            "author": author_score,
            "media_multiplier": media_multiplier,
        }
