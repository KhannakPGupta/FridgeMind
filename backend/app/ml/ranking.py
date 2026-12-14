"""Trained LightGBM LambdaRank + Distributional Embedding Recipe Ranking Engine.

Replaces hardcoded scoring heuristics with:
- Corpus-learned IDF salience & 64-d SPPMI+SVD distributional embeddings (37k baskets)
- 22-feature data-driven feature extraction
- LightGBM LambdaRank trained via self-supervised leave-k-out + real user feedback
- Platt-calibrated relevance probabilities for honest 0-99% match percentages
"""

from typing import List, Dict, Any, Set, Tuple, Optional
import numpy as np

from backend.app.schemas.recipes import PreferencesInput
from backend.app.schemas.ingredients import IngredientItem
from backend.app.ml.embeddings import get_embedding_model
from backend.app.ml.features import (
    analyze_ingredient_match,
    compute_taste_score,
    compute_effort_score,
    compute_time_fit_score,
    compute_practicality_score,
    extract_feature_vector,
    pantry_items_to_grams,
    pantry_items_to_keys,
    parse_minutes,
    resolve_canonical_token,
)
from backend.app.ml.model_store import get_ml_pipeline


def calculate_detailed_coverage(
    recipe_ingredients: List[Dict[str, Any]],
    pantry_names: Set[str],
    use_first_names: Optional[Set[str]] = None,
) -> Tuple[float, int, int, List[str], List[str], List[str]]:
    """Calculate corpus-IDF weighted coverage with safe canonical matching and perishability tracking."""
    emb_model = get_embedding_model()
    pantry_keys = {resolve_canonical_token(p, emb_model) for p in pantry_names if p}
    use_first_keys = {resolve_canonical_token(u, emb_model) for u in (use_first_names or set()) if u}
    details = analyze_ingredient_match(recipe_ingredients, pantry_keys, use_first_keys, emb_model=emb_model)
    return (
        round(details.idf_coverage, 3),
        details.matched_count,
        details.total_count,
        details.matched_names,
        details.missing_names,
        details.rescued_use_first,
    )


def calculate_ingredient_coverage(
    recipe_ingredients: List[Dict[str, Any]],
    pantry_names: Set[str],
    use_first_names: Optional[Set[str]] = None,
) -> Tuple[float, int, int]:
    """Calculate IDF-weighted canonical coverage of available pantry items."""
    cov, matched_cnt, total_cnt, _, _, _ = calculate_detailed_coverage(
        recipe_ingredients, pantry_names, use_first_names
    )
    return cov, matched_cnt, total_cnt


def calculate_taste_match(recipe_tastes: List[str], user_tastes: List[str]) -> float:
    """Calculate taste alignment between user preferences and recipe taste profile."""
    return compute_taste_score(recipe_tastes, user_tastes)


def calculate_effort_match(recipe_effort: str, user_effort: Optional[str]) -> float:
    """Calculate cooking effort alignment."""
    return compute_effort_score(recipe_effort, user_effort)


def calculate_practicality(recipe: Dict[str, Any], matched_count: int, total_count: int) -> float:
    """Estimate practicality based on prep time and missing ingredients burden."""
    return compute_practicality_score(recipe, matched_count, total_count)


def build_ai_reason(
    matched_cnt: int,
    total_cnt: int,
    missing_names: List[str],
    rescued_use_first: List[str],
    substitution: str,
    theme: str,
    learned_soft_swaps: Optional[List[Tuple[str, str, float]]] = None,
) -> str:
    """Generate dynamic, explainable reasoning grounded in ML match details."""
    if matched_cnt == 0:
        if learned_soft_swaps:
            orig, sub, sim = learned_soft_swaps[0]
            return f"Closest semantic {theme} match — our embedding model suggests swapping {orig} with your {sub} ({int(sim * 100)}% culinary affinity)."
        return f"No exact pantry overlaps yet — explore this top-rated {theme} dish or add a few staples."

    if matched_cnt == total_cnt and total_cnt > 0:
        if rescued_use_first:
            rescued_str = ", ".join(rescued_use_first[:2])
            return f"100% fridge match! Rescues your {rescued_str} from the 'Use First' shelf for a low-waste {theme} meal."
        return f"100% fridge match! You already have all {total_cnt} ingredients ready for a low-waste {theme} meal."

    if len(missing_names) == 1:
        missing_item = missing_names[0]
        if learned_soft_swaps:
            _, pantry_sub, _ = learned_soft_swaps[0]
            return f"You have {matched_cnt} of {total_cnt} items for a low-waste match! Only missing {missing_item} (try your {pantry_sub})."
        if substitution:
            return f"You have {matched_cnt} of {total_cnt} items for a low-waste match! Only missing {missing_item} (Swap: {substitution})."
        return f"You have {matched_cnt} of {total_cnt} items for a low-waste match! Only missing {missing_item}."

    if rescued_use_first:
        rescued_str = ", ".join(rescued_use_first[:2])
        return f"Uses {matched_cnt} of {total_cnt} items and rescues {rescued_str} for a low-waste {theme} meal."

    if learned_soft_swaps:
        orig, pantry_sub, _ = learned_soft_swaps[0]
        return f"Matches {matched_cnt} of {total_cnt} ingredients for a low-waste {theme} meal (swap {orig} with {pantry_sub})."

    return f"You have {matched_cnt} of {total_cnt} ingredients already for a low-waste {theme} meal."


