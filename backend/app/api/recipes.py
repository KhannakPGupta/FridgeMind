from typing import Optional, List
from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query, status
from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.schemas.recipes import (
    RecommendRequest,
    RecommendResponse,
    RecipeResponse,
    SubstitutionOption,
    SubstituteRequest,
    SubstituteResponse,
    FeedbackRequest,
    FeedbackResponse,
)
from backend.app.schemas.nutrition import NutritionSummary, NutrientBreakdown, NutritionCalculateRequest
from backend.app.services.recipe_service import (
    get_recipe_recommendations,
    fetch_recipe_detail,
    apply_recipe_substitution,
)
from backend.app.services.nutrition_service import calculate_recipe_nutrition
from backend.app.ml.substitutions import get_substitutions_for_ingredient
from backend.app.ml.model_store import get_ml_pipeline
from backend.app.ml.embeddings import train_ingredient_embeddings
from backend.app.ml.train_ranker import train_and_save_pipeline
from backend.app.data.database import (
    get_all_recipes,
    get_catalog_stats,
    get_recipe_by_id,
    record_user_feedback,
)

router = APIRouter(prefix="/recipes", tags=["Recipes"])


def verify_admin_key(x_admin_key: Optional[str] = Header(default=None)) -> None:
    """Protect mutating ML/catalog endpoints when ADMIN_API_KEY is configured in environment."""
    expected = settings.ADMIN_API_KEY.strip()
    if expected and x_admin_key != expected:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-Admin-Key header.",
        )


def _background_retrain_ranker() -> None:
    """Non-blocking background LambdaRank refresh triggered automatically by user feedback milestones."""
    try:
        logger.info("Auto-retrain threshold reached; refreshing LightGBM LambdaRank with new user feedback...")
        recipes = get_all_recipes()
        train_and_save_pipeline(recipes=recipes)
        get_ml_pipeline(force_reload=True)
        logger.info("Background ML LambdaRank retrain completed.")
    except Exception as exc:
        logger.warning("Background ML retrain failed: %s", exc)


@router.post("/recommend", response_model=RecommendResponse)
async def recommend_recipes(payload: RecommendRequest) -> RecommendResponse:
    """Recommend and rank recipes using the two-stage ML retrieval & LightGBM LambdaRank pipeline."""
    return await get_recipe_recommendations(
        pantry=payload.ingredients,
        preferences=payload.preferences,
        theme=payload.theme or "cozy",
        surprise=payload.surprise,
    )


@router.post("/feedback", response_model=FeedbackResponse)
async def log_recipe_feedback(
    payload: FeedbackRequest,
    background_tasks: BackgroundTasks,
) -> FeedbackResponse:
    """Log real user interactions (view/save/cook_complete/swap/skip) and auto-retrain on milestones."""
    fb_id = record_user_feedback(
        recipe_id=payload.recipe_id,
        action=payload.action,
        pantry=payload.pantry,
        preferences=payload.preferences.model_dump(),
    )
    stats = get_catalog_stats()
    total_events = stats.get("feedback_events", 0)
    if total_events > 0 and total_events % settings.AUTO_RETRAIN_FEEDBACK_INTERVAL == 0:
        background_tasks.add_task(_background_retrain_ranker)

    return FeedbackResponse(
        feedback_id=fb_id,
        status="recorded",
        total_feedback_events=total_events,
    )


@router.get("/substitutions/lookup", response_model=List[SubstitutionOption])
async def lookup_ingredient_substitutions(
    ingredient: str = Query(..., description="Ingredient name to look up swaps for"),
) -> List[SubstitutionOption]:
    """Look up curated + ML-discovered distributional culinary substitutions for any ingredient."""
    return get_substitutions_for_ingredient(ingredient)


@router.post("/nutrition/calculate", response_model=NutritionSummary)
async def calculate_custom_nutrition(payload: NutritionCalculateRequest) -> NutritionSummary:
    """Calculate USDA nutrition for custom or substituted recipe ingredients."""
    return calculate_recipe_nutrition(
        payload.ingredients,
        servings=payload.servings,
        base_servings=payload.base_servings,
    )


@router.get("/ml/status")
async def get_ml_status():
    """Return active trained ML pipeline metadata, unseen-recipe metrics, baselines, and learned feature gains."""
    pipeline = get_ml_pipeline()
    stats = get_catalog_stats()
    return {
        "version": pipeline.version,
        "model_type": pipeline.model_type,
        "training_paradigm": pipeline.training_paradigm,
        "catalog_size": pipeline.catalog_size,
        "embedding_vocab_size": len(pipeline.emb_model.vocab),
        "embedding_dim": int(pipeline.emb_model.embeddings.shape[1]),
        "baskets_trained": pipeline.emb_model.num_baskets,
        "feedback_events_logged": stats.get("feedback_events", 0),
        "feature_count": len(pipeline.feature_names),
        "features": pipeline.feature_names,
        "metrics": pipeline.metrics,
        "baselines": pipeline.baselines,
        "top_learned_features": dict(list(pipeline.feature_importance.items())[:10]),
    }


@router.post("/ml/retrain", dependencies=[Depends(verify_admin_key)])
async def retrain_ml_model():
    """Retrain distributional ingredient embeddings and LightGBM LambdaRank on the latest catalog + user feedback."""
    emb_report = train_ingredient_embeddings()
    recipes = get_all_recipes()
    ranker_report = train_and_save_pipeline(recipes=recipes)
    get_ml_pipeline(force_reload=True)
    return {
        "embeddings": emb_report,
        "ranker": ranker_report,
    }


