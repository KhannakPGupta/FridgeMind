# 🏛️ FridgeMind — Technical Architecture & Machine Learning Specification

This document describes the data-driven ML architecture, retrieval indices, database schema, and online feedback loop powering **FridgeMind**.

---

## 1. End-to-End ML Pipeline Architecture

```mermaid
flowchart LR
    subgraph Train["Offline Training (Real Data)"]
        D["37,347 Real Recipes<br/>(Allrecipes)"] --> E["Ingredient Embeddings<br/>(SPPMI + SVD + IDF)"]
        D --> DB[("SQLite Catalog<br/>4,678 Recipes + FTS5")]
        E --> L["LightGBM LambdaRank<br/>(Leave-k-out + Feedback)"]
        DB --> L
    end

    subgraph Live["Live Recommendation"]
        U["User Ingredients<br/>+ Vibe / Diet"] --> N["ML Normalizer<br/>(Char n-gram + Aliases)"]
        N --> R1["Stage 1: Retrieval<br/>(FTS5 + TF-IDF + 64-d Embeddings)"]
        DB --> R1
        R1 --> F["Allergy / Diet<br/>Hard Filter"]
        F --> R2["Stage 2: Re-Rank<br/>(LightGBM LambdaRank<br/>+ Platt Match %)"]
        L --> R2
        R2 --> OUT["Ranked Recipes<br/>+ ML Swaps + Nutrition"]
    end

    OUT -->|"View / Save / Swap / Cook"| FB[("user_feedback<br/>Table")]
    FB -->|"Retrain"| L
```

---

## 2. Unsupervised Distributional Ingredient Embeddings (`backend/app/ml/embeddings.py`)

Trained over **37,347 real culinary ingredient baskets** (32,669 Allrecipes + 4,678 catalog recipes) into `backend/app/ml/artifacts/ingredient_embeddings.joblib`:

1. **Corpus-Learned Sublinear IDF Salience:** Automatically down-weights ubiquitous staples (`salt`, `water`, `oil`) and boosts dish-defining hero ingredients (`paneer`, `salmon`, `chicken`, `spinach`) without hardcoded staple lists.
2. **64-d SPPMI + TruncatedSVD Embeddings:** Sparse ingredient co-occurrence matrix $C = B^\top B$ transformed via Shifted Positive PMI ($\max(0, \log\frac{P(i,j)}{P(i)P(j)} - \log 1.5)$) and factorized to 64 L2-normalized dimensions across **3,849 ingredients**.
3. **Character N-gram ML Normalizer:** `TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))` nearest-neighbor resolver handling unseen variants and typos.
4. **Distributional Substitution Discovery:** Ranks swap candidates by high embedding cosine similarity combined with low direct co-occurrence ratio (discovering paradigmatic substitutes rather than complements).

---

## 3. Two-Stage Retrieval & LightGBM LambdaRank (`backend/app/ml/train_ranker.py`)

### Stage 1: Multi-Index Candidate Retrieval
Retrieves ~150–200 candidate recipes across all **4,678 recipes** in milliseconds via:
- **SQLite FTS5 (`porter unicode61` BM25)** over canonical + raw ingredient text
- **Sparse TF-IDF cosine** over pre-indexed recipe documents
- **64-d Dense culinary embedding cosine** over IDF-weighted basket vectors

### Stage 2: LightGBM LambdaRank + Platt Calibration
- **Split:** Strict recipe-level 80/20 split (validation queries originate solely from **450 completely unseen recipes** competing against the entire 4,678-recipe catalog, with candidate order randomized per query).
- **Supervision:** Self-supervised leave-$k$-out recipe reconstruction (target recipe = grade `3`, alternative feasible recipes = `2`, partial overlap = `1`, mined hard negatives = `0`) blended with real `user_feedback` logs (`cook_complete`, `save`, `swap`, `view`, `skip`).
- **22 Features:** `idf_coverage`, `idf_pantry_util`, `idf_jaccard`, `max_matched_idf`, `max_missing_idf`, `mean_missing_idf`, `raw_coverage`, `pantry_utilization`, `matched_count_norm`, `missing_count_norm`, `recipe_len_norm`, `tfidf_cosine`, `dense_emb_cosine`, `emb_missing_sub_sim`, `exact_match_ratio`, `use_first_rescue_ratio`, `use_first_count_norm`, `taste_overlap`, `effort_alignment`, `time_fit`, `log_review_count`, `bayesian_rating`.
- **Unseen-Recipe Validation Metrics:**
  - Unsupervised TF-IDF: `NDCG@5 = 0.7749`, `Recall@5 = 83.11%`, `MRR = 0.7594`
  - Linear Logistic Ranker: `NDCG@5 = 0.8605`, `Recall@5 = 94.44%`, `MRR = 0.8430`
  - **LightGBM LambdaRank (113 trees):** `NDCG@5 = 0.9035`, `NDCG@10 = 0.9146`, `Recall@1 = 81.56%`, `Recall@5 = 96.44%`, `MRR = 0.8800`

---

## 4. Deterministic Dietary Safety (`backend/app/ml/hard_filters.py`)

Dietary and allergy constraints (`Vegetarian`, `Vegan`, `Dairy-free`, `Egg-free`, `Gluten-free`, `High-protein`) are enforced deterministically on canonical ingredients with explicit plant-based exceptions (`Eggplant`, `Coconut Milk`, `Oat Milk`, `Almond Milk`, `Peanut Butter`) and zero silent allergen bypasses.
