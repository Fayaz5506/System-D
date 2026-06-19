# 🌌 SocialSphere Ranking System

SocialSphere Ranking System is a production-grade, customizable ranking engine designed for feed generation on social media networks. It filters out spam, toxic content, and bot activity, extracts mathematical features, computes weighted engagement and recency, and generates personalized, sorted feeds based on user affinity.

---

## 🔄 System Workflow & Data Flow

Below is the detailed step-by-step pipeline representing how candidate posts are ingested, processed, filtered, scored, personalized, and served to the active viewer:

```mermaid
flowchart TD
    %% Define styles
    classDef startEnd fill:#F1F3F4,stroke:#3C4043,stroke-width:2px,color:#000000;
    classDef filterStage fill:#FCE8E6,stroke:#D93025,stroke-width:1px,color:#000000;
    classDef scoringStage fill:#E8F0FE,stroke:#1A73E8,stroke-width:1px,color:#000000;
    classDef sortingStage fill:#E6F4EA,stroke:#137333,stroke-width:1px,color:#000000;

    %% Workflow nodes
    A([Raw Candidate Posts Ingestion]) --> B{1. Filter Pipeline}
    class A startEnd;
    
    subgraph Filter_Pipeline [Quality & Safety Filtration]
        B --> B1[Blocklist Filter]
        B1 -->|Allowed| B2[Spam Filter]
        B1 -->|Blocked Author| F_Block[Filter & Log: Blocklist Reason]
        
        B2 -->|Allowed| B3[Bot Filter]
        B2 -->|Limit/Pattern Exceeded| F_Spam[Filter & Log: Spam Reason]
        
        B3 -->|Allowed| B4[Toxicity Filter]
        B3 -->|Bot Flagged| F_Bot[Filter & Log: Bot Reason]
        
        B4 -->|Allowed| C[Clean Candidate Posts]
        B4 -->|Profanity Detected| F_Toxic[Filter & Log: Toxic Reason]
    end
    class B1,B2,B3,B4 filterStage;
    class F_Block,F_Spam,F_Bot,F_Toxic filterStage;
    
    C --> D{2. Feature Extractor}
    
    subgraph Feature_Extraction [Normalized Feature Extraction]
        D --> D1[Recency Score: Exponential Decay]
        D --> D2[Engagement Score: Log Normalization]
        D --> D3[Author Score: Blend of Verification, Followers, Reputation]
    end
    class D1,D2,D3 scoringStage;
    
    D1 & D2 & D3 --> E{3. Scoring & Personalization}
    
    subgraph Personalization_Scoring [Scoring Modulators]
        E --> E1[Compute Weighted Base Score]
        E1 --> E2{Post Has Media?}
        E2 -->|Yes| E2_Boost[Apply Media Multiplier * 1.1]
        E2 -->|No| E3
        E2_Boost --> E3
        
        E3{User Interacted Already?}
        E3 -->|Dismissed| E_Hidden[Set Score to 0.0 - Drop Post]
        E3 -->|Seen / Interacted| E_Decay[Apply Seen Multiplier * 0.2]
        E3 -->|No Interactions| E4
        E_Decay --> E4
        
        E4{Author Affinity Score > 0?}
        E4 -->|Yes| E4_Boost[Apply Affinity Boost: tanh affinity / 5 * 0.5]
        E4 -->|No| G_Score[Final Post Score]
        E4_Boost --> G_Score
    end
    class E1,E2,E2_Boost,E3,E_Hidden,E_Decay,E4,E4_Boost,G_Score scoringStage;
    
    G_Score --> H[4. Sorting & Ranking]
    class H sortingStage;
    
    subgraph Sorting_Resolution [Ranking Resolvers]
        H --> H1[Sort by Final Score Descending]
        H1 --> H2[Resolve Score Ties: Newest Post First]
    end
    class H1,H2 sortingStage;
    
    H2 --> Z([Personalized Active Feed served to Viewer])
    class Z startEnd;
```

---

## 📁 File Structure

```
socialsphere_ranking_system/
├── README.md                  # This file (Documentation)
├── requirements.txt           # Package dependencies
├── run_demo.py                # Interactive local simulation demo script
├── src/                       # Core python source package
│   ├── __init__.py            # Module init
│   ├── models.py              # Data models (dataclasses)
│   ├── feature_extractor.py   # Normalized metrics (recency, engagement, author)
│   ├── filters.py             # Quality and security filter pipeline
│   └── ranking_engine.py      # Final scoring algorithm and personalization
├── tests/                     # Automated testing suite
│   ├── __init__.py            # Test module init
│   └── test_ranking.py        # Unit and integration test assertions
└── databases/                 # Relational database configurations
    └── sql_schema.sql         # PostgreSQL schema & performance tuning indexes
```

---

## 📐 Scoring Formulas & Algorithms

