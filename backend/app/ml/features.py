"""Pure data-driven feature extraction for FridgeMind's ML Learning-to-Rank pipeline.

Uses corpus-learned IDF salience, 64-d SPPMI+SVD distributional embeddings,
ML character n-gram vocabulary resolution, quantity-aware pantry sufficiency,
and real community engagement signals (review counts & Bayesian-smoothed ratings).
"""

import math
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Dict, List, Optional, Set, Tuple
import numpy as np

from backend.app.ml.normalizer import (
    canonical_ingredient_key,
    get_ingredient_match_strength,
)
from backend.app.ml.embeddings import get_embedding_model, IngredientEmbeddingModel
from backend.app.schemas.ingredients import IngredientItem
from backend.app.schemas.recipes import PreferencesInput


EFFORT_LEVELS = {"lazy": 1, "easy": 2, "chef": 3}

FEATURE_NAMES: List[str] = [
    "idf_coverage",
    "idf_pantry_util",
    "idf_jaccard",
    "max_matched_idf",
    "max_missing_idf",
    "mean_missing_idf",
    "raw_coverage",
    "pantry_utilization",
    "matched_count_norm",
    "missing_count_norm",
    "recipe_len_norm",
    "tfidf_cosine",
    "dense_emb_cosine",
    "emb_missing_sub_sim",
    "exact_match_ratio",
    "quantity_sufficiency",
    "use_first_rescue_ratio",
    "use_first_count_norm",
    "taste_overlap",
    "effort_alignment",
    "time_fit",
    "log_review_count",
    "bayesian_rating",
]

_STRAY_LEADING_UNITS_RE = re.compile(
    r"^(?:cups?|cubes?|cans?|jars?|packages?|boxes?|bags?|tbsp|tsp|ounces?|oz|pounds?|lbs?|slices?|cloves?|stalks?|bunches?)\s+",
    re.IGNORECASE,
)

_UNICODE_FRACTIONS = {
    "¼": 0.25, "½": 0.5, "¾": 0.75, "⅓": 0.33, "⅔": 0.67, "⅛": 0.125,
}


@dataclass
class IngredientMatchDetails:
    """Data-driven breakdown of pantry vs recipe ingredient alignment."""

    idf_coverage: float
    idf_pantry_util: float
    idf_jaccard: float
    max_matched_idf: float
    max_missing_idf: float
    mean_missing_idf: float
    raw_coverage: float
    pantry_utilization: float
    emb_missing_sub_sim: float
    exact_match_ratio: float
    quantity_sufficiency: float
    use_first_rescue_ratio: float
    matched_count: int
    total_count: int
    missing_count: int
    matched_names: List[str]
    missing_names: List[str]
    rescued_use_first: List[str]
    learned_soft_swaps: List[Tuple[str, str, float]]


def parse_minutes(time_str: Optional[str], default: int = 20) -> Optional[int]:
    """Extract numeric minutes from strings like '15 min', '30 min', 'Any time ⏰'."""
    if not time_str:
        return None
    lower = time_str.strip().lower()
    if "any" in lower:
        return None
    match = re.search(r"(\d+)", lower)
    if match:
        return int(match.group(1))
    return default


