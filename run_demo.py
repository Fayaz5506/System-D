#!/usr/bin/env python3
"""
SocialSphere Ranking System - Interactive Demonstration Script
This script constructs a simulated network environment (users, posts, interactions)
and runs the candidate posts through the filter pipeline and the ranking engine.
"""

import math
from datetime import datetime, timedelta
from typing import Dict, List

from src.models import User, Post, Interaction, InteractionType, RankingContext
from src.filters import FilterPipeline
from src.feature_extractor import FeatureExtractor
from src.ranking_engine import RankingEngine, RankedPost


def generate_mock_data(base_time: datetime):
    # 1. Define Users
    viewer = User(
        id="viewer_1",
        username="fayaz_shaikh",
        follower_count=150,
        following_count=120,
        reputation_score=0.85,
        blocked_user_ids={"blocked_spammer"}
    )

    tech_guru = User(
        id="tech_guru",
        username="tech_guru",
        follower_count=25000,
        following_count=150,
        reputation_score=0.9,
        is_verified=True
    )

    normal_user = User(
        id="normal_user",
        username="justin_travels",
        follower_count=800,
        following_count=600,
        reputation_score=0.6,
        is_verified=False
    )

    blocked_spammer = User(
        id="blocked_spammer",
        username="spammer_bot_99",
        follower_count=10,
        following_count=5000,
        reputation_score=0.05,
        is_bot=True
    )

    unblocked_bot = User(
        id="unblocked_bot",
        username="auto_feeder",
        follower_count=5,
        following_count=1000,
        reputation_score=0.1,
        is_bot=True
    )

    toxic_user = User(
        id="toxic_user",
        username="angry_troll",
        follower_count=400,
        following_count=800,
        reputation_score=0.2
    )

    celebrity = User(
        id="celebrity",
        username="famous_coder",
        follower_count=850000,
        following_count=50,
        reputation_score=0.98,
        is_verified=True
    )

    author_profiles = {
        viewer.id: viewer,
        tech_guru.id: tech_guru,
        normal_user.id: normal_user,
        blocked_spammer.id: blocked_spammer,
        unblocked_bot.id: unblocked_bot,
        toxic_user.id: toxic_user,
        celebrity.id: celebrity
    }

    # 2. Define Candidate Posts
    posts = [
        Post(
            id="post_1_guru_fresh",
            author_id="tech_guru",
            content="Just published a comprehensive guide to building agentic workflows! Check it out. #AI #agents",
            created_at=base_time - timedelta(minutes=15),
            likes=45,
            comments=12,
            reposts=8,
            views=500,
            has_media=True
        ),
        Post(
            id="post_2_blocked",
            author_id="blocked_spammer",
            content="Get rich quick! Click this link to make money fast online: http://spam.xyz",
            created_at=base_time - timedelta(minutes=5),
            links=["http://spam.xyz"]
        ),
        Post(
            id="post_3_spam_unblocked",
            author_id="normal_user",
            content="Double your money in just 2 hours! Click link below for free giveaway!",
            created_at=base_time - timedelta(minutes=10),
            links=["http://giveaway.com"]
        ),
        Post(
            id="post_4_bot",
            author_id="unblocked_bot",
            content="Automatic hourly temperature report: it is currently 22 degrees Celsius.",
            created_at=base_time - timedelta(minutes=30)
        ),
        Post(
            id="post_5_toxic",
            author_id="toxic_user",
            content="This new library is complete trash and anyone using it is a moron.",
            created_at=base_time - timedelta(minutes=45)
        ),
        Post(
            id="post_6_guru_old_popular",
            author_id="tech_guru",
            content="Reflecting on 10 years of programming. Here are the 5 lessons I wish I knew earlier.",
            created_at=base_time - timedelta(hours=10),
            likes=1200,
            comments=340,
            reposts=210,
            views=15000,
            has_media=False
        ),
        Post(
            id="post_7_normal_fresh",
            author_id="normal_user",
            content="Beautiful sunrise in Kyoto today! Japan is incredible.",
            created_at=base_time - timedelta(minutes=5),
            likes=2,
            views=10,
            has_media=True
        ),
        Post(
            id="post_8_seen_liked",
            author_id="celebrity",
            content="Super excited to announce our new open-source compiler framework! 🚀",
            created_at=base_time - timedelta(hours=1),
            likes=4500,
            comments=890,
            reposts=720,
            views=35000,
            has_media=True
        ),
        Post(
            id="post_9_dismissed",
            author_id="celebrity",
            content="Don't forget to buy tickets to my upcoming keynote speech!",
            created_at=base_time - timedelta(hours=2),
            likes=300,
            views=4000
        ),
        Post(
            id="post_10_celebrity_fresh",
            author_id="celebrity",
            content="What is your favorite programming language in 2026? Let's discuss.",
            created_at=base_time - timedelta(minutes=40),
            likes=850,
            comments=420,
            reposts=110,
            views=8000
        )
    ]

    # 3. Define Viewer History/Interactions for Personalization Boosts
    # Viewer has liked and reposted tech_guru's old posts (building strong affinity)
    # Viewer has already liked `post_8_seen_liked`
    # Viewer has dismissed `post_9_dismissed`
    viewer_history = [
        Interaction(
            user_id="viewer_1",
            post_id="old_post_1",
            interaction_type=InteractionType.LIKE,
            timestamp=base_time - timedelta(days=2)
        ),
        Interaction(
            user_id="viewer_1",
            post_id="old_post_2",
            interaction_type=InteractionType.REPOST,
            timestamp=base_time - timedelta(days=1)
        ),
        Interaction(
            user_id="viewer_1",
            post_id="post_8_seen_liked",
            interaction_type=InteractionType.LIKE,
            timestamp=base_time - timedelta(minutes=20)
        ),
        Interaction(
            user_id="viewer_1",
            post_id="post_9_dismissed",
            interaction_type=InteractionType.DISMISS,
            timestamp=base_time - timedelta(minutes=10)
        )
    ]

    # Map the historical posts so affinity scores can trace back to author_id
    historical_posts = {
        "old_post_1": Post(id="old_post_1", author_id="tech_guru", content="Old post content", created_at=base_time - timedelta(days=2)),
        "old_post_2": Post(id="old_post_2", author_id="tech_guru", content="Another old post", created_at=base_time - timedelta(days=1)),
        "post_8_seen_liked": posts[7],
        "post_9_dismissed": posts[8]
    }

    return viewer, author_profiles, posts, viewer_history, historical_posts