### 1. Recency Score (Exponential Decay)
To ensure that fresh content is surfaced, posts are subject to time decay following an exponential model:

$$S_{\text{recency}} = e^{-\lambda \cdot t}$$

Where:
- $t$ is the age of the post in hours: $t = \max\left(0, \frac{\text{CurrentTime} - \text{PostCreatedTime}}{3600}\right)$
- $\lambda$ is the decay constant, calculated from the configured half-life: $\lambda = \frac{\ln(2)}{T_{\text{half-life}}}$ (default $T_{\text{half-life}} = 4.0\text{ hours}$)

---

### 2. Engagement Rate Score
Calculates the ratio of weighted positive interactions relative to overall impressions (views):

$$\text{RawEngagement} = \frac{w_l \cdot \text{likes} + w_c \cdot \text{comments} + w_r \cdot \text{reposts}}{\text{views} + 1}$$

To normalize this score and prevent posts with extremely high view volumes from skewing the model completely, we compress it using a logarithmic function scaled between $[0.0, 1.0]$:

$$S_{\text{engagement}} = \min\left(1.0, \frac{\ln(1 + \text{RawEngagement})}{\ln(1 + \text{MaxExpectedRate})}\right)$$

*(Default weight values: $w_l = 1.0, w_c = 3.0, w_r = 4.0$; Max expected rate: $5.0$)*

---

### 3. Author Score
Combines direct reputation metrics, follower scale, and verification status:

$$S_{\text{author}} = 0.5 \cdot R_{\text{author}} + 0.3 \cdot P_{\text{follower}} + V_{\text{bonus}}$$

Where:
- $R_{\text{author}}$: The baseline author reputation score $[0.0, 1.0]$.
- $P_{\text{follower}}$: Log-scaled popularity, normalized to $1,000,000$ followers: $P_{\text{follower}} = \min\left(1.0, \frac{\ln(1 + \text{Followers})}{\ln(1 + 1,000,000)}\right)$.
- $V_{\text{bonus}}$: Verification boost ($0.2$ if user is verified, else $0.0$).

---

### 4. Combined Base Score
The base score merges the normalized feature scores using configurable weights:

$$Score_{\text{base}} = w_{\text{eng}} \cdot S_{\text{engagement}} + w_{\text{rec}} \cdot S_{\text{recency}} + w_{\text{auth}} \cdot S_{\text{author}}$$

*(Default weights: $w_{\text{eng}} = 0.45, w_{\text{rec}} = 0.35, w_{\text{auth}} = 0.20$)*

---

### 5. Multipliers & Personalization Boosts
- **Media Multiplier**: If the post contains media, the score is multiplied by $1.1$ (configurable).
- **Seen Post Multiplier**: If the user has already liked, commented on, or reposted this post, its score is multiplied by `seen_multiplier` ($0.2$ by default) to keep the feed fresh.
- **Dismiss Policy**: If the user dismissed this post, the final score drops to $0.0$ (removing it from the feed).
- **Author Affinity Boost**: If the user frequently interacts with an author, we calculate an affinity score: $\text{affinity} = \sum \text{InteractionWeights}$. The final score is boosted:
  
  $$Score_{\text{final}} = Score_{\text{base}} \cdot (1.0 + \text{Boost}_{\text{affinity}})$$
  
  Where $\text{Boost}_{\text{affinity}} = \tanh\left(\frac{\text{affinity}}{5.0}\right) \cdot 0.5$.

---

## 🗄️ Database Design

The schema is defined in [sql_schema.sql](file:///Users/fayazshaikh/Desktop/socialsphere_ranking_system%20copy%204/databases/sql_schema.sql) and includes:
- **`users`**: User statistics (followers, reputation) and bot flags.
- **`user_blocks`**: Tracks blocklists to filter clean feeds.
- **`posts`**: Core metrics (likes, comments, views) and content.
- **`interactions`**: Tracks user history (likes, replies, dismissals) with default interaction weights.
- **`ranking_logs`**: Log entries containing feed state, calculated scores, and features.

The schema is optimized with indexes for fast retrieval:
- `idx_user_blocks_user`: Speeds up retrieval of active blocklists.
- `idx_posts_ranking_feed`: Optimized index on `created_at DESC` for feeding candidates.
- `idx_interactions_user_history`: Speeds up author affinity queries based on timestamps.

---

## 🚀 Setup & Testing

### Installation
1. Navigate to the project directory:
   ```bash
   cd "socialsphere_ranking_system copy 4"
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

### Running Tests
Execute the comprehensive test suite using `pytest`:
```bash
python3 -m pytest tests/test_ranking.py -v
```

### Running Interactive Simulator Demo
Execute the interactive command line demo to see the filters and scoring system in action:
```bash
python3 run_demo.py
```
# System-D
