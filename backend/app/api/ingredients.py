"""Endpoints for ingredient photo recognition and manual entry normalization."""

from fastapi import APIRouter, UploadFile, File, HTTPException, Query, status
from typing import List, Dict, Any
from backend.app.schemas.ingredients import (
    IngredientItem,
    RecognizeResponse,
    ManualIngredientRequest,
    ManualIngredientResponse,
)
from backend.app.services.vision_service import recognize_ingredients_from_image
from backend.app.ml.normalizer import (
    CANONICAL_DEFINITIONS,
    WORLD_ALIASES,
    normalize_ingredient_name,
    get_emoji_for_ingredient,
    parse_quantity_and_name,
    lookup_ingredient_def,
)


router = APIRouter(prefix="/ingredients", tags=["Ingredients"])


@router.get("/suggest")
async def suggest_ingredients(
    q: str = Query(..., min_length=1, max_length=60, description="Partial ingredient text or regional alias"),
    limit: int = Query(default=8, ge=1, le=20),
) -> List[Dict[str, Any]]:
    """Instant typo-tolerant ingredient autocomplete over regional aliases + 3,849-item ML vocabulary."""
    query = q.strip().lower()
    if not query:
        return []

    # Strip leading quantity if user is typing e.g. '200g pan'
    _, name_part = parse_quantity_and_name(query)
    term = name_part.strip().lower() or query

    results: List[Dict[str, Any]] = []
    seen_canon = set()

    def add_candidate(raw_label: str, matched_alias: str | None = None):
        defn = lookup_ingredient_def(raw_label)
        key = defn.canonical.lower()
        if key in seen_canon:
            return
        seen_canon.add(key)
        results.append({
            "name": defn.canonical,
            "alias": matched_alias,
            "emoji": defn.emoji,
            "shelf": defn.shelf,
            "category": defn.category,
        })

    # 1. Prefix matches on canonical definitions
    for k, defn in CANONICAL_DEFINITIONS.items():
        if k.startswith(term) or defn.canonical.lower().startswith(term):
            add_candidate(k)
            if len(results) >= limit:
                return results

    # 2. Prefix matches on regional aliases (e.g. 'palak' -> Spinach, 'aloo' -> Potato)
    for alias, canon_key in WORLD_ALIASES.items():
        if alias.startswith(term):
            add_candidate(canon_key, matched_alias=alias.title())
            if len(results) >= limit:
                return results

    # 3. Substring matches on canonical definitions
    for k, defn in CANONICAL_DEFINITIONS.items():
        if term in k or term in defn.canonical.lower():
            add_candidate(k)
            if len(results) >= limit:
                return results

    # 4. ML character n-gram nearest neighbors over the 3,849-item learned vocabulary (handles typos!)
    try:
        from backend.app.ml.embeddings import get_embedding_model
        import numpy as np

        emb = get_embedding_model()
        q_vec = emb.char_vectorizer.transform([term])
        sims = (emb.vocab_char_matrix @ q_vec.T).toarray().ravel()
        top_idx = np.argsort(-sims)[: limit * 2]
        for idx in top_idx:
            if float(sims[idx]) < 0.35:
                break
            tok = emb.vocab[int(idx)]
            add_candidate(tok)
            if len(results) >= limit:
                break
    except Exception:
        pass

    return results[:limit]


@router.post("/recognize", response_model=RecognizeResponse)
async def recognize_fridge_photo(file: UploadFile = File(...)) -> RecognizeResponse:
    """Accept an uploaded kitchen/fridge photo and return detected ingredients."""
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Uploaded file must be an image (JPEG, PNG, or WEBP).",
        )

    content = await file.read()
    return await recognize_ingredients_from_image(content, file.content_type)


@router.post("/normalize", response_model=ManualIngredientResponse)
async def normalize_manual_ingredients(payload: ManualIngredientRequest) -> ManualIngredientResponse:
    """Normalize, clean, deduplicate, and assign emojis to user-typed ingredients."""
    seen_names = set()
    ingredients = []
    duplicates_count = 0

    for idx, raw_item in enumerate(payload.items, start=1):
        if not raw_item.strip():
            continue

        raw_qty, raw_name = parse_quantity_and_name(raw_item)
        definition = lookup_ingredient_def(raw_name)
        canonical = definition.canonical

        if canonical.lower() in seen_names:
            duplicates_count += 1
            continue

        seen_names.add(canonical.lower())

        ingredients.append(
            IngredientItem(
                id=idx,
                name=canonical,
                qty=raw_qty,
                emoji=definition.emoji,
                confidence=1.0,
                category=definition.category,
                shelf=definition.shelf,
                cuisine=definition.cuisine,
            )
        )


    return ManualIngredientResponse(
        ingredients=ingredients,
        duplicates_removed=duplicates_count,
    )