def parse_qty_string_to_grams(name: str, qty_str: Optional[str]) -> Optional[float]:
    """Parse user pantry quantity string (e.g. '6', '500ml', '200g', '½ loaf') into approx grams."""
    if not qty_str:
        return None
    text = str(qty_str).strip().lower()
    if not text:
        return None

    amount = 0.0
    for ch, val in _UNICODE_FRACTIONS.items():
        if ch in text:
            amount += val
            text = text.replace(ch, " ")

    m = re.match(r"^\s*(\d+(?:\.\d+)?(?:/\d+)?)\s*(.*)$", text)
    rest = text.strip()
    if m:
        num_s = m.group(1)
        if "/" in num_s:
            a, b = num_s.split("/", 1)
            try:
                amount += float(a) / max(1e-6, float(b))
            except ValueError:
                pass
        else:
            try:
                amount += float(num_s)
            except ValueError:
                pass
        rest = m.group(2).strip()

    if amount <= 0:
        return None

    # Treat bare default "1" on non-countable bulk items as unspecified unless countable
    if not rest and abs(amount - 1.0) < 1e-6:
        nl = name.lower()
        if not any(c in nl for c in ("egg", "tomato", "onion", "potato", "avocado", "lemon", "lime", "bell pepper", "tortilla")):
            return None

    unit = rest.split()[0] if rest else ""
    if unit in ("loaf", "loaves"):
        return amount * 450.0

    from backend.app.services.nutrition_service import convert_ingredient_to_grams
    return convert_ingredient_to_grams(name, amount, unit)


@lru_cache(maxsize=8192)
def _cached_resolve_token(raw_name: str, vocab_size: int) -> str:
    cleaned = _STRAY_LEADING_UNITS_RE.sub("", raw_name.strip())
    if re.search(r"\bsalt\s+and\s+(?:ground\s+)?(?:black\s+)?pepper\b", cleaned, re.IGNORECASE):
        return "salt"
    key = canonical_ingredient_key(cleaned)
    if not key:
        return ""
    model = get_embedding_model()
    if key in model.token_to_idx:
        return key
    resolved = model.resolve_to_vocab(key, min_sim=0.76)
    return resolved or key


def resolve_canonical_token(raw_name: str, emb_model: Optional[IngredientEmbeddingModel] = None) -> str:
    """Resolve raw ingredient text using canonical key + ML character n-gram fallback (cached)."""
    if not raw_name or not raw_name.strip():
        return ""
    model = emb_model or get_embedding_model()
    return _cached_resolve_token(raw_name.strip(), len(model.vocab))


def recipe_to_canonical_doc(recipe: Dict[str, Any], emb_model: Optional[IngredientEmbeddingModel] = None) -> str:
    """Convert recipe ingredients into whitespace-separated canonical tokens for sparse TF-IDF."""
    model = emb_model or get_embedding_model()
    tokens: List[str] = []
    for item in recipe.get("ingredients", []):
        raw = item.get("name", "") if isinstance(item, dict) else getattr(item, "name", "")
        tok = resolve_canonical_token(str(raw), model)
        if tok:
            tokens.append(tok.replace(" ", "_"))
    return " ".join(tokens)


def pantry_to_canonical_doc(pantry_keys: Set[str]) -> str:
    """Convert canonical pantry keys into a TF-IDF query document."""
    return " ".join(k.replace(" ", "_") for k in sorted(pantry_keys) if k)


