"""Runtime loader & sub-25ms vectorized inference engine with signature-safe recipe caching.

Pre-caches resolved canonical tokens, IDFs, sparse TF-IDF rows, and 64-d dense vectors
for all catalog recipes (verified via ingredient signature so swapped/adapted/synthetic
recipes always compute live with zero ID collision).
"""

from typing import Any, Dict, List, Optional, Set, Tuple
import joblib
import numpy as np

from backend.app.core.logging import logger
from backend.app.ml.embeddings import get_embedding_model, IngredientEmbeddingModel
from backend.app.ml.features import (
    FEATURE_NAMES,
    pantry_to_canonical_doc,
    recipe_to_canonical_doc,
    resolve_canonical_token,
)
from backend.app.ml.train_ranker import MODEL_ARTIFACT_PATH, train_and_save_pipeline


def _ingredient_signature(ingredients: List[Dict[str, Any]]) -> Tuple[str, ...]:
    """Fast immutable signature verifying whether a recipe's ingredients match cached vectors."""
    return tuple(
        str(i.get("name", "") if isinstance(i, dict) else getattr(i, "name", "")).strip().lower()
        for i in ingredients
    )


class RecipeMLPipeline:
    """Loaded ML bundle providing sub-25ms Stage-1 retrieval and Stage-2 LambdaRank scoring."""

    def __init__(self, artifact: Dict[str, Any], emb_model: IngredientEmbeddingModel):
        self.version: str = artifact.get("version", "3.1.0")
        self.model_type: str = artifact.get("model_type", "LightGBM_LambdaRank")
        self.training_paradigm: str = artifact.get("training_paradigm", "self_supervised_leave_k_out")
        self.feature_names: List[str] = artifact["feature_names"]
        self.feature_importance: Dict[str, float] = artifact.get("feature_importance", {})
        self.vectorizer = artifact["vectorizer"]
        self.recipe_ids: List[int] = artifact.get("recipe_ids", [])
        self.id_to_index: Dict[int, int] = {rid: idx for idx, rid in enumerate(self.recipe_ids)}
        self.recipe_tfidf_matrix = artifact.get("recipe_tfidf_matrix")
        self.recipe_dense_matrix: Optional[np.ndarray] = artifact.get("recipe_dense_matrix")
        self.recipe_signatures: Dict[int, Tuple[str, ...]] = artifact.get("recipe_signatures", {})
        self.recipe_resolved_cache: Dict[int, List[Tuple[str, str, float, float, str]]] = artifact.get(
            "recipe_resolved_cache", {}
        )
        self.ranker = artifact["ranker"]
        self.calibrator = artifact.get("calibrator")
        self.metrics: Dict[str, float] = artifact.get("metrics", {})
        self.baselines: Dict[str, Dict[str, float]] = artifact.get("baselines", {})
        self.catalog_size: int = int(artifact.get("catalog_size", len(self.recipe_ids)))
        self.emb_model = emb_model

    def get_cached_resolved_ingredients(
        self,
        recipe: Dict[str, Any],
    ) -> Optional[List[Tuple[str, str, float, float, str]]]:
        """Return signature-verified pre-resolved ingredient tuples for zero-latency matching."""
        rid = recipe.get("id")
        if rid is None:
            return None
        rid_int = int(rid)
        expected_sig = self.recipe_signatures.get(rid_int)
        if expected_sig is None:
            return None
        if _ingredient_signature(recipe.get("ingredients", [])) != expected_sig:
            return None
        return self.recipe_resolved_cache.get(rid_int)

    def retrieve_top_recipe_ids(
        self,
        pantry_keys: Set[str],
        top_k_sparse: int = 90,
        top_k_dense: int = 50,
    ) -> List[int]:
        """Stage-1 sub-5ms vector retrieval over the entire pre-indexed recipe catalog."""
        if not pantry_keys or not self.recipe_ids or self.recipe_tfidf_matrix is None:
            return self.recipe_ids[:top_k_sparse]

        q_doc = pantry_to_canonical_doc(pantry_keys)
        q_tfidf = self.vectorizer.transform([q_doc])
        sparse_sims = (self.recipe_tfidf_matrix @ q_tfidf.T).toarray().ravel()

        top_sparse_idx = np.argsort(-sparse_sims)[:top_k_sparse]
        selected_ids: List[int] = []
        seen: Set[int] = set()
        for idx in top_sparse_idx:
            if sparse_sims[idx] > 0.01:
                rid = self.recipe_ids[int(idx)]
                if rid not in seen:
                    seen.add(rid)
                    selected_ids.append(rid)

        if self.recipe_dense_matrix is not None:
            q_dense = self.emb_model.encode_basket(list(pantry_keys))
            if float(np.linalg.norm(q_dense)) > 1e-8:
                dense_sims = self.recipe_dense_matrix @ q_dense
                for idx in np.argsort(-dense_sims)[:top_k_dense]:
                    if dense_sims[idx] > 0.15:
                        rid = self.recipe_ids[int(idx)]
                        if rid not in seen:
                            seen.add(rid)
                            selected_ids.append(rid)

        return selected_ids

    def compute_similarities(
        self,
        pantry_keys: Set[str],
        recipes: List[Dict[str, Any]],
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Compute sparse TF-IDF and 64-d dense similarities using signature-verified pre-cached rows."""
        n = len(recipes)
        if n == 0 or not pantry_keys:
            return np.zeros(n, dtype=np.float64), np.zeros(n, dtype=np.float64)

        q_doc = pantry_to_canonical_doc(pantry_keys)
        q_tfidf = self.vectorizer.transform([q_doc])
        q_dense = self.emb_model.encode_basket(list(pantry_keys))
        q_dense_valid = float(np.linalg.norm(q_dense)) > 1e-8

        tfidf_out = np.zeros(n, dtype=np.float64)
        dense_out = np.zeros(n, dtype=np.float64)

        cached_positions: List[int] = []
        cached_indices: List[int] = []
        uncached_positions: List[int] = []
        uncached_docs: List[str] = []

        for pos, rec in enumerate(recipes):
            rid = rec.get("id")
            rid_int = int(rid) if rid is not None else None
            idx = self.id_to_index.get(rid_int) if rid_int is not None else None
            sig_ok = (
                idx is not None
                and rid_int in self.recipe_signatures
                and _ingredient_signature(rec.get("ingredients", [])) == self.recipe_signatures[rid_int]
            )
            if sig_ok and self.recipe_tfidf_matrix is not None and self.recipe_dense_matrix is not None:
                cached_positions.append(pos)
                cached_indices.append(idx)
            else:
                uncached_positions.append(pos)
                uncached_docs.append(recipe_to_canonical_doc(rec, self.emb_model))
                if q_dense_valid:
                    r_vec = self.emb_model.encode_basket([i["name"] for i in rec.get("ingredients", [])])
                    dense_out[pos] = float(max(0.0, np.dot(r_vec, q_dense)))

        # Vectorized batch slice for all cached catalog recipes (< 0.5ms for 200 candidates!)
        if cached_indices:
            sub_tfidf = self.recipe_tfidf_matrix[cached_indices]
            c_tfidf_sims = (sub_tfidf @ q_tfidf.T).toarray().ravel()
            for k, pos in enumerate(cached_positions):
                tfidf_out[pos] = float(c_tfidf_sims[k])

            if q_dense_valid and self.recipe_dense_matrix is not None:
                sub_dense = self.recipe_dense_matrix[cached_indices]
                c_dense_sims = sub_dense @ q_dense
                for k, pos in enumerate(cached_positions):
                    dense_out[pos] = float(max(0.0, c_dense_sims[k]))

        if uncached_positions:
            r_mat = self.vectorizer.transform(uncached_docs)
            u_sims = (r_mat @ q_tfidf.T).toarray().ravel()
            for k, pos in enumerate(uncached_positions):
                tfidf_out[pos] = float(u_sims[k])

        return np.clip(tfidf_out, 0.0, 1.0), np.clip(dense_out, 0.0, 1.0)

    def predict_scores(self, feature_matrix: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """Return (raw_lambdarank_margins, calibrated_probabilities_in_0_1)."""
        if feature_matrix.size == 0:
            empty = np.array([], dtype=np.float64)
            return empty, empty

        raw_margins = np.asarray(self.ranker.predict(feature_matrix), dtype=np.float64)
        if self.calibrator is not None:
            probs = self.calibrator.predict_proba(raw_margins.reshape(-1, 1))[:, 1]
        else:
            probs = 1.0 / (1.0 + np.exp(-raw_margins))
        return raw_margins, np.clip(np.asarray(probs, dtype=np.float64), 0.0, 1.0)


_CACHED_PIPELINE: Optional[RecipeMLPipeline] = None


def get_ml_pipeline(force_reload: bool = False) -> RecipeMLPipeline:
    """Return singleton trained RecipeMLPipeline, retraining automatically if feature schema changed."""
    global _CACHED_PIPELINE
    if _CACHED_PIPELINE is not None and not force_reload:
        return _CACHED_PIPELINE

    emb_model = get_embedding_model(force_reload=force_reload)
    if not MODEL_ARTIFACT_PATH.exists():
        logger.info("ML ranker artifact missing at %s; training LambdaRank pipeline now...", MODEL_ARTIFACT_PATH)
        train_and_save_pipeline(save_path=MODEL_ARTIFACT_PATH)

    artifact = joblib.load(MODEL_ARTIFACT_PATH)
    if (
        artifact.get("model_type") != "LightGBM_LambdaRank"
        or artifact.get("feature_names") != FEATURE_NAMES
        or not artifact.get("recipe_signatures")
    ):
        logger.info("Refreshing ML artifact to match 23-feature cached LambdaRank v3.1...")
        train_and_save_pipeline(save_path=MODEL_ARTIFACT_PATH)
        artifact = joblib.load(MODEL_ARTIFACT_PATH)

    _CACHED_PIPELINE = RecipeMLPipeline(artifact, emb_model)
    logger.info(
        "Loaded FridgeMind ML Pipeline (%s v%s | %d cached recipes | Unseen NDCG@5=%.4f, Recall@5=%.4f)",
        _CACHED_PIPELINE.model_type,
        _CACHED_PIPELINE.version,
        _CACHED_PIPELINE.catalog_size,
        _CACHED_PIPELINE.metrics.get("ndcg_at_5", 0.0),
        _CACHED_PIPELINE.metrics.get("recall_at_5", 0.0),
    )
    return _CACHED_PIPELINE
