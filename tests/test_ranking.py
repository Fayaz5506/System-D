import pytest
from datetime import datetime, timedelta
from src.models import User, Post, Interaction, InteractionType, RankingContext
from src.filters import BlocklistFilter, SpamFilter, BotFilter, ToxicityFilter, FilterPipeline
from src.feature_extractor import FeatureExtractor
from src.ranking_engine import RankingEngine, RankedPost


@pytest.fixture
def base_time():
    return datetime(2026, 6, 18, 12, 0, 0)


@pytest.fixture
def ranking_context(base_time):
    return RankingContext(current_time=base_time)


# ==========================================
# 1. MODELS TEST
# ==========================================

def test_user_properties():
    user = User(
        id="user_1",
        username="alice",
        follower_count=1000,
        following_count=500,
        reputation_score=0.8,
        is_verified=True,
    )
    assert user.follower_ratio == 2.0

    user_no_following = User(id="user_2", username="bob", follower_count=100)
    assert user_no_following.follower_ratio == 100.0


def test_post_properties():
    post = Post(
        id="post_1",
        author_id="author_1",
        content="Hello #world! This is a #great day. Check out http://google.com and http://github.com",
        created_at=datetime.utcnow(),
        links=["http://google.com", "http://github.com"],
    )
    assert post.hashtag_count == 2
    assert post.link_count == 2


def test_interaction_default_weight(base_time):
    like_interaction = Interaction(
        user_id="user_1", post_id="post_1", interaction_type=InteractionType.LIKE, timestamp=base_time
    )
    dismiss_interaction = Interaction(
        user_id="user_1", post_id="post_1", interaction_type=InteractionType.DISMISS, timestamp=base_time
    )
    custom_interaction = Interaction(
        user_id="user_1", post_id="post_1", interaction_type=InteractionType.COMMENT, timestamp=base_time, weight=5.5
    )

    assert like_interaction.weight == 1.0
    assert dismiss_interaction.weight == -2.0
    assert custom_interaction.weight == 5.5


# ==========================================
# 2. FILTERS TEST
# ==========================================

def test_blocklist_filter(ranking_context):
    viewer = User(id="viewer", username="viewer_user", blocked_user_ids={"blocked_1"})
    ranking_context.viewer = viewer

    posts = [
        Post(id="p1", author_id="blocked_1", content="Text", created_at=datetime.utcnow()),
        Post(id="p2", author_id="clean_user", content="Text", created_at=datetime.utcnow()),
    ]

    block_filter = BlocklistFilter()
    allowed, filtered = block_filter.filter(posts, ranking_context)

    assert len(allowed) == 1
    assert allowed[0].id == "p2"
    assert "p1" in filtered
    assert "blocklist" in filtered["p1"]


def test_spam_filter(ranking_context):
    spam_filter = SpamFilter(max_hashtags=2, max_links=1)

    posts = [
        # Spam text pattern
        Post(id="p1", author_id="u1", content="BUY NOW to double your money fast!!!", created_at=datetime.utcnow()),
        # Too many hashtags
        Post(id="p2", author_id="u2", content="#cool #awesome #hype hashtag spam", created_at=datetime.utcnow()),
        # Too many links
        Post(id="p3", author_id="u3", content="Multiple links", created_at=datetime.utcnow(), links=["l1", "l2"]),
        # Clean
        Post(id="p4", author_id="u4", content="This is normal text with one #tag", created_at=datetime.utcnow(), links=["l1"]),
    ]

    allowed, filtered = spam_filter.filter(posts, ranking_context)
    
    assert len(allowed) == 1
    assert allowed[0].id == "p4"
    assert "p1" in filtered  # pattern
    assert "p2" in filtered  # hashtags
    assert "p3" in filtered  # links


def test_bot_filter(ranking_context):
    bot_filter = BotFilter(bot_probability_threshold=0.8, min_reputation=0.1)
    
    # Configure author profiles in context
    author_a = User(id="auth_bot", username="bot1", is_bot=True)
    author_b = User(id="auth_sus", username="sus1", bot_probability=0.9)
    author_c = User(id="auth_ratio", username="ratio1", follower_count=1, following_count=2000, reputation_score=0.05)
    author_d = User(id="auth_clean", username="clean1", follower_count=500, following_count=500, reputation_score=0.8)
    
    ranking_context.author_profiles = {
        "auth_bot": author_a,
        "auth_sus": author_b,
        "auth_ratio": author_c,
        "auth_clean": author_d,
    }

    posts = [
        Post(id="p1", author_id="auth_bot", content="Hey", created_at=datetime.utcnow()),
        Post(id="p2", author_id="auth_sus", content="Hey", created_at=datetime.utcnow()),
        Post(id="p3", author_id="auth_ratio", content="Hey", created_at=datetime.utcnow()),
        Post(id="p4", author_id="auth_clean", content="Hey", created_at=datetime.utcnow()),
        Post(id="p5", author_id="auth_missing", content="Hey", created_at=datetime.utcnow()),
    ]

    allowed, filtered = bot_filter.filter(posts, ranking_context)
    
    assert len(allowed) == 2
    assert {p.id for p in allowed} == {"p4", "p5"}  # missing authors are not filtered
    assert "p1" in filtered  # is_bot
    assert "p2" in filtered  # high bot_probability
    assert "p3" in filtered  # bad ratio & low reputation