def run_demonstration():
    base_time = datetime(2026, 6, 18, 12, 0, 0)
    viewer, author_profiles, posts, viewer_history, historical_posts = generate_mock_data(base_time)

    # Initialize Context
    context = RankingContext(
        viewer=viewer,
        viewer_history=viewer_history,
        current_time=base_time
    )
    # Inject author profiles metadata
    context.author_profiles = author_profiles

    # Initialize Ranking Engine
    engine = RankingEngine(seen_multiplier=0.2)

    print("=" * 80)
    print("         SOCIALSPHERE RANKING ENGINE DEMONSTRATION RUN")
    print("=" * 80)
    print(f"Current Time: {base_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Active Viewer: @{viewer.username} (ID: {viewer.id})")
    print(f"Blocked Users: {list(viewer.blocked_user_ids)}")
    print(f"History Size : {len(viewer_history)} interactions recorded")
    print("-" * 80)

    # Execute ranking
    ranked_posts, filtered_reasons = engine.rank_posts(
        posts=posts,
        context=context,
        historical_posts=historical_posts
    )

    # 1. Print Filtered Out Posts
    print("\n🚫 FILTERED CANDIDATE POSTS (Dropped from the Feed):")
    print("-" * 80)
    filter_count = 0
    for post in posts:
        if post.id in filtered_reasons:
            filter_count += 1
            author = author_profiles.get(post.author_id)
            author_handle = f"@{author.username}" if author else f"ID: {post.author_id}"
            print(f"[{filter_count}] Post ID: {post.id}")
            print(f"    Author : {author_handle}")
            print(f"    Content: \"{post.content}\"")
            print(f"    Reason : \033[91m{filtered_reasons[post.id]}\033[0m")
            print("    " + "." * 70)

    # 2. Print Ranked Posts
    print("\n✅ RANKED POSTS (Personalized Feed Order):")
    print("=" * 80)
    print(f"{'Rank':<5} | {'Author':<15} | {'Final Score':<12} | {'Breakdown (Eng / Rec / Auth)':<32} | {'Applied Boosts / Notes'}")
    print("-" * 80)
    for idx, rp in enumerate(ranked_posts, start=1):
        author = author_profiles.get(rp.post.author_id)
        author_name = f"@{author.username}" if author else rp.post.author_id
        
        eng_score = rp.features['engagement']
        rec_score = rp.features['recency']
        auth_score = rp.features['author']
        
        breakdown_str = f"{eng_score:.2f} / {rec_score:.2f} / {auth_score:.2f}"
        
        boosts_str = ", ".join(rp.applied_boosts) if rp.applied_boosts else "None"
        if rp.post.has_media:
            boosts_str = f"Media (+10% Mult), {boosts_str}" if boosts_str != "None" else "Media (+10% Mult)"
            
        print(f"{idx:<5} | {author_name:<15} | \033[92m{rp.score:<12.6f}\033[0m | {breakdown_str:<32} | {boosts_str}")
        print(f"      👉 Content: \"{rp.post.content}\"")
        print("      " + "-" * 70)

    print("\n" + "=" * 80)
    print("Pipeline Execution Completed Successfully!")
    print("=" * 80)


if __name__ == "__main__":
    run_demonstration()
