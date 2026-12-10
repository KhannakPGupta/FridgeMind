import math
import random
from typing import List, Dict, Any, Optional, Tuple
from backend.app.data.database import (
    get_all_recipes,
    get_recipe_by_id,
    get_recipes_by_ids,
    search_candidate_recipes_fts,
)
from backend.app.ml.features import pantry_items_to_keys
from backend.app.ml.hard_filters import filter_recipes_by_diet
from backend.app.ml.model_store import get_ml_pipeline
from backend.app.ml.ranking import rank_recipes
from backend.app.ml.substitutions import (
    find_substitutions_for_recipe,
    apply_substitution_to_recipe,
    SubstitutionOption,
)
from backend.app.services.llm_recipe_adapter import generate_dynamic_recipes
from backend.app.schemas.ingredients import IngredientItem
from backend.app.schemas.recipes import (
    PreferencesInput,
    RecipeResponse,
    RecommendResponse,
)
from backend.app.core.logging import logger


def _dedupe_by_name(recipes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen = set()
    out = []
    for r in recipes:
        key = r.get("name", "").strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(r)
    return out


async def get_recipe_recommendations(
    pantry: List[IngredientItem],
    preferences: PreferencesInput,
    theme: str = "cozy",
    surprise: bool = False,
) -> RecommendResponse:
    """Two-stage ML retrieval (FTS5 + Sparse TF-IDF + 64-d Embeddings) and LightGBM LambdaRank re-ranking."""
    pipeline = get_ml_pipeline()
    pantry_terms = [i.name for i in pantry] if pantry else []

    # 1. Stage 1 Fast Multi-Index Retrieval over 4,600+ real recipes (< 5ms, no full-table scan!)
    if pantry_terms:
        fts_candidates = search_candidate_recipes_fts(pantry_terms, limit=120)
        pantry_keys, _ = pantry_items_to_keys(pantry, emb_model=pipeline.emb_model)
        vec_ids = pipeline.retrieve_top_recipe_ids(pantry_keys, top_k_sparse=90, top_k_dense=50)
        vec_candidates = get_recipes_by_ids(vec_ids)
        candidates = _dedupe_by_name(vec_candidates + fts_candidates)
    else:
        candidates = search_candidate_recipes_fts([], limit=80)[:80]

    # 2. Strict dietary & allergy hard filtering (NEVER silently serve allergens!)
    filtered_candidates = filter_recipes_by_diet(candidates, preferences.diets)
    if not filtered_candidates and preferences.diets:
        # Broaden search across full SQLite catalog to locate compliant recipes safely
        all_catalog = get_all_recipes()
        filtered_candidates = filter_recipes_by_diet(all_catalog, preferences.diets)[:200]

    # 3. Optional dynamic LLM multi-cuisine recipe synthesis (if Gemini API key is configured)
    ai_recipes = []
    if not surprise and pantry:
        ai_recipes = await generate_dynamic_recipes(pantry, preferences, theme, count=2)
        if ai_recipes and preferences.diets:
            ai_recipes = filter_recipes_by_diet(ai_recipes, preferences.diets)
        for ar in ai_recipes:
            filtered_candidates.insert(0, ar)

    filtered_candidates = _dedupe_by_name(filtered_candidates)

    if not filtered_candidates:
        logger.warning("No catalog recipes satisfy strict dietary filters: %s", preferences.diets)
        return RecommendResponse(
            recipes=[],
            total_found=0,
            selected_theme=theme,
            source="dietary_no_match",
        )

    # 4. Stage 2 Trained LightGBM LambdaRank Scoring
    ranked = rank_recipes(filtered_candidates, pantry, preferences, theme)
    ranked = _dedupe_by_name(ranked)

    # Filter out 0-match noise whenever relevant matches exist
    if pantry_terms:
        relevant = [r for r in ranked if r.get("matched_count", 0) > 0 or r.get("match", 0) > 0]
        if relevant:
            ranked = relevant[:30]
        else:
            ranked = ranked[:12]
    else:
        ranked = ranked[:30]

    # 5. Temperature-Controlled Surprise Mode
    selected_theme = theme
    source = "ml_hybrid" if ai_recipes else "ml_lambdarank"

    if surprise:
        source = "surprise_sampler"
        themes = ["cozy", "spicy", "fresh", "chef"]
        selected_theme = random.choice(themes)

        top_pool = ranked[: min(8, len(ranked))]
        if top_pool:
            scores = [r.get("composite_score", 0.5) for r in top_pool]
            exp_scores = [math.exp(s / 0.7) for s in scores]
            sum_exp = sum(exp_scores)
            weights = [e / sum_exp for e in exp_scores]

            chosen = random.choices(top_pool, weights=weights, k=1)[0]
            ranked = [chosen] + [
                r
                for r in ranked
                if r["id"] != chosen["id"]
                and r.get("name", "").strip().lower() != chosen.get("name", "").strip().lower()
            ]

    # 6. Enrich top results with smart curated + ML-discovered substitutions
    pantry_names = [i.name for i in pantry]
    for r in ranked:
        missing = r.get("missing_ingredients", [])
        if missing:
            r["available_substitutions"] = find_substitutions_for_recipe(missing[:4], pantry_names)[:6]
        else:
            r["available_substitutions"] = []

    recipe_responses = [RecipeResponse(**r) for r in ranked]

    return RecommendResponse(
        recipes=recipe_responses,
        total_found=len(recipe_responses),
        selected_theme=selected_theme,
        source=source,
    )


def fetch_recipe_detail(recipe_id: int) -> Optional[RecipeResponse]:
    """Retrieve full details of a single recipe enriched with substitutions."""
    r = get_recipe_by_id(recipe_id)
    if not r:
        return None
    r.setdefault("matched_ingredients", [])
    r.setdefault("missing_ingredients", [])
    r.setdefault("badges", [r.get("cuisine", "Global")])

    ing_names = [
        ing.get("name") if isinstance(ing, dict) else getattr(ing, "name", "")
        for ing in r.get("ingredients", [])
    ]
    r["available_substitutions"] = find_substitutions_for_recipe(ing_names[:6])[:8]
    return RecipeResponse(**r)


def apply_recipe_substitution(
    recipe_id: int,
    replace_ingredient: str,
    with_substitute: str,
) -> Optional[Tuple[RecipeResponse, SubstitutionOption]]:
    """Apply an ingredient substitution to a recipe and return the updated response."""
    r = get_recipe_by_id(recipe_id)
    if not r:
        return None

    adapted_dict, option = apply_substitution_to_recipe(r, replace_ingredient, with_substitute)
    adapted_dict.setdefault("matched_ingredients", [])
    adapted_dict.setdefault("missing_ingredients", [])

    all_ing = [
        ing.get("name") if isinstance(ing, dict) else getattr(ing, "name", "")
        for ing in adapted_dict.get("ingredients", [])
    ]
    adapted_dict["available_substitutions"] = find_substitutions_for_recipe(all_ing[:6])[:8]

    return RecipeResponse(**adapted_dict), option