def test_toxicity_filter(ranking_context):
    toxicity_filter = ToxicityFilter()

    posts = [
        Post(id="p1", author_id="u1", content="You are a complete idiot!", created_at=datetime.utcnow()),
        Post(id="p2", author_id="u2", content="Welcome to the team!", created_at=datetime.utcnow()),
    ]

    allowed, filtered = toxicity_filter.filter(posts, ranking_context)
    assert len(allowed) == 1
    assert allowed[0].id == "p2"
    assert "p1" in filtered
    assert "toxic" in filtered["p1"].lower()


def test_filter_pipeline(ranking_context):
    viewer = User(id="viewer", username="v", blocked_user_ids={"blocked_user"})
    ranking_context.viewer = viewer
    ranking_context.author_profiles = {
        "blocked_user": User(id="blocked_user", username="blocked"),
        "clean_user": User(id="clean_user", username="clean"),
    }

    pipeline = FilterPipeline()
    posts = [
        Post(id="p1", author_id="blocked_user", content="Hello", created_at=datetime.utcnow()),
        Post(id="p2", author_id="clean_user", content="You are a trash moron!", created_at=datetime.utcnow()),
        Post(id="p3", author_id="clean_user", content="Double your money fast, click link!", created_at=datetime.utcnow()),
        Post(id="p4", author_id="clean_user", content="This post is entirely safe and happy.", created_at=datetime.utcnow()),
    ]

    allowed, filtered = pipeline.process(posts, ranking_context)
    assert len(allowed) == 1
    assert allowed[0].id == "p4"
    assert "p1" in filtered  # blocklist
    assert "p2" in filtered  # toxicity
    assert "p3" in filtered  # spam pattern


# ==========================================
# 3. FEATURE EXTRACTOR TEST
# ==========================================

def test_recency_score(base_time):
    extractor = FeatureExtractor(half_life_hours=4.0)

    post_brand_new = Post(id="p1", author_id="a1", content="Text", created_at=base_time)
    post_4h_old = Post(id="p2", author_id="a1", content="Text", created_at=base_time - timedelta(hours=4))
    post_8h_old = Post(id="p3", author_id="a1", content="Text", created_at=base_time - timedelta(hours=8))
    post_future = Post(id="p4", author_id="a1", content="Text", created_at=base_time + timedelta(hours=2))

    s1 = extractor.calculate_recency_score(post_brand_new, base_time)
    s2 = extractor.calculate_recency_score(post_4h_old, base_time)
    s3 = extractor.calculate_recency_score(post_8h_old, base_time)
    s4 = extractor.calculate_recency_score(post_future, base_time)

    assert s1 == 1.0
    assert pytest.approx(s2, rel=1e-3) == 0.5
    assert pytest.approx(s3, rel=1e-3) == 0.25
    assert s4 == 1.0  # future post treated as new


def test_engagement_score():
    extractor = FeatureExtractor(like_weight=1.0, comment_weight=3.0, repost_weight=4.0)

    # 1. No interactions
    p1 = Post(id="p1", author_id="a1", content="", created_at=datetime.utcnow(), views=100)
    score1 = extractor.calculate_engagement_score(p1)
    assert score1 == 0.0

    # 2. Medium interactions
    p2 = Post(
        id="p2",
        author_id="a1",
        content="",
        created_at=datetime.utcnow(),
        likes=10,      # 10 * 1 = 10
        comments=2,    # 2 * 3 = 6
        reposts=1,     # 1 * 4 = 4 -> Total weight = 20
        views=200,     # Rate = 20 / 201 approx 0.0995
    )
    score2 = extractor.calculate_engagement_score(p2)
    assert 0.0 < score2 < 1.0

    # 3. Massive engagement (caps at 1.0)
    p3 = Post(
        id="p3",
        author_id="a1",
        content="",
        created_at=datetime.utcnow(),
        likes=5000,
        comments=2000,
        reposts=2000,
        views=1000,
    )
    score3 = extractor.calculate_engagement_score(p3)
    assert score3 == 1.0


def test_author_score():
    extractor = FeatureExtractor()

    # None author
    assert extractor.calculate_author_score(None) == 0.3

    # Verified author
    author_verified = User(
        id="u1", username="v", is_verified=True, follower_count=100, reputation_score=0.8
    )
    score_v = extractor.calculate_author_score(author_verified)

    # Unverified author with same popularity and reputation
    author_unverified = User(
        id="u2", username="uv", is_verified=False, follower_count=100, reputation_score=0.8
    )
    score_uv = extractor.calculate_author_score(author_unverified)

    assert score_v > score_uv
    assert score_v <= 1.0
    assert score_uv >= 0.0


