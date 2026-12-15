<div align="center">

# 🍳 FridgeMind
### *ML-Powered Fridge-to-Recipe Assistant & Kitchen Companion*

[![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LightGBM](https://img.shields.io/badge/LightGBM-LambdaRank_v3.1-9C27B0?style=for-the-badge)](https://lightgbm.readthedocs.io/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-TF--IDF_+_SVD-F7931E?style=for-the-badge&logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)
[![Tailwind CSS v4](https://img.shields.io/badge/Tailwind_CSS-v4.0-06B6D4?style=for-the-badge&logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)
[![SQLite FTS5](https://img.shields.io/badge/SQLite-FTS5_Indexed-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/fts5.html)
[![Tests Passing](https://img.shields.io/badge/Pytest-58%2F58_Passing-brightgreen?style=for-the-badge&logo=pytest&logoColor=white)](https://pytest.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](LICENSE)

<br/>

**FridgeMind** matches whatever is in your fridge to **4,678 real recipes** using a **two-stage Machine Learning pipeline** (SPPMI+SVD ingredient embeddings + **23-feature LightGBM LambdaRank**), strict dietary hard filters, ML-discovered substitutions, live USDA nutrition recalculation, and an interactive cooking mode.

[ML Pipeline](#-ml-pipeline-architecture) • [Benchmarks](#-out-of-sample-ml-benchmarks) • [Frontend Features](#-frontend--cooking-mode) • [API Reference](#-complete-rest-api-reference) • [Quick Start](#-quick-start-guide) • [Deployment](#-cloud-deployment)

---

</div>

## 📊 At A Glance

| Dimension | Metric | Detail |
| :--- | :--- | :--- |
| 📚 **Indexed Catalog** | **4,678 Real Recipes** | 4,498 real Allrecipes dishes + 180 curated world dishes across 19 cuisines |
| 🧺 **Embedding Corpus** | **37,347 Recipe Baskets** | Real ingredient co-occurrence corpus powering SPPMI+SVD embeddings |
| 🧠 **Learned Vocabulary** | **3,849 Ingredients** | 64-d distributional vectors, corpus-learned IDF salience & char n-gram typo normalizer |
| 🎯 **Stage-2 Ranker** | **LightGBM LambdaRank v3.1** | 136 boosted trees over **23 features** (incl. `quantity_sufficiency`) + Platt match calibration |
| 📈 **Unseen-Recipe NDCG@5** | **0.9471** (`Recall@5: 98.44%`) | Evaluated strictly out-of-sample on 450 held-out recipes (+19.2 pts over TF-IDF) |
| ⚡ **Cached Inference** | **~2 ms Stage-1 / ~31 ms Stage-2** | Signature-verified per-recipe vector/token cache + LRU substitution caching |
| 🔄 **Culinary Swaps** | **Curated + ML-Discovered** | Distributional context swaps across 3,849 ingredients + 1-click step rewriting |
| ♻️ **Online Learning** | **Auto-Retrain Loop** | Logs `view`, `save`, `swap`, `cook_complete` actions & auto-retrains every 50 events |
| 🧪 **Automated Tests** | **58 / 58 Passing** | Full coverage across ML ranker, autocomplete, quantity scoring, hard filters, swaps & APIs |

---

## 🧠 ML Pipeline Architecture

FridgeMind replaces hardcoded recipe-scoring heuristics with an end-to-end, data-driven ML pipeline:

```mermaid
flowchart LR
    subgraph Train["Offline Training (Real Data)"]
        D["37,347 Real Recipes<br/>(Allrecipes)"] --> E["Ingredient Embeddings<br/>(SPPMI + SVD + IDF)"]
        D --> DB[("SQLite Catalog<br/>4,678 Recipes + FTS5")]
        E --> L["LightGBM LambdaRank v3.1<br/>(Leave-k-out + Feedback)"]
        DB --> L
    end

    subgraph Live["Live Recommendation"]
        U["User Ingredients + Qty<br/>+ Vibe / Diet"] --> N["ML Normalizer &<br/>Typo Autocomplete"]
        N --> R1["Stage 1: Retrieval<br/>(FTS5 + TF-IDF + 64-d Embeddings)"]
        DB --> R1
        R1 --> F["Allergy / Diet<br/>Hard Filter"]
        F --> R2["Stage 2: Re-Rank<br/>(LightGBM LambdaRank<br/>+ Platt Match %)"]
        L --> R2
        R2 --> OUT["Ranked Recipes<br/>+ ML Swaps + Nutrition"]
    end

    OUT -->|"View / Save / Swap / Cook"| FB[("user_feedback<br/>Table")]
    FB -->|"Auto-Retrain (every 50 events)"| L
```

### How Each Stage Works

1. **ML Ingredient Resolution & Live Autocomplete (`backend/app/ml/embeddings.py`, `backend/app/ml/normalizer.py`, `backend/app/api/ingredients.py`)**
   - Resolves regional aliases (`palak` → `Spinach`, `aloo` → `Potato`, `curd`/`dahi` → `Yogurt`) and recovers typos (`brocoli` → `Broccoli`) via a **character n-gram TF-IDF nearest-neighbor model** (`ngram_range=(3, 5)`) over 3,849 learned ingredients.
   - Safe canonical matching eliminates substring false positives (`Egg` ≠ `Eggplant`, `Milk` ≠ `Coconut Milk`, `Rice` ≠ `Rice Paper`/`Rice Vinegar`, `Corn` ≠ `Cornstarch`, `Peas` ≠ `Chickpeas`).

2. **Distributional Ingredient Embeddings (`backend/app/ml/artifacts/ingredient_embeddings.joblib`)**
   - Built from **37,347 real culinary baskets** using **Shifted Positive Pointwise Mutual Information (SPPMI)** + **64-d `TruncatedSVD`**.
   - Learns **sublinear corpus IDF salience** automatically (down-weighting staples like `salt`/`water` while boosting hero ingredients like `paneer`, `salmon`, `chicken`, `spinach`).
   - Powers **ML-discovered substitutions**: candidates with high distributional context similarity and low direct co-occurrence surface automatically as culinary swaps.

3. **Stage-1 Multi-Index Retrieval (`backend/app/services/recipe_service.py`, `backend/app/ml/model_store.py`)**
   - Combines **SQLite FTS5 (`porter unicode61` BM25)** + **Sparse TF-IDF cosine** + **64-d Dense Culinary Embedding cosine** over precomputed, signature-verified per-recipe caches for all 4,678 recipes.

4. **Deterministic Dietary & Allergy Hard Filters (`backend/app/ml/hard_filters.py`)**
   - Enforces `Vegetarian`, `Vegan`, `Dairy-free`, `Egg-free`, `Gluten-free`, `Nut-free`, and `High-protein` deterministically on canonical ingredients (with plant-based exceptions for `Eggplant` and `Coconut Milk`, and zero silent allergen fallbacks).

5. **Stage-2 LightGBM LambdaRank v3.1 + Platt Calibration (`backend/app/ml/train_ranker.py`, `backend/app/ml/ranking.py`)**
   - Trained via **self-supervised leave-$k$-out recipe reconstruction** on a strict **80/20 recipe-level split** plus logged `user_feedback` interactions — **no hand-coded training label formula**.
   - Scores candidates across **23 features** (`pantry_utilization`, `tfidf_cosine`, `idf_coverage`, `quantity_sufficiency`, `idf_jaccard`, `dense_emb_cosine`, `emb_missing_sub_sim`, `use_first_rescue_ratio`, `taste_overlap`, `effort_alignment`, `time_fit`, `bayesian_rating`, etc.).
   - Applies **Platt scaling** to map raw LambdaRank margins into calibrated, honest `0%–99%` match probabilities.

---

## 📈 Out-of-Sample ML Benchmarks

Evaluated on **450 completely unseen Allrecipes dishes** competing against all **4,678 recipes** in the catalog (candidate order randomized per query to eliminate positional bias):

| Model | NDCG@5 | NDCG@10 | Recall@1 | Recall@5 | MRR |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Unsupervised TF-IDF Cosine | 0.7553 | 0.7768 | 64.67% | 83.11% | 0.7318 |
| Linear Logistic Ranker | 0.9115 | 0.9188 | 84.89% | 98.00% | 0.9091 |
| **LightGBM LambdaRank v3.1 (136 trees)** | **0.9471** | **0.9531** | **89.33%** | **98.44%** | **0.9351** |

Top learned features by gain: `pantry_utilization` (52.6%), `tfidf_cosine` (12.9%), `idf_coverage` (10.1%), `quantity_sufficiency` (6.8%), `idf_jaccard` (6.1%).

---

## ✨ Frontend & Cooking Mode

Modular React 19 + TypeScript + Tailwind CSS v4 frontend organized under `src/screens/`, `src/components/`, and `src/utils/`:
- **Live Typo-Tolerant Autocomplete & Bulk Paste:** Keyboard-navigable ML ingredient suggestions (`GET /api/ingredients/suggest`) with quantity prefix preservation and comma/semicolon/newline bulk paste splitting.
- **Smart Results Filtering:** Filter ranked dishes by **Missing ≤ 1 item**, **≤ 15 min**, **≤ 30 min**, **Cuisine**, and tags, plus Shuffle / Best-Match reset and graceful image fallbacks.
- **Interactive Cooking Mode:** Concurrent multi-step timers (with floating active-timer pills and per-step countdown badges), 1-click **Copy Missing Grocery List**, interactive ingredient swaps, and live USDA nutrition recalculation as servings or swaps change.

---

## 📡 Complete REST API Reference

All endpoints are prefixed with `/api` and documented interactively via Swagger UI at `/docs`:

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service health & configuration readiness |
| `GET` | `/api/ingredients/suggest` | Live prefix, regional-alias & typo-tolerant ML ingredient autocomplete |
| `POST` | `/api/ingredients/recognize` | Multimodal fridge photo detection (Gemini Vision with offline fallback) |
| `POST` | `/api/ingredients/normalize` | Canonical alias, quantity, perishability shelf & ML normalization |
| `POST` | `/api/recipes/recommend` | Two-stage ML retrieval + LightGBM LambdaRank v3.1 recommendations |
| `POST` | `/api/recipes/feedback` | Log real user actions (`view`, `save`, `swap`, `cook_complete`, `skip`) & trigger periodic auto-retrain |
| `GET` | `/api/recipes/ml/status` | Active ML pipeline metadata, unseen-recipe benchmarks & learned feature importances |
| `POST` | `/api/recipes/ml/retrain` | Retrain embeddings + LightGBM LambdaRank (protected by optional `X-Admin-Key`) |
| `GET` | `/api/recipes/catalog/stats` | Live SQLite catalog size, cuisine breakdown & feedback event count |
| `GET` | `/api/recipes/{id}` | Full recipe details, steps, timers & substitutions |
| `GET` | `/api/recipes/{id}/nutrition` | Per-serving & scaled-total nutrition (Allrecipes dataset or USDA calculation) |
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

## ☁️ Cloud Deployment

FridgeMind supports both **single-container Docker deploys** (Render, Railway, Fly.io, Hugging Face Spaces) and **split deploys** (Vercel CDN frontend + Docker ML backend):

- **Backend (Render Blueprint — `render.yaml`):** Connect this repository on Render (**New → Blueprint**, path `render.yaml`) and set `ADMIN_API_KEY` (plus optional `GEMINI_API_KEY`). Includes `libgomp1` in `Dockerfile` for LightGBM on Linux.
- **Frontend (Vercel — `vercel.json`):** Import this repository on Vercel; `vercel.json` proxies `/api/*` directly to your backend URL and production builds automatically default to `/api` (zero CORS configuration needed).
- **Fly.io (`fly.toml`):** Run `fly deploy` from the repo root.

---

## 🔁 Retraining the ML Pipeline

You can re-ingest recipes and retrain both ML artifacts from scratch at any time:

```powershell
# 1. Ingest real Allrecipes recipes from Hugging Face into SQLite (default: 4,500)
python -m backend.app.data.ingest_allrecipes --limit 4500

# 2. Train 64-d SPPMI+SVD ingredient embeddings & char n-gram normalizer
python -m backend.app.ml.embeddings

# 3. Train LightGBM LambdaRank v3.1 + Platt calibrator + precomputed recipe cache
python -m backend.app.ml.train_ranker
```

Or trigger live retraining via API:
```bash
curl -X POST http://localhost:8000/api/recipes/ml/retrain -H "X-Admin-Key: <your-admin-key>"
```

---

## 🧪 Automated Testing Suite

```powershell
# Backend tests (58 passing)
backend\.venv\Scripts\python.exe -m pytest -v

# Frontend typecheck & production build
npm run typecheck
npm run build
```

---

## 📄 License

This project is open-source and distributed under the [MIT License](LICENSE).