@router.get("/catalog/stats")
async def get_stats():
    """Retrieve database catalog statistics including cuisine distribution, source breakdown, and total count."""
    return get_catalog_stats()


@router.post("/expand-catalog", dependencies=[Depends(verify_admin_key)])
async def expand_catalog(
    cuisines: Optional[list[str]] = Query(default=None, description="Optional list of cuisines to expand"),
    count_per_cuisine: int = Query(default=3, ge=1, le=15, description="Number of recipes to generate per cuisine"),
    theme: Optional[str] = Query(default=None, description="Optional culinary vibe theme"),
):
    """Generate authentic recipes using Gemini and persist them into the SQLite database."""
    from backend.app.data.catalog_generator import expand_catalog_async
    return await expand_catalog_async(
        cuisines=cuisines,
        count_per_cuisine=count_per_cuisine,
        theme=theme,
    )


@router.get("/{recipe_id}", response_model=RecipeResponse)
async def get_recipe(recipe_id: int) -> RecipeResponse:
    """Retrieve full details of a specific recipe by ID."""
    recipe = fetch_recipe_detail(recipe_id)
    if not recipe:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Recipe with ID {recipe_id} not found.",
        )
    return recipe


@router.get("/{recipe_id}/substitutions", response_model=List[SubstitutionOption])
async def get_recipe_substitutions(recipe_id: int) -> List[SubstitutionOption]:
    """Retrieve feasible ingredient substitutions for all items in a recipe."""
    recipe = fetch_recipe_detail(recipe_id)
    if not recipe:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Recipe with ID {recipe_id} not found.",
        )
    return recipe.available_substitutions


@router.post("/{recipe_id}/substitute", response_model=SubstituteResponse)
async def substitute_recipe_ingredient(
    recipe_id: int,
    payload: SubstituteRequest,
) -> SubstituteResponse:
    """Adapt a recipe by dynamically swapping an ingredient and adjusting steps, tags, and badges."""
    result = apply_recipe_substitution(recipe_id, payload.replace, payload.substitute_with)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Recipe with ID {recipe_id} not found.",
        )
    adapted_recipe, applied_option = result
    return SubstituteResponse(
        recipe=adapted_recipe,
        applied_substitution=applied_option,
        message=f"Successfully substituted {payload.replace} with {payload.substitute_with}.",
    )


@router.get("/{recipe_id}/nutrition", response_model=NutritionSummary)
async def get_recipe_nutrition(
    recipe_id: int,
    servings: Optional[int] = Query(default=None, ge=1, le=12, description="Target serving size"),
) -> NutritionSummary:
    """Return measured dataset nutrition (when available) or USDA composition estimate scaled to servings."""
    raw_recipe = get_recipe_by_id(recipe_id)
    if not raw_recipe:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Recipe with ID {recipe_id} not found.",
        )

    target_servings = servings if servings is not None else int(raw_recipe.get("servings", 2))
    measured = raw_recipe.get("nutrition_data")

    if isinstance(measured, dict) and measured.get("calories"):
        per_cal = int(round(float(measured["calories"])))
        per_p = round(float(measured.get("protein_g", 0.0)), 1)
        per_c = round(float(measured.get("carbs_g", 0.0)), 1)
        per_f = round(float(measured.get("fat_g", 0.0)), 1)
        per_fib = round(float(measured.get("fiber_g", 0.0)), 1)
        macro_cal = (per_p * 4.0) + (per_c * 4.0) + (per_f * 9.0)
        ratios = {
            "protein_pct": round((per_p * 4.0 / macro_cal) * 100, 1) if macro_cal > 0 else 0.0,
            "carbs_pct": round((per_c * 4.0 / macro_cal) * 100, 1) if macro_cal > 0 else 0.0,
            "fat_pct": round((per_f * 9.0 / macro_cal) * 100, 1) if macro_cal > 0 else 0.0,
        }
        badges = []
        if per_p >= 20.0 or ratios["protein_pct"] >= 25.0:
            badges.append(f"High Protein ({int(per_p)}g)")
        if per_cal <= 300:
            badges.append("Low Calorie (<300 kcal)")
        if per_fib >= 4.0:
            badges.append("High Fiber")
        return NutritionSummary(
            calories=per_cal,
            protein_g=per_p,
            carbs_g=per_c,
            fat_g=per_f,
            fiber_g=per_fib,
            total_calories=per_cal * target_servings,
            total_protein_g=round(per_p * target_servings, 1),
            total_carbs_g=round(per_c * target_servings, 1),
            total_fat_g=round(per_f * target_servings, 1),
            servings=target_servings,
            basis="Measured Allrecipes / USDA FoodData Central recipe profile",
            assumptions=f"Per-serving nutrition ({per_cal * target_servings} kcal total for {target_servings} servings).",
            details=[
                NutrientBreakdown(name="Calories", amount=float(per_cal), unit="kcal"),
                NutrientBreakdown(name="Protein", amount=per_p, unit="g"),
                NutrientBreakdown(name="Carbohydrates", amount=per_c, unit="g"),
                NutrientBreakdown(name="Fat", amount=per_f, unit="g"),
                NutrientBreakdown(name="Fiber", amount=per_fib, unit="g"),
            ],
            badges=badges,
            macro_ratios=ratios,
        )

    recipe = fetch_recipe_detail(recipe_id)
    assert recipe is not None
    return calculate_recipe_nutrition(
        recipe.ingredients,
        servings=target_servings,
        base_servings=recipe.servings,
    )