# ==========================================
# 4. RANKING ENGINE INTEGRATION TEST
# ==========================================

def test_ranking_engine_sorting_and_filtering(base_time, ranking_context):
    engine = RankingEngine()

    author_a = User(id="a", username="alice", reputation_score=0.9, is_verified=True, follower_count=1000)
    author_b = User(id="b", username="bob", reputation_score=0.5, follower_count=100)
    author_c = User(id="c", username="charlie", reputation_score=0.2, is_bot=True) # Will be filtered
    
    ranking_context.author_profiles = {"a": author_a, "b": author_b, "c": author_c}

    # Brand new post by reputable author
    p1 = Post(id="p1", author_id="a", content="Beautiful morning!", created_at=base_time, likes=10, views=100)
    # Older post by medium author
    p2 = Post(id="p2", author_id="b", content="Just some thoughts", created_at=base_time - timedelta(hours=6), likes=2, views=50)
    # Post from bot (should be filtered)
    p3 = Post(id="p3", author_id="c", content="Buy bitcoin now!", created_at=base_time)
    
    posts = [p1, p2, p3]
    ranked, filtered = engine.rank_posts(posts, ranking_context)

    # Verify filtering
    assert "p3" in filtered
    assert len(ranked) == 2

    # Verify sorting (p1 should score higher than p2)
    assert ranked[0].post.id == "p1"
    assert ranked[1].post.id == "p2"
    assert ranked[0].score > ranked[1].score


def test_ranking_engine_personalization_boost(base_time, ranking_context):
    engine = RankingEngine(seen_multiplier=0.2)
    
    viewer = User(id="viewer_user", username="viewer")
    ranking_context.viewer = viewer

    author_a = User(id="auth_a", username="author_a", reputation_score=0.5)
    author_b = User(id="auth_b", username="author_b", reputation_score=0.5)
    ranking_context.author_profiles = {"auth_a": author_a, "auth_b": author_b}

    # Two identical posts except authors
    p1 = Post(id="post_a", author_id="auth_a", content="Content", created_at=base_time)
    p2 = Post(id="post_b", author_id="auth_b", content="Content", created_at=base_time)

    # 1. No history: scores should be identical
    ranked_no_history, _ = engine.rank_posts([p1, p2], ranking_context)
    assert ranked_no_history[0].score == ranked_no_history[1].score

    # 2. History with interactions for author_a
    ranking_context.viewer_history = [
        Interaction(user_id="viewer_user", post_id="old_post_1", interaction_type=InteractionType.LIKE, timestamp=base_time),
        Interaction(user_id="viewer_user", post_id="old_post_2", interaction_type=InteractionType.REPOST, timestamp=base_time),
    ]
    
    # We pass a historical database mapping to link historical posts to their authors
    hist_posts = {
        "old_post_1": Post(id="old_post_1", author_id="auth_a", content="x", created_at=base_time - timedelta(days=1)),
        "old_post_2": Post(id="old_post_2", author_id="auth_a", content="y", created_at=base_time - timedelta(days=1)),
    }

    ranked_with_affinity, _ = engine.rank_posts([p1, p2], ranking_context, historical_posts=hist_posts)
    
    # post_a should be ranked higher due to author affinity boost
    assert ranked_with_affinity[0].post.id == "post_a"
    assert ranked_with_affinity[0].score > ranked_with_affinity[1].score
    assert any("Author affinity boost" in boost for boost in ranked_with_affinity[0].applied_boosts)


def test_ranking_engine_seen_and_dismiss_policies(base_time, ranking_context):
    engine = RankingEngine(seen_multiplier=0.25)
    
    viewer = User(id="viewer_user", username="viewer")
    ranking_context.viewer = viewer
    
    p1 = Post(id="p1", author_id="author_1", content="Cool post", created_at=base_time)
    p2 = Post(id="p2", author_id="author_1", content="Another post", created_at=base_time)

    # User already liked p1 (should apply seen multiplier)
    # User dismissed p2 (should score 0 and be filtered/removed)
    ranking_context.viewer_history = [
        Interaction(user_id="viewer_user", post_id="p1", interaction_type=InteractionType.LIKE, timestamp=base_time),
        Interaction(user_id="viewer_user", post_id="p2", interaction_type=InteractionType.DISMISS, timestamp=base_time),
    ]

    ranked, filtered = engine.rank_posts([p1, p2], ranking_context)

    # p2 should be filtered out
    assert "p2" in filtered
    assert "dismiss" in filtered["p2"]

    # p1 should be in the list but heavily downranked (seen_multiplier)
    assert len(ranked) == 1
    assert ranked[0].post.id == "p1"
    assert ranked[0].score_breakdown["seen_multiplier"] == 0.25
    assert any("Seen:" in boost for boost in ranked[0].applied_boosts)
