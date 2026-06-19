from dataclasses import dataclass, field
from typing import List, Dict, Set, Tuple, Optional
from src.models import Post, User, Interaction, InteractionType, RankingContext
from src.filters import FilterPipeline
from src.feature_extractor import FeatureExtractor


@dataclass
class RankedPost:
    """Represents a post that has been evaluated and scored by the ranking engine."""
    post: Post
    score: float
    features: Dict[str, float]
    score_breakdown: Dict[str, float] = field(default_factory=dict)
    applied_boosts: List[str] = field(default_factory=list)


class RankingEngine:
    """Core ranking engine which filters, features, and scores posts to generate a personalized feed."""

    def __init__(
        self,
        extractor: Optional[FeatureExtractor] = None,
        filter_pipeline: Optional[FilterPipeline] = None,
        seen_multiplier: float = 0.2,
    ):
        self.extractor = extractor or FeatureExtractor()
        self.filter_pipeline = filter_pipeline or FilterPipeline()
        self.seen_multiplier = seen_multiplier

    def _calculate_author_affinity(
        self,
        post: Post,
        context: RankingContext,
        historical_posts: Dict[str, Post]
    ) -> float:
        """Calculates a user affinity score for the post's author based on viewer interaction history.

        Returns a percentage boost to add to the base score (e.g. 0.25 for a 25% boost).
        """
        if not context.viewer or not context.viewer_history:
            return 0.0

        author_id = post.author_id
        accumulated_affinity = 0.0

        for interaction in context.viewer_history:
            # Determine the author of the historical post
            hist_post_author = None
            if interaction.post_id == post.id:
                hist_post_author = post.author_id
            elif interaction.post_id in historical_posts:
                hist_post_author = historical_posts[interaction.post_id].author_id

            # If the interaction was with this post's author, sum the weight
            if hist_post_author == author_id:
                # Limit positive/negative influence
                accumulated_affinity += interaction.weight

        # Normalize the affinity boost to prevent single-author domination.
        # Boost = tanh(accumulated_affinity / 10) * max_boost
        # For a max boost of 50% (0.5)
        import math
        boost = math.tanh(max(0.0, accumulated_affinity) / 5.0) * 0.5
        return boost

    def _apply_same_post_interactions(
        self,
        post: Post,
        context: RankingContext
    ) -> Tuple[float, List[str]]:
        """Checks if the user has already interacted with this exact post.

        Returns:
            A multiplier (e.g., 0.0 for dismiss, 0.2 for seen/liked) and a list of reasons.
        """
        if not context.viewer or not context.viewer_history:
            return 1.0, []

        multiplier = 1.0
        reasons = []

        for interaction in context.viewer_history:
            if interaction.post_id == post.id:
                if interaction.interaction_type == InteractionType.DISMISS:
                    return 0.0, ["Post dismissed by user"]
                
                # If they have already liked, commented, or reposted, we downrank
                # so the feed stays fresh and isn't filled with already-seen posts.
                if interaction.interaction_type in (
                    InteractionType.LIKE,
                    InteractionType.COMMENT,
                    InteractionType.REPOST,
                    InteractionType.SHARE,
                ):
                    multiplier = min(multiplier, self.seen_multiplier)
                    reasons.append(f"Seen: User already performed {interaction.interaction_type.value}")

        return multiplier, reasons

    def rank_posts(
        self,
        posts: List[Post],
        context: RankingContext,
        historical_posts: Optional[Dict[str, Post]] = None,
    ) -> Tuple[List[RankedPost], Dict[str, str]]:
        """Processes candidate posts through filtering, scoring, and personalization.

        Args:
            posts: List of raw candidate posts to rank.
            context: Context containing current time, viewer metadata, and weights.
            historical_posts: Optional mapping of post_id -> Post for posts in the viewer's history,
                              used to calculate author affinity.

        Returns:
            A tuple containing:
                1. List of RankedPost objects sorted by score in descending order.
                2. Dict of filtered post IDs mapping to their removal reason.
        """
        hist_db = historical_posts or {}
        # Also index incoming candidate posts so we can map their author IDs during affinity calculation
        for post in posts:
            if post.id not in hist_db:
                hist_db[post.id] = post

        # 1. Apply Filter Pipeline
        allowed_posts, filtered_reasons = self.filter_pipeline.process(posts, context)

        ranked_posts = []
        
        # Extract weights from context
        weights = context.weights
        w_engagement = weights.get("engagement", 0.45)
        w_recency = weights.get("recency", 0.35)
        w_author = weights.get("author", 0.20)

        # Normalize weights to sum to 1.0 if they don't already
        total_w = w_engagement + w_recency + w_author
        if total_w > 0 and total_w != 1.0:
            w_engagement /= total_w
            w_recency /= total_w
            w_author /= total_w

        # 2. Score and Boost Allowed Posts
        for post in allowed_posts:
            # Extract features
            features = self.extractor.extract_features(post, context)
            
            # Base Weighted Score
            base_score = (
                (features["engagement"] * w_engagement)
                + (features["recency"] * w_recency)
                + (features["author"] * w_author)
            )

            # Apply Media Multiplier
            score = base_score * features["media_multiplier"]
            
            score_breakdown = {
                "base_engagement": features["engagement"] * w_engagement,
                "base_recency": features["recency"] * w_recency,
                "base_author": features["author"] * w_author,
                "media_multiplier": features["media_multiplier"],
            }
            
            applied_boosts = []

            # Apply same-post interaction policies (e.g. downranking seen content)
            seen_multiplier, interaction_reasons = self._apply_same_post_interactions(post, context)
            score *= seen_multiplier
            score_breakdown["seen_multiplier"] = seen_multiplier
            applied_boosts.extend(interaction_reasons)

            # Check if post is completely hidden
            if score <= 0.0:
                filtered_reasons[post.id] = "Score decayed/reduced to 0 or below due to user interactions (e.g., dismiss)."
                continue

            # Apply author affinity personalization boost
            affinity_boost = self._calculate_author_affinity(post, context, hist_db)
            if affinity_boost > 0:
                score *= (1.0 + affinity_boost)
                score_breakdown["author_affinity_boost"] = affinity_boost
                applied_boosts.append(f"Author affinity boost: +{affinity_boost * 100:.1f}%")

            ranked_posts.append(
                RankedPost(
                    post=post,
                    score=round(score, 6),
                    features=features,
                    score_breakdown=score_breakdown,
                    applied_boosts=applied_boosts,
                )
            )

        # 3. Sort by final score descending, and resolve ties by creation date (newest first)
        ranked_posts.sort(key=lambda rp: (-rp.score, rp.post.created_at), reverse=False)

        return ranked_posts, filtered_reasons
