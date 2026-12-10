<div align="center">

# 🍳 FridgeMind
### *The Zero-Waste, ML-Powered Culinary AI & Kitchen Companion*

[![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LightGBM](https://img.shields.io/badge/LightGBM-LambdaRank-9C27B0?style=for-the-badge)](https://lightgbm.readthedocs.io/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-TF--IDF_+_SVD-F7931E?style=for-the-badge&logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)
[![Tailwind CSS v4](https://img.shields.io/badge/Tailwind_CSS-v4.0-06B6D4?style=for-the-badge&logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)
[![SQLite FTS5](https://img.shields.io/badge/SQLite-FTS5_Indexed-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/fts5.html)
[![Tests Passing](https://img.shields.io/badge/Pytest-55%2F55_Passing-brightgreen?style=for-the-badge&logo=pytest&logoColor=white)](https://pytest.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](LICENSE)

<br/>

**Stop staring blankly into your fridge.**  
**FridgeMind** turns whatever is in your kitchen into accurate, low-waste meals using a **two-stage Machine Learning retrieval & LightGBM LambdaRank pipeline** trained on **37,347 real recipes**, **64-d distributional ingredient embeddings**, **SQLite FTS5**, and an **online user feedback loop**.

[ML Pipeline](#-ml-pipeline-architecture) • [Benchmarks](#-out-of-sample-ml-benchmarks) • [API Reference](#-complete-rest-api-reference) • [Quick Start](#-quick-start-guide) • [Retraining](#-retraining-the-ml-pipeline)

---

</div>

## 📊 At A Glance Metrics

| Dimension | Metric | Detail |
| :--- | :--- | :--- |
| 📚 **Indexed Catalog** | **4,678 Real Recipes** | 4,498 real Allrecipes dishes + 180 curated world dishes across 19 cuisines |
| 🧺 **Embedding Corpus** | **37,347 Recipe Baskets** | Real ingredient co-occurrence corpus powering SPPMI+SVD embeddings |
| 🧠 **Learned Vocabulary** | **3,849 Ingredients** | 64-d distributional vectors, corpus-learned IDF salience & char n-gram normalizer |
| 🎯 **Stage-2 Ranker** | **LightGBM LambdaRank** | 113 boosted trees over 22 data-driven features + Platt probability calibration |
| 📈 **Unseen-Recipe NDCG@5** | **0.9035** (`Recall@5: 96.4%`) | Evaluated strictly out-of-sample on 450 held-out recipes (+12.9 pts over TF-IDF) |
| 🔄 **Culinary Swaps** | **Curated + ML-Discovered** | Distributional context swaps across 3,849 ingredients + 1-click step rewriting |
| ♻️ **Online Learning** | **`user_feedback` Loop** | Logs real `view`, `save`, `swap`, and `cook_complete` actions for retraining |
| 🧪 **Automated Tests** | **55 / 55 Passing** | Full coverage across ML ranker, embeddings, hard filters, swaps, nutrition & APIs |

---

## 🧠 ML Pipeline Architecture

FridgeMind replaces hardcoded recipe-scoring heuristics with an end-to-end data-driven ML pipeline:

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

### How Each Stage Works

1. **ML Ingredient Resolution (`backend/app/ml/embeddings.py`, `backend/app/ml/normalizer.py`)**
   - Resolves regional aliases (e.g., `palak` → `Spinach`, `aloo` → `Potato`, `curd` → `Yogurt`) and handles typos/unseen phrases via a **character n-gram TF-IDF nearest-neighbor model** (`ngram_range=(3, 5)`) over the 3,849-ingredient corpus vocabulary.
   - Safe canonical & taxonomy matching eliminates false positives (`Egg` ≠ `Eggplant`, `Milk` ≠ `Coconut Milk`, `Rice` ≠ `Rice Paper`/`Rice Vinegar`, `Corn` ≠ `Cornstarch`, `Peas` ≠ `Chickpeas`).

2. **Distributional Ingredient Embeddings (`backend/app/ml/artifacts/ingredient_embeddings.joblib`)**
   - Built from **37,347 real culinary baskets** using **Shifted Positive Pointwise Mutual Information (SPPMI)** + **64-d `TruncatedSVD`**.
   - Learns **sublinear corpus IDF salience** automatically (down-weighting staples like `salt`/`water` while boosting hero ingredients like `paneer`, `salmon`, `chicken`, `spinach`).
   - Powers **ML-discovered substitutions**: candidates with high distributional context similarity and low direct co-occurrence surface automatically as culinary swaps.

3. **Stage-1 Multi-Index Retrieval (`backend/app/services/recipe_service.py`, `backend/app/ml/model_store.py`)**
   - Combines **SQLite FTS5 (`porter unicode61` BM25)** + **Sparse TF-IDF cosine** + **64-d Dense Culinary Embedding cosine** over all 4,678 recipes without scanning the full database.

4. **Deterministic Dietary & Allergy Hard Filters (`backend/app/ml/hard_filters.py`)**
   - Enforces `Vegetarian`, `Vegan`, `Dairy-free`, `Egg-free`, `Gluten-free`, and `High-protein` strictly on canonical ingredients (with plant-based exceptions for `Eggplant` and `Coconut Milk`, and zero silent allergen fallbacks).

5. **Stage-2 LightGBM LambdaRank + Platt Calibration (`backend/app/ml/train_ranker.py`, `backend/app/ml/ranking.py`)**
   - Trained using **self-supervised leave-$k$-out recipe reconstruction** on a strict **80/20 recipe-level split** (validation queries come strictly from unseen recipes) plus logged `user_feedback` interactions — **no hand-coded training label formula**.
   - Scores candidates across **22 data-driven features** (`tfidf_cosine`, `dense_emb_cosine`, `idf_coverage`, `idf_pantry_util`, `idf_jaccard`, `max_matched_idf`, `max_missing_idf`, `emb_missing_sub_sim`, `pantry_utilization`, `use_first_rescue_ratio`, `taste_overlap`, `effort_alignment`, `time_fit`, `log_review_count`, `bayesian_rating`, etc.).
   - Applies **Platt scaling** to map raw LambdaRank margins into calibrated, honest `0%–99%` match probabilities.

---

## 📈 Out-of-Sample ML Benchmarks

Evaluated on **450 completely unseen Allrecipes dishes** competing against all **4,678 recipes** in the catalog (candidate order randomized per query to eliminate positional bias):

| Model | NDCG@5 | NDCG@10 | Recall@1 | Recall@5 | MRR |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Unsupervised TF-IDF Cosine | 0.7749 | 0.8005 | 69.11% | 83.11% | 0.7594 |
| Linear Logistic Ranker | 0.8605 | 0.8723 | 77.11% | 94.44% | 0.8430 |
| **LightGBM LambdaRank (113 trees)** | **0.9035** | **0.9146** | **81.56%** | **96.44%** | **0.8800** |

Top learned features by gain: `tfidf_cosine` (36.6%), `pantry_utilization` (33.8%), `idf_coverage` (7.3%), `idf_jaccard` (5.3%), `matched_count_norm` (4.0%), `max_matched_idf` (2.4%).

---

## 📡 Complete REST API Reference

All endpoints are prefixed with `/api` and documented interactively via Swagger UI at `/docs`:

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service health & configuration readiness |
| `POST` | `/api/ingredients/recognize` | Multimodal fridge photo detection (Gemini Vision with offline fallback) |
| `POST` | `/api/ingredients/normalize` | Canonical alias, quantity, perishability shelf & ML normalization |
| `POST` | `/api/recipes/recommend` | Two-stage ML retrieval + LightGBM LambdaRank recommendations |
| `POST` | `/api/recipes/feedback` | Log real user actions (`view`, `save`, `swap`, `cook_complete`, `skip`) for online retraining |
| `GET` | `/api/recipes/ml/status` | Active ML pipeline metadata, unseen-recipe benchmarks & learned feature importances |
| `POST` | `/api/recipes/ml/retrain` | Retrain embeddings + LightGBM LambdaRank on the latest catalog & logged feedback |
| `GET` | `/api/recipes/catalog/stats` | Live SQLite catalog size, cuisine breakdown & feedback event count |
| `GET` | `/api/recipes/{id}` | Full recipe details, steps, timers & substitutions |
| `GET` | `/api/recipes/{id}/nutrition` | Per-serving & scaled-total nutrition (real Allrecipes dataset or USDA calculation) |
| `POST` | `/api/recipes/nutrition/calculate` | Live USDA nutrition recalculation for swapped/adapted ingredient lists |
| `GET` | `/api/recipes/substitutions/lookup` | Curated + ML-discovered distributional ingredient swaps |
| `GET` | `/api/recipes/{id}/substitutions` | Feasible swaps for a recipe's ingredients |
| `POST` | `/api/recipes/{id}/substitute` | 1-click recipe adaptation rewriting ingredients, steps & badges |

---

## 🚀 Quick Start Guide

### Option A: Single-Command Docker

```bash
docker compose up --build
```
* **Web UI:** `http://localhost:8000`
* **Swagger Docs:** `http://localhost:8000/docs`

### Option B: Local Dual-Server Development

#### 1. Backend Setup (FastAPI + Python 3.13)
```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# Launch from repo root
cd ..
uvicorn backend.app.main:app --reload --port 8000
```

#### 2. Frontend Setup (React 19 + Vite)
```powershell
npm install
npm run dev
```
Open `http://localhost:8443` in your browser.

---

## 🔁 Retraining the ML Pipeline

You can re-ingest more real recipes and retrain both ML artifacts from scratch at any time:

```powershell
# 1. Ingest real Allrecipes recipes from Hugging Face into SQLite (default: 4,500)
python -m backend.app.data.ingest_allrecipes --limit 4500

# 2. Train 64-d SPPMI+SVD ingredient embeddings & char n-gram normalizer
python -m backend.app.ml.embeddings

# 3. Train LightGBM LambdaRank + Platt calibrator (auto-includes logged user_feedback)
python -m backend.app.ml.train_ranker
```

Or trigger live retraining via API:
```bash
curl -X POST http://localhost:8000/api/recipes/ml/retrain
```

---

## 🧪 Automated Testing Suite

```powershell
# Backend tests (55 passing)
backend\.venv\Scripts\python.exe -m pytest -v

# Frontend typecheck & production build
npm run typecheck
npm run build
```

---

## 📄 License

This project is open-source and distributed under the [MIT License](LICENSE).
