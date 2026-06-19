-- ==========================================
-- SQL Schema for SocialSphere Ranking System
-- Compatible with PostgreSQL 12+
-- ==========================================

-- 1. ENUMS AND DOMAINS
CREATE TYPE interaction_type_enum AS ENUM (
    'like', 
    'comment', 
    'repost', 
    'click', 
    'share', 
    'dismiss'
);

-- 2. USERS TABLE
CREATE TABLE users (
    id VARCHAR(64) PRIMARY KEY,
    username VARCHAR(100) UNIQUE NOT NULL,
    follower_count INT NOT NULL DEFAULT 0 CHECK (follower_count >= 0),
    following_count INT NOT NULL DEFAULT 0 CHECK (following_count >= 0),
    reputation_score NUMERIC(4, 3) NOT NULL DEFAULT 0.500 CHECK (reputation_score >= 0.0 AND reputation_score <= 1.0),
    is_verified BOOLEAN NOT NULL DEFAULT FALSE,
    is_bot BOOLEAN NOT NULL DEFAULT FALSE,
    bot_probability NUMERIC(4, 3) NOT NULL DEFAULT 0.000 CHECK (bot_probability >= 0.0 AND bot_probability <= 1.0),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- 3. USER BLOCKS TABLE (Blocklists)
CREATE TABLE user_blocks (
    user_id VARCHAR(64) REFERENCES users(id) ON DELETE CASCADE,
    blocked_user_id VARCHAR(64) REFERENCES users(id) ON DELETE CASCADE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    PRIMARY KEY (user_id, blocked_user_id),
    -- Prevent users blocking themselves
    CONSTRAINT chk_no_self_block CHECK (user_id <> blocked_user_id)
);

-- 4. POSTS TABLE
CREATE TABLE posts (
    id VARCHAR(64) PRIMARY KEY,
    author_id VARCHAR(64) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    likes INT NOT NULL DEFAULT 0 CHECK (likes >= 0),
    comments INT NOT NULL DEFAULT 0 CHECK (comments >= 0),
    reposts INT NOT NULL DEFAULT 0 CHECK (reposts >= 0),
    views INT NOT NULL DEFAULT 0 CHECK (views >= 0),
    has_media BOOLEAN NOT NULL DEFAULT FALSE,
    language VARCHAR(10) NOT NULL DEFAULT 'en',
    links TEXT[] NOT NULL DEFAULT '{}',
    db_created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- 5. INTERACTIONS TABLE
CREATE TABLE interactions (
    id BIGSERIAL PRIMARY KEY,
    user_id VARCHAR(64) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    post_id VARCHAR(64) NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    interaction_type interaction_type_enum NOT NULL,
    weight NUMERIC(5, 2) NOT NULL DEFAULT 1.00,
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 6. RANKING LOGS (For offline feedback loop and diagnostics)
CREATE TABLE ranking_logs (
    id BIGSERIAL PRIMARY KEY,
    viewer_id VARCHAR(64) REFERENCES users(id) ON DELETE SET NULL,
    post_id VARCHAR(64) NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    base_score NUMERIC(8, 4) NOT NULL,
    final_score NUMERIC(8, 4) NOT NULL,
    features JSONB NOT NULL, -- Stores engagement, recency, author metrics
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- ==========================================
-- INDEX TUNING FOR MAXIMUM RETRIEVAL SPEED
-- ==========================================

-- Fast lookup of viewer blocks during feed generation
CREATE INDEX idx_user_blocks_user ON user_blocks(user_id);

-- Fetching fresh candidate posts from verified/popular/relevant authors
CREATE INDEX idx_posts_ranking_feed ON posts(created_at DESC, author_id);
CREATE INDEX idx_posts_author ON posts(author_id);

-- Fast lookup of user interactions history to calculate author affinity and filter "seen/dismissed"
CREATE INDEX idx_interactions_user_history ON interactions(user_id, timestamp DESC);
CREATE INDEX idx_interactions_post_lookup ON interactions(post_id);

-- Analyzing patterns in ranking logs
CREATE INDEX idx_ranking_logs_viewer ON ranking_logs(viewer_id, created_at DESC);
CREATE INDEX idx_ranking_logs_post ON ranking_logs(post_id);