def analyze_ingredient_match(
    recipe_ingredients: List[Dict[str, Any]],
    pantry_keys: Set[str],
    use_first_keys: Optional[Set[str]] = None,
    emb_model: Optional[IngredientEmbeddingModel] = None,
    pantry_grams_map: Optional[Dict[str, float]] = None,
    pre_resolved: Optional[List[Tuple[str, str, float, float, str]]] = None,
) -> IngredientMatchDetails:
    """Compute corpus-IDF, quantity-sufficiency, and embedding match statistics.

    Accepts optional `pre_resolved` tuples `(raw_name, resolved_key, idf, amount, unit)`
    from the in-memory recipe cache for sub-millisecond per-candidate scoring.
    """
    if not recipe_ingredients and not pre_resolved:
        return IngredientMatchDetails(
            idf_coverage=0.0,
            idf_pantry_util=0.0,
            idf_jaccard=0.0,
            max_matched_idf=0.0,
            max_missing_idf=0.0,
            mean_missing_idf=0.0,
            raw_coverage=0.0,
            pantry_utilization=0.0,
            emb_missing_sub_sim=0.0,
            exact_match_ratio=0.0,
            quantity_sufficiency=1.0,
            use_first_rescue_ratio=0.0,
            matched_count=0,
            total_count=0,
            missing_count=0,
            matched_names=[],
            missing_names=[],
            rescued_use_first=[],
            learned_soft_swaps=[],
        )

    model = emb_model or get_embedding_model()
    use_first = use_first_keys or set()
    p_grams = pantry_grams_map or {}

    pantry_idfs = {pk: model.get_idf(pk) for pk in pantry_keys}
    total_pantry_idf = sum(pantry_idfs.values())
    pantry_vecs = {pk: model.get_vector(pk) for pk in pantry_keys}

    recipe_total_idf = 0.0
    matched_idf = 0.0
    matched_idfs: List[float] = []
    missing_idfs: List[float] = []
    missing_sub_sims: List[float] = []
    qty_ratios: List[float] = []

    exact_matches = 0
    matched_names: List[str] = []
    missing_names: List[str] = []
    rescued_use_first: List[str] = []
    learned_soft_swaps: List[Tuple[str, str, float]] = []

    used_pantry_keys: Set[str] = set()
    rescued_pantry_keys: Set[str] = set()

    if pre_resolved is not None:
        items_iter = pre_resolved
    else:
        items_iter = []
        for item in recipe_ingredients:
            raw_name = str(item.get("name", "") if isinstance(item, dict) else getattr(item, "name", "")).strip()
            if not raw_name:
                continue
            r_key = resolve_canonical_token(raw_name, model)
            r_idf = model.get_idf(r_key)
            amt = float(item.get("amount", 0.0) if isinstance(item, dict) else getattr(item, "amount", 0.0) or 0.0)
            unit = str(item.get("unit", "") if isinstance(item, dict) else getattr(item, "unit", "") or "")
            items_iter.append((raw_name, r_key, r_idf, amt, unit))

    from backend.app.services.nutrition_service import convert_ingredient_to_grams

    for raw_name, r_key, r_idf, r_amt, r_unit in items_iter:
        recipe_total_idf += r_idf

        best_p_key: Optional[str] = None
        best_strength = 0.0
        for p_key in pantry_keys:
            strength = get_ingredient_match_strength(p_key, r_key)
            if strength > best_strength:
                best_strength = strength
                best_p_key = p_key
                if strength == 1.0:
                    break

        if best_p_key is not None and best_strength > 0.0:
            matched_idf += r_idf * best_strength
            matched_idfs.append(r_idf)
            matched_names.append(raw_name)
            used_pantry_keys.add(best_p_key)
            if best_strength >= 0.99:
                exact_matches += 1
            if best_p_key in use_first:
                rescued_use_first.append(raw_name)
                rescued_pantry_keys.add(best_p_key)

            # Quantity sufficiency check when both pantry and recipe have valid quantities
            have_g = p_grams.get(best_p_key)
            if have_g is not None and r_amt > 0:
                need_g = convert_ingredient_to_grams(raw_name, r_amt, r_unit)
                if need_g > 0:
                    qty_ratios.append(min(1.0, have_g / need_g))
        else:
            missing_names.append(raw_name)
            missing_idfs.append(r_idf)

            r_vec = model.get_vector(r_key)
            best_sub_sim = 0.0
            best_sub_pk: Optional[str] = None
            if r_vec is not None:
                for pk, pv in pantry_vecs.items():
                    if pv is not None:
                        sim = float(np.dot(r_vec, pv))
                        if sim > best_sub_sim:
                            best_sub_sim = sim
                            best_sub_pk = pk
            missing_sub_sims.append(max(0.0, best_sub_sim))
            if best_sub_pk and best_sub_sim >= 0.58:
                learned_soft_swaps.append((raw_name, best_sub_pk.title(), round(best_sub_sim, 3)))

    total_cnt = len(matched_names) + len(missing_names)
    matched_cnt = len(matched_names)
    missing_cnt = len(missing_names)

    used_pantry_idf = sum(pantry_idfs[pk] for pk in used_pantry_keys)
    idf_cov = (matched_idf / recipe_total_idf) if recipe_total_idf > 0 else 0.0
    idf_pantry_util = (used_pantry_idf / total_pantry_idf) if total_pantry_idf > 0 else 0.0
    union_idf = recipe_total_idf + total_pantry_idf - used_pantry_idf
    idf_jaccard = (matched_idf / union_idf) if union_idf > 0 else 0.0

    raw_cov = (matched_cnt / total_cnt) if total_cnt > 0 else 0.0
    pantry_util = (len(used_pantry_keys) / len(pantry_keys)) if pantry_keys else 0.0
    exact_ratio = (exact_matches / matched_cnt) if matched_cnt > 0 else 0.0
    use_first_ratio = (len(rescued_pantry_keys) / len(use_first)) if use_first else 0.0
    qty_sufficiency = float(np.mean(qty_ratios)) if qty_ratios else (1.0 if matched_cnt > 0 else 0.0)

    return IngredientMatchDetails(
        idf_coverage=round(min(1.0, idf_cov), 4),
        idf_pantry_util=round(min(1.0, idf_pantry_util), 4),
        idf_jaccard=round(min(1.0, max(0.0, idf_jaccard)), 4),
        max_matched_idf=round(max(matched_idfs) if matched_idfs else 0.0, 4),
        max_missing_idf=round(max(missing_idfs) if missing_idfs else 0.0, 4),
        mean_missing_idf=round(float(np.mean(missing_idfs)) if missing_idfs else 0.0, 4),
        raw_coverage=round(raw_cov, 4),
        pantry_utilization=round(min(1.0, pantry_util), 4),
        emb_missing_sub_sim=round(float(np.mean(missing_sub_sims)) if missing_sub_sims else 1.0, 4),
        exact_match_ratio=round(exact_ratio, 4),
        quantity_sufficiency=round(min(1.0, max(0.0, qty_sufficiency)), 4),
        use_first_rescue_ratio=round(min(1.0, use_first_ratio), 4),
        matched_count=matched_cnt,
        total_count=total_cnt,
        missing_count=missing_cnt,
        matched_names=matched_names,
        missing_names=missing_names,
        rescued_use_first=rescued_use_first,
        learned_soft_swaps=learned_soft_swaps,
    )


