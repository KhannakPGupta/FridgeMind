"""Runtime loader & sub-10ms vectorized inference engine for FridgeMind's ML pipeline.

Loads both serialized artifacts:
1. ingredient_embeddings.joblib (32k-basket SPPMI+SVD 64-d embeddings, corpus IDF, char n-gram normalizer)
2. recipe_ranker.joblib (Pre-indexed 4,678-recipe TF-IDF + Dense matrices, LightGBM LambdaRank, Platt calibrator)
"""

from typing import Any, Dict, List, Optional, Set, Tuple
import joblib
import numpy as np

from backend.app.core.logging import logger
from backend.app.ml.embeddings import get_embedding_model, IngredientEmbeddingModel
from backend.app.ml.features import (
    pantry_to_canonical_doc,
    recipe_to_canonical_doc,
)
from backend.app.ml.train_ranker import MODEL_ARTIFACT_PATH, train_and_save_pipeline


class RecipeMLPipeline:
    """Loaded ML bundle providing fast Stage-1 vector retrieval and Stage-2 LambdaRank scoring."""

    def __init__(self, artifact: Dict[str, Any], emb_model: IngredientEmbeddingModel):
        self.version: str = artifact.get("version", "3.0.0")
        self.model_type: str = artifact.get("model_type", "LightGBM_LambdaRank")
        self.training_paradigm: str = artifact.get("training_paradigm", "self_supervised_leave_k_out")
        self.feature_names: List[str] = artifact["feature_names"]
        self.feature_importance: Dict[str, float] = artifact.get("feature_importance", {})
        self.vectorizer = artifact["vectorizer"]
        self.recipe_ids: List[int] = artifact.get("recipe_ids", [])
        self.id_to_index: Dict[int, int] = {rid: idx for idx, rid in enumerate(self.recipe_ids)}
        self.recipe_tfidf_matrix = artifact.get("recipe_tfidf_matrix")
        self.recipe_dense_matrix: Optional[np.ndarray] = artifact.get("recipe_dense_matrix")
        self.ranker = artifact["ranker"]
        self.calibrator = artifact.get("calibrator")
        self.metrics: Dict[str, float] = artifact.get("metrics", {})
        self.baselines: Dict[str, Dict[str, float]] = artifact.get("baselines", {})
        self.catalog_size: int = int(artifact.get("catalog_size", len(self.recipe_ids)))
        self.emb_model = emb_model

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
        """Compute sparse TF-IDF and 64-d dense embedding cosine similarities for candidates."""
        n = len(recipes)
        if n == 0 or not pantry_keys:
            return np.zeros(n, dtype=np.float64), np.zeros(n, dtype=np.float64)

        q_doc = pantry_to_canonical_doc(pantry_keys)
        q_tfidf = self.vectorizer.transform([q_doc])
        q_dense = self.emb_model.encode_basket(list(pantry_keys))
        q_dense_valid = float(np.linalg.norm(q_dense)) > 1e-8

        tfidf_out = np.zeros(n, dtype=np.float64)
        dense_out = np.zeros(n, dtype=np.float64)

        # Compute exact live sparse TF-IDF & dense 64-d embedding similarities (< 2ms for 200 candidates)
        # so adapted, swapped, or newly synthesized recipes never collide with stale cached IDs.
        r_docs = [recipe_to_canonical_doc(rec, self.emb_model) for rec in recipes]
        r_mat = self.vectorizer.transform(r_docs)
        tfidf_out = (r_mat @ q_tfidf.T).toarray().ravel()

        if q_dense_valid:
            for pos, rec in enumerate(recipes):
                r_vec = self.emb_model.encode_basket([i["name"] for i in rec.get("ingredients", [])])
                dense_out[pos] = float(max(0.0, np.dot(r_vec, q_dense)))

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
            # Sigmoid fallback
            probs = 1.0 / (1.0 + np.exp(-raw_margins))
        return raw_margins, np.clip(np.asarray(probs, dtype=np.float64), 0.0, 1.0)


_CACHED_PIPELINE: Optional[RecipeMLPipeline] = None


def get_ml_pipeline(force_reload: bool = False) -> RecipeMLPipeline:
    """Return singleton trained RecipeMLPipeline, training on-demand if artifact is absent."""
    global _CACHED_PIPELINE
    if _CACHED_PIPELINE is not None and not force_reload:
        return _CACHED_PIPELINE

    emb_model = get_embedding_model(force_reload=force_reload)
    if not MODEL_ARTIFACT_PATH.exists():
        logger.info("ML ranker artifact missing at %s; training LambdaRank pipeline now...", MODEL_ARTIFACT_PATH)
        train_and_save_pipeline(save_path=MODEL_ARTIFACT_PATH)

    artifact = joblib.load(MODEL_ARTIFACT_PATH)
    # Auto-retrain if older v2 schema artifact is present
    if artifact.get("model_type") != "LightGBM_LambdaRank":
        logger.info("Upgrading legacy ML artifact to LightGBM LambdaRank v3.0...")
        train_and_save_pipeline(save_path=MODEL_ARTIFACT_PATH)
        artifact = joblib.load(MODEL_ARTIFACT_PATH)

    _CACHED_PIPELINE = RecipeMLPipeline(artifact, emb_model)
    logger.info(
        "Loaded FridgeMind ML Pipeline (%s v%s | %d recipes | Unseen NDCG@5=%.4f, Recall@5=%.4f)",
        _CACHED_PIPELINE.model_type,
        _CACHED_PIPELINE.version,
        _CACHED_PIPELINE.catalog_size,
        _CACHED_PIPELINE.metrics.get("ndcg_at_5", 0.0),
        _CACHED_PIPELINE.metrics.get("recall_at_5", 0.0),
    )
    return _CACHED_PIPELINE
