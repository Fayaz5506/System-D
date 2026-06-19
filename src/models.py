from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Set, Dict, Optional


class InteractionType(Enum):
    LIKE = "like"
    COMMENT = "comment"
    REPOST = "repost"
    CLICK = "click"
    SHARE = "share"
    DISMISS = "dismiss"


@dataclass
class User:
    id: str
    username: str
    follower_count: int = 0
    following_count: int = 0
    reputation_score: float = 0.5  # Range: [0.0, 1.0]
    is_verified: bool = False
    is_bot: bool = False
    bot_probability: float = 0.0  # Range: [0.0, 1.0]
    blocked_user_ids: Set[str] = field(default_factory=set)

    @property
    def follower_ratio(self) -> float:
        """Calculate follower-to-following ratio to identify unnatural accounts."""
        if self.following_count == 0:
            return float(self.follower_count)
        return self.follower_count / self.following_count


@dataclass
class Post:
    id: str
    author_id: str
    content: str
    created_at: datetime
    likes: int = 0
    comments: int = 0
    reposts: int = 0
    views: int = 0
    has_media: bool = False
    language: str = "en"
    links: List[str] = field(default_factory=list)

    @property
    def hashtag_count(self) -> int:
        """Count the number of hashtags in the post content."""
        return sum(1 for word in self.content.split() if word.startswith("#"))

    @property
    def link_count(self) -> int:
        """Get the count of links attached to this post."""
        return len(self.links)


@dataclass
class Interaction:
    user_id: str
    post_id: str
    interaction_type: InteractionType
    timestamp: datetime
    weight: float = 1.0

    def __post_init__(self):
        # Automatically assign weights if not explicitly overridden
        if self.weight == 1.0:
            default_weights = {
                InteractionType.LIKE: 1.0,
                InteractionType.CLICK: 0.2,
                InteractionType.COMMENT: 3.0,
                InteractionType.REPOST: 4.0,
                InteractionType.SHARE: 2.5,
                InteractionType.DISMISS: -2.0,
            }
            self.weight = default_weights.get(self.interaction_type, 1.0)


@dataclass
class RankingContext:
    viewer: Optional[User] = None
    viewer_history: List[Interaction] = field(default_factory=list)
    weights: Dict[str, float] = field(
        default_factory=lambda: {
            "engagement": 0.45,
            "recency": 0.35,
            "author": 0.20,
        }
    )
    current_time: datetime = field(default_factory=datetime.utcnow)