def compute_taste_score(recipe_tastes: List[str], user_tastes: List[str]) -> float:
    """Calculate taste alignment in [0.25, 1.0]."""
    if not user_tastes:
        return 0.75
    r_set = {str(t).lower() for t in recipe_tastes}
    u_set = {str(t).lower() for t in user_tastes}
    overlap = len(r_set.intersection(u_set))
    if overlap > 0:
        return min(1.0, 0.6 + (0.4 * (overlap / len(u_set))))
    return 0.25


def compute_effort_score(recipe_effort: str, user_effort: Optional[str]) -> float:
    """Calculate cooking effort alignment in [0.30, 1.0]."""
    if not user_effort:
        return 0.8
    r_level = EFFORT_LEVELS.get(str(recipe_effort).lower(), 2)
    u_level = EFFORT_LEVELS.get(str(user_effort).lower(), 2)
    diff = abs(r_level - u_level)
    if diff == 0:
        return 1.0
    if diff == 1:
        return 0.65
    return 0.30


def compute_time_fit_score(recipe_time: str, user_time: Optional[str]) -> float:
    """Calculate how well recipe prep time fits the user's time budget."""
    budget = parse_minutes(user_time, default=0)
    if not budget:
        return 0.85
    rec_mins = parse_minutes(recipe_time, default=20) or 20
    if rec_mins <= budget:
        return 1.0
    over_ratio = (rec_mins - budget) / max(10.0, float(budget))
    return round(max(0.1, 1.0 - 0.75 * over_ratio), 4)