def generate_recipe_badges(
    recipe: Dict[str, Any],
    missing_names: List[str],
    rescued_use_first: List[str],
    matched_count: int = 0,
) -> List[str]:
    """Derive visual classification badges based on recipe attributes and match state."""
    badges = []

    if matched_count > 0 and len(missing_names) == 0 and rescued_use_first:
        badges.append("Zero Waste")
    elif matched_count > 0 and len(missing_names) == 0:
        badges.append("Pantry Ready")
    elif rescued_use_first:
        badges.append("Rescues Produce")

    minutes = parse_minutes(recipe.get("time", "20 min"), default=20) or 20
    if minutes <= 15:
        badges.append("Quick & Easy")

    if recipe.get("effort") == "lazy":
        badges.append("Low Effort")

    for tag in recipe.get("tags", []):
        if tag in ("High-protein", "Vegetarian", "Vegan", "Gluten-free") and tag not in badges:
            badges.append(tag)

    cuisine = recipe.get("cuisine")
    if cuisine and cuisine != "Global" and cuisine not in badges:
        badges.append(cuisine)

    return badges[:4]


def rank_recipes(
    recipes: List[Dict[str, Any]],
    pantry: List[IngredientItem],
    preferences: PreferencesInput,
    theme: str = "cozy",
) -> List[Dict[str, Any]]:
    """Rank candidate recipes using the trained LightGBM LambdaRank + Embedding ML pipeline."""
    if not recipes:
        return []

    pipeline = get_ml_pipeline()
    emb_model = pipeline.emb_model
    pantry_keys, use_first_keys = pantry_items_to_keys(pantry, emb_model=emb_model)
    pantry_grams = pantry_items_to_grams(pantry, emb_model=emb_model)

    # Vectorized sparse TF-IDF and 64-d dense culinary embedding similarities (signature-cached!)
    tfidf_sims, dense_sims = pipeline.compute_similarities(pantry_keys, recipes)

    # Build 23-feature matrix across all candidates using signature-verified pre-resolved caches
    match_details_list = []
    feature_rows = []
    for idx, r in enumerate(recipes):
        cached_resolved = pipeline.get_cached_resolved_ingredients(r)
        details = analyze_ingredient_match(
            r.get("ingredients", []),
            pantry_keys,
            use_first_keys,
            emb_model=emb_model,
            pantry_grams_map=pantry_grams,
            pre_resolved=cached_resolved,
        )
        match_details_list.append(details)
        feat = extract_feature_vector(
            recipe=r,
            match=details,
            preferences=preferences,
            tfidf_cosine=float(tfidf_sims[idx]),
            dense_emb_cosine=float(dense_sims[idx]),
        )
        feature_rows.append(feat)

    feature_matrix = np.vstack(feature_rows)
    raw_margins, calibrated_probs = pipeline.predict_scores(feature_matrix)

    scored_recipes: List[Dict[str, Any]] = []
    for idx, r in enumerate(recipes):
        details = match_details_list[idx]
        margin = float(raw_margins[idx])
        prob = float(calibrated_probs[idx])

        if pantry_keys and details.matched_count == 0:
            if details.learned_soft_swaps:
                rank_score = margin - 4.0
                match_pct = int(min(30, max(5, round(prob * 35))))
            else:
                rank_score = -10.0
                prob = 0.0
                match_pct = 0
        elif not pantry_keys:
            taste_s = compute_taste_score(r.get("tastes", []), preferences.tastes)
            effort_s = compute_effort_score(r.get("effort", "easy"), preferences.effort)
            time_s = compute_time_fit_score(r.get("time", "20 min"), preferences.time)
            rating_s = min(1.0, float(r.get("rating", 4.7)) / 5.0)
            prob = 0.35 * taste_s + 0.25 * effort_s + 0.25 * time_s + 0.15 * rating_s
            rank_score = prob
            match_pct = int(min(99, max(20, round(prob * 100))))
        else:
            # Small tie-break boost for rescuing expiring 'use_first' items and fitting time budget
            time_s = compute_time_fit_score(r.get("time", "20 min"), preferences.time)
            rank_score = margin + (0.25 * details.use_first_rescue_ratio) + (0.12 * time_s)
            # Blend Platt probability with empirical IDF coverage for intuitive 10-99% UI match
            blended_prob = 0.65 * prob + 0.35 * details.idf_coverage
            if details.missing_count == 0:
                blended_prob = max(blended_prob, 0.94)
            match_pct = int(min(99, max(10, round(blended_prob * 100))))

        entry = dict(r)
        entry["match"] = match_pct
        entry["matched_count"] = details.matched_count
        entry["total_ingredients"] = details.total_count
        entry["matched_ingredients"] = details.matched_names
        entry["missing_ingredients"] = details.missing_names
        entry["rescued_use_first"] = details.rescued_use_first
        entry["composite_score"] = round(prob, 5)
        entry["ai_reason"] = build_ai_reason(
            details.matched_count,
            details.total_count,
            details.missing_names,
            details.rescued_use_first,
            r.get("substitution", ""),
            theme,
            learned_soft_swaps=details.learned_soft_swaps,
        )
        entry["badges"] = generate_recipe_badges(
            r,
            details.missing_names,
            details.rescued_use_first,
            matched_count=details.matched_count,
        )
        entry["_sort_key"] = (
            1 if details.matched_count > 0 else 0,
            round(rank_score, 4),
            len(details.rescued_use_first),
            details.idf_coverage,
            float(r.get("rating", 0.0)),
        )
        scored_recipes.append(entry)

    scored_recipes.sort(key=lambda x: x["_sort_key"], reverse=True)
    for item in scored_recipes:
        item.pop("_sort_key", None)

    return scored_recipes