def compute_practicality_score(recipe: Dict[str, Any], matched_count: int, total_count: int) -> float:
    """Estimate cooking practicality based on prep time and missing ingredients ratio."""
    missing_ratio = (total_count - matched_count) / max(1, total_count)
    ingredient_feasibility = 1.0 - (0.7 * missing_ratio)
    minutes = parse_minutes(recipe.get("time", "20 min"), default=20) or 20
    time_factor = 1.0 if minutes <= 15 else 0.85 if minutes <= 30 else 0.70
    return round(0.6 * ingredient_feasibility + 0.4 * time_factor, 4)


def extract_feature_vector(
    recipe: Dict[str, Any],
    match: IngredientMatchDetails,
    preferences: PreferencesInput,
    tfidf_cosine: float = 0.0,
    dense_emb_cosine: float = 0.0,
) -> np.ndarray:
    """Build the 23-dimensional data-driven feature vector for LightGBM LambdaRank."""
    taste_score = compute_taste_score(recipe.get("tastes", []), preferences.tastes)
    effort_score = compute_effort_score(recipe.get("effort", "easy"), preferences.effort)
    time_fit = compute_time_fit_score(recipe.get("time", "20 min"), preferences.time)

    review_count = int(recipe.get("review_count", 0) or 0)
    rating = float(recipe.get("rating", 4.5) or 4.5)
    bayesian_rating = ((rating * review_count) + (4.5 * 10.0)) / (review_count + 10.0) / 5.0
    log_reviews = min(1.0, math.log1p(review_count) / 8.0)

    return np.array(
        [
            match.idf_coverage,
            match.idf_pantry_util,
            match.idf_jaccard,
            min(1.0, match.max_matched_idf / 1.15),
            min(1.0, match.max_missing_idf / 1.15),
            min(1.0, match.mean_missing_idf / 1.15),
            match.raw_coverage,
            match.pantry_utilization,
            float(min(10, match.matched_count)) / 10.0,
            float(min(12, match.missing_count)) / 12.0,
            float(min(15, match.total_count)) / 15.0,
            float(max(0.0, min(1.0, tfidf_cosine))),
            float(max(0.0, min(1.0, dense_emb_cosine))),
            match.emb_missing_sub_sim,
            match.exact_match_ratio,
            match.quantity_sufficiency,
            match.use_first_rescue_ratio,
            float(min(3, len(match.rescued_use_first))) / 3.0,
            taste_score,
            effort_score,
            time_fit,
            log_reviews,
            bayesian_rating,
        ],
        dtype=np.float64,
    )


def pantry_items_to_keys(
    pantry: List[IngredientItem],
    emb_model: Optional[IngredientEmbeddingModel] = None,
) -> Tuple[Set[str], Set[str]]:
    """Extract ML-resolved canonical pantry keys and 'use_first' keys."""
    model = emb_model or get_embedding_model()
    pantry_keys: Set[str] = set()
    use_first_keys: Set[str] = set()
    for item in pantry:
        key = resolve_canonical_token(item.name, model)
        if not key:
            continue
        pantry_keys.add(key)
        if getattr(item, "shelf", None) == "use_first":
            use_first_keys.add(key)
    return pantry_keys, use_first_keys


def pantry_items_to_grams(
    pantry: List[IngredientItem],
    emb_model: Optional[IngredientEmbeddingModel] = None,
) -> Dict[str, float]:
    """Build canonical_key -> available grams map for quantity-aware matching."""
    model = emb_model or get_embedding_model()
    out: Dict[str, float] = {}
    for item in pantry:
        key = resolve_canonical_token(item.name, model)
        if not key:
            continue
        grams = parse_qty_string_to_grams(item.name, getattr(item, "qty", None))
        if grams is not None and grams > 0:
            out[key] = out.get(key, 0.0) + grams
    return out
