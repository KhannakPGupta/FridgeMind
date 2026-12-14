"""Smart Culinary Substitutions Engine for FridgeMind.

Provides authentic culinary swaps for missing pantry items, dietary adaptations,
and on-the-fly recipe modifications with ratio scaling and cooking tips.
Keyed strictly by canonical normalizer keys so plurals and regional aliases
(e.g., Tomatoes, Curd, Dahi, Eggs, Heavy Cream) always resolve cleanly.
"""

from functools import lru_cache
from typing import List, Dict, Any, Optional, Tuple, Set
import re

from backend.app.schemas.recipes import SubstitutionOption
from backend.app.ml.normalizer import canonical_ingredient_key, get_ingredient_match_strength


# Keyed by canonical_ingredient_key() values
CULINARY_SUBSTITUTION_DATA: Dict[str, List[Dict[str, Any]]] = {
    # Dairy & Alternatives
    "milk": [
        {
            "substitute": "Oat milk",
            "ratio": "1:1",
            "flavor_impact": "slightly sweet, creamy",
            "notes": "Excellent 1:1 substitute in both baking and savory cooking.",
            "dietary_tags": ["vegan", "dairy-free"],
        },
        {
            "substitute": "Almond milk",
            "ratio": "1:1",
            "flavor_impact": "subtle nutty",
            "notes": "Use unsweetened almond milk for savory dishes like curries and sauces.",
            "dietary_tags": ["vegan", "dairy-free"],
        },
        {
            "substitute": "Water + Butter",
            "ratio": "1 cup water + 1 tbsp melted butter",
            "flavor_impact": "neutral, rich",
            "notes": "Quick pantry trick for pan-frying or thinning sauces when milk is out.",
            "dietary_tags": ["vegetarian"],
        },
    ],
    "paneer": [
        {
            "substitute": "Extra-firm Tofu",
            "ratio": "1:1",
            "flavor_impact": "neutral, absorbs spices",
            "notes": "Press well to remove excess water. Golden pan-fry for authentic texture in bhurji or palak.",
            "dietary_tags": ["vegan", "dairy-free", "high-protein"],
        },
        {
            "substitute": "Halloumi",
            "ratio": "1:1",
            "flavor_impact": "salty, savory",
            "notes": "Holds shape excellently when grilled or pan-fried. Reduce added salt in the recipe.",
            "dietary_tags": ["vegetarian"],
        },
        {
            "substitute": "Ricotta",
            "ratio": "1:1",
            "flavor_impact": "creamy, mild",
            "notes": "Ideal for bhurji-style scrambles; drain lightly before tossing in skillet.",
            "dietary_tags": ["vegetarian"],
        },
    ],
    "tofu": [
        {
            "substitute": "Paneer",
            "ratio": "1:1",
            "flavor_impact": "rich, milky",
            "notes": "Direct 1:1 swap in curries, stir-fries, and scrambles.",
            "dietary_tags": ["vegetarian", "high-protein"],
        },
        {
            "substitute": "Tempeh",
            "ratio": "1:1",
            "flavor_impact": "nutty, hearty",
            "notes": "Higher protein and firmer bite; steam briefly before searing.",
            "dietary_tags": ["vegan", "dairy-free", "high-protein"],
        },
        {
            "substitute": "Chickpeas",
            "ratio": "1 cup cooked per 150g tofu",
            "flavor_impact": "earthy, tender",
            "notes": "Roast or sauté until crisp for bowls and curries.",
            "dietary_tags": ["vegan", "gluten-free"],
        },
    ],
    "cream": [
        {
            "substitute": "Coconut cream",
            "ratio": "1:1",
            "flavor_impact": "rich, mild coconut aroma",
            "notes": "Great for curries, soups, and creamy sauces.",
            "dietary_tags": ["vegan", "dairy-free"],
        },
        {
            "substitute": "Cashew cream",
            "ratio": "1:1 (soaked cashews blended with water)",
            "flavor_impact": "luxuriously smooth, neutral",
            "notes": "Blend 1/2 cup raw cashews with 1/2 cup warm water until silky.",
            "dietary_tags": ["vegan", "dairy-free"],
        },
        {
            "substitute": "Milk + Butter",
            "ratio": "3/4 cup milk + 1/4 cup melted butter",
            "flavor_impact": "rich dairy",
            "notes": "Whisk thoroughly. Works for cooking and simmering (do not whip).",
            "dietary_tags": ["vegetarian"],
        },
    ],
    "coconut milk": [
        {
            "substitute": "Heavy cream",
            "ratio": "1:1",
            "flavor_impact": "rich dairy, neutral",
            "notes": "Provides identical richness in soups and curries.",
            "dietary_tags": ["vegetarian", "gluten-free"],
        },
        {
            "substitute": "Greek yogurt",
            "ratio": "3/4 cup yogurt + 1/4 cup water",
            "flavor_impact": "tangy, creamy",
            "notes": "Stir in off heat so it stays silky without curdling.",
            "dietary_tags": ["vegetarian", "high-protein"],
        },
    ],
    "sour cream": [
        {
            "substitute": "Greek yogurt",
            "ratio": "1:1",
            "flavor_impact": "tangy, creamy",
            "notes": "Direct 1:1 swap with higher protein and lower fat. Add off heat to prevent curdling.",
            "dietary_tags": ["vegetarian", "high-protein"],
        },
        {
            "substitute": "Hung curd",
            "ratio": "1:1",
            "flavor_impact": "rich, tangy",
            "notes": "Strain plain yogurt through cheesecloth for 20 mins for identical consistency.",
            "dietary_tags": ["vegetarian"],
        },
    ],
    "yogurt": [
        {
            "substitute": "Sour cream",
            "ratio": "1:1",
            "flavor_impact": "rich, tart",
            "notes": "Direct 1:1 creamy swap for sauces, marinades, and dips.",
            "dietary_tags": ["vegetarian"],
        },
        {
            "substitute": "Coconut yogurt",
            "ratio": "1:1",
            "flavor_impact": "mild coconut tang",
            "notes": "Plant-based alternative that holds up well in spiced marinades.",
            "dietary_tags": ["vegan", "dairy-free"],
        },
    ],
    "cheese": [
        {
            "substitute": "Nutritional yeast",
            "ratio": "2 tbsp per 1/2 cup cheese",
            "flavor_impact": "cheesy, savory umami",
            "notes": "Sprinkle over pastas, scrambled eggs, or roasted vegetables for instant cheesy depth.",
            "dietary_tags": ["vegan", "dairy-free", "gluten-free"],
        },
        {
            "substitute": "Crumbled Paneer",
            "ratio": "1:1",
            "flavor_impact": "mild, fresh dairy",
            "notes": "Adds soft creaminess and protein to toppings and fillings.",
            "dietary_tags": ["vegetarian", "high-protein"],
        },
    ],
    "feta": [
        {
            "substitute": "Cotija cheese",
            "ratio": "1:1",
            "flavor_impact": "salty, crumbly",
            "notes": "Nearly identical crumbly, savory finish for salads and bowls.",
            "dietary_tags": ["vegetarian", "gluten-free"],
        },
        {
            "substitute": "Crumbled Paneer",
            "ratio": "1:1 with a pinch of salt and lemon",
            "flavor_impact": "mild, creamy",
            "notes": "Season lightly with salt and lemon juice to mimic feta's brine.",
            "dietary_tags": ["vegetarian", "high-protein"],
        },
    ],
    "mozzarella": [
        {
            "substitute": "Cheddar cheese",
            "ratio": "1:1",
            "flavor_impact": "sharper, savory",
            "notes": "Melts smoothly in toasts, flatbreads, and skillets.",
            "dietary_tags": ["vegetarian", "gluten-free"],
        },
    ],
    "parmesan": [
        {
            "substitute": "Nutritional yeast",
            "ratio": "1:1",
            "flavor_impact": "nutty, cheesy umami",
            "notes": "Best vegan pantry swap for finishing pastas and soups.",
            "dietary_tags": ["vegan", "dairy-free", "gluten-free"],
        },
        {
            "substitute": "Cheddar cheese",
            "ratio": "1:1 finely grated",
            "flavor_impact": "rich, sharp",
            "notes": "Adds savory depth when parmesan is unavailable.",
            "dietary_tags": ["vegetarian"],
        },
    ],
    "butter": [
        {
            "substitute": "Olive oil",
            "ratio": "3/4 tbsp oil per 1 tbsp butter",
            "flavor_impact": "fruity, savory",
            "notes": "Ideal for sautéing, pasta tossing, and pan roasting.",
            "dietary_tags": ["vegan", "dairy-free"],
        },
        {
            "substitute": "Ghee (Clarified butter)",
            "ratio": "1:1",
            "flavor_impact": "nutty, aromatic",
            "notes": "Higher smoke point, perfect for searing, tempering spices, and high-heat cooking.",
            "dietary_tags": ["vegetarian"],
        },
    ],

    # Eggs & Bindings
    "egg": [
        {
            "substitute": "Flax egg",
            "ratio": "1 tbsp ground flaxseed + 2.5 tbsp water per egg",
            "flavor_impact": "mild nutty",
            "notes": "Let rest for 5 minutes until gelatinous. Perfect binder for patties, chillas, and baking.",
            "dietary_tags": ["vegan", "gluten-free"],
        },
        {
            "substitute": "Silken tofu",
            "ratio": "1/4 cup blended tofu per egg",
            "flavor_impact": "neutral, smooth",
            "notes": "Provides moisture and protein without altering flavor profile.",
            "dietary_tags": ["vegan", "dairy-free", "high-protein"],
        },
        {
            "substitute": "Chickpea flour (Besan) slurry",
            "ratio": "2 tbsp besan + 2 tbsp water per egg",
            "flavor_impact": "earthy, savory",
            "notes": "Golden binding batter ideal for pan-fried savory snacks and coatings.",
            "dietary_tags": ["vegan", "gluten-free"],
        },
    ],

    # Proteins
    "chicken": [
        {
            "substitute": "Extra-firm Tofu",
            "ratio": "1:1",
            "flavor_impact": "neutral, absorbs marinade",
            "notes": "Press and sear until golden for a plant-based swap.",
            "dietary_tags": ["vegan", "dairy-free", "high-protein"],
        },
        {
            "substitute": "Paneer",
            "ratio": "1:1",
            "flavor_impact": "rich, mild",
            "notes": "Works wonderfully in curries, tikkas, and stir-fries.",
            "dietary_tags": ["vegetarian", "high-protein"],
        },
        {
            "substitute": "Chickpeas",
            "ratio": "1.5 cups cooked per 250g chicken",
            "flavor_impact": "hearty, nutty",
            "notes": "Great for bowls, curries, and Mediterranean salads.",
            "dietary_tags": ["vegan", "gluten-free"],
        },
    ],
    "salmon": [
        {
            "substitute": "Cod",
            "ratio": "1:1",
            "flavor_impact": "milder, flaky",
            "notes": "Reduce sear time slightly as white fish cooks quickly.",
            "dietary_tags": ["high-protein", "gluten-free"],
        },
        {
            "substitute": "Extra-firm Tofu",
            "ratio": "1:1",
            "flavor_impact": "neutral",
            "notes": "Pan-sear in olive oil with lemon or teriyaki glaze.",
            "dietary_tags": ["vegan", "dairy-free"],
        },
    ],

    # Pantry Staples & Aromatics
    "soy sauce": [
        {
            "substitute": "Tamari",
            "ratio": "1:1",
            "flavor_impact": "deep umami, less salty",
            "notes": "Naturally gluten-free Japanese brewed alternative with rich umami.",
            "dietary_tags": ["gluten-free", "vegan"],
        },
        {
            "substitute": "Coconut aminos",
            "ratio": "1:1",
            "flavor_impact": "slightly sweet, savory",
            "notes": "Soy-free and lower sodium alternative.",
            "dietary_tags": ["soy-free", "vegan"],
        },
    ],
    "garlic": [
        {
            "substitute": "Garlic powder",
            "ratio": "1/8 tsp powder per clove",
            "flavor_impact": "concentrated garlic savory",
            "notes": "Whisk into liquids or rubs; doesn't burn as easily as fresh garlic.",
            "dietary_tags": ["vegan", "gluten-free"],
        },
        {
            "substitute": "Asafoetida (Hing)",
            "ratio": "1 pinch per 2 cloves garlic",
            "flavor_impact": "pungent onion-garlic aroma",
            "notes": "Bloom briefly in hot oil/ghee for authentic Ayurvedic digestive flavor.",
            "dietary_tags": ["vegetarian"],
        },
        {
            "substitute": "Shallots",
            "ratio": "1 small shallot per 2 cloves garlic",
            "flavor_impact": "sweet, subtle garlic-onion",
            "notes": "Mince finely and sauté gently.",
            "dietary_tags": ["vegan"],
        },
    ],
    "ginger": [
        {
            "substitute": "Ground ginger powder",
            "ratio": "1/4 tsp powder per 1 tbsp fresh minced ginger",
            "flavor_impact": "warm, peppery",
            "notes": "Add with dry spices rather than aromatics.",
            "dietary_tags": ["vegan", "gluten-free"],
        },
    ],
    "lemon": [
        {
            "substitute": "Lime",
            "ratio": "1:1",
            "flavor_impact": "bright, zesty citrus",
            "notes": "Direct 1:1 citrus swap in nearly all savory dishes.",
            "dietary_tags": ["vegan", "gluten-free"],
        },
        {
            "substitute": "Apple cider vinegar",
            "ratio": "1/2 tbsp vinegar per 1 tbsp lemon juice",
            "flavor_impact": "bright, fruity acidity",
            "notes": "Provides the essential acidic lift in dressings, curries, and marinades.",
            "dietary_tags": ["vegan", "gluten-free"],
        },
        {
            "substitute": "Amchur (Dry mango powder)",
            "ratio": "1/2 tsp per 1 tbsp lemon juice",
            "flavor_impact": "sour, fruity tang",
            "notes": "Classic Indian pantry staple for dry tang without adding excess moisture.",
            "dietary_tags": ["vegan", "gluten-free"],
        },
    ],
    "lime": [
        {
            "substitute": "Lemon",
            "ratio": "1:1",
            "flavor_impact": "bright, classic citrus",
            "notes": "Direct 1:1 swap for dressings, curries, and tacos.",
            "dietary_tags": ["vegan", "gluten-free"],
        },
    ],
    "tomato": [
        {
            "substitute": "Tomato paste + Water",
            "ratio": "2 tbsp paste + 1/4 cup water per medium tomato",
            "flavor_impact": "rich, concentrated umami",
            "notes": "Cook paste in hot oil first to caramelize natural sugars.",
            "dietary_tags": ["vegan", "gluten-free"],
        },
        {
            "substitute": "Red bell pepper puree",
            "ratio": "1:1",
            "flavor_impact": "sweet, vibrant, slightly smoky",
            "notes": "Wonderful nightshade-sensitive alternative with beautiful red color.",
            "dietary_tags": ["vegan", "gluten-free"],
        },
    ],
    "breadcrumbs": [
        {
            "substitute": "Rolled oats (crushed)",
            "ratio": "1:1",
            "flavor_impact": "nutty, wholesome",
            "notes": "Pulse in blender until coarse. Binds meatballs and burger patties firmly.",
            "dietary_tags": ["vegan", "high-fiber"],
        },
        {
            "substitute": "Crushed crackers or cornflakes",
            "ratio": "1:1",
            "flavor_impact": "extra crispy, salty",
            "notes": "Yields an extra-crispy pan-fried crust.",
            "dietary_tags": ["vegetarian"],
        },
    ],
    "spinach": [
        {
            "substitute": "Kale",
            "ratio": "1:1 (destemmed)",
            "flavor_impact": "earthy, hearty",
            "notes": "Cook for 2 minutes longer to tenderize hearty leaves.",
            "dietary_tags": ["vegan", "gluten-free"],
        },
        {
            "substitute": "Fenugreek leaves (Methi)",
            "ratio": "1/2 ratio (stronger flavor)",
            "flavor_impact": "aromatic, mildly bitter",
            "notes": "Adds deep authentic flavor to egg scrambles, dals, and paneer curries.",
            "dietary_tags": ["vegan", "gluten-free"],
        },
    ],
    "basil": [
        {
            "substitute": "Parsley",
            "ratio": "1:1",
            "flavor_impact": "clean, bright herbal",
            "notes": "Fresh herbaceous finish for pastas, toasts, and soups.",
            "dietary_tags": ["vegan", "gluten-free"],
        },
        {
            "substitute": "Oregano",
            "ratio": "1/2 tsp dried per 2 tbsp fresh",
            "flavor_impact": "warm, Mediterranean",
            "notes": "Classic pizza and tomato sauce herb swap.",
            "dietary_tags": ["vegan", "gluten-free"],
        },
    ],
    "coriander": [
        {
            "substitute": "Parsley",
            "ratio": "1:1",
            "flavor_impact": "fresh, mild green",
            "notes": "Ideal for cilantro-averse diners without losing fresh color.",
            "dietary_tags": ["vegan", "gluten-free"],
        },
        {
            "substitute": "Mint",
            "ratio": "1/2 ratio",
            "flavor_impact": "cool, aromatic",
            "notes": "Works wonderfully in Indian curries, bowls, and chutneys.",
            "dietary_tags": ["vegan", "gluten-free"],
        },
    ],
    "rice": [
        {
            "substitute": "Quinoa",
            "ratio": "1:1",
            "flavor_impact": "nutty, fluffy",
            "notes": "Higher protein gluten-free grain swap.",
            "dietary_tags": ["vegan", "gluten-free", "high-protein"],
        },
        {
            "substitute": "Cauliflower rice",
            "ratio": "1:1",
            "flavor_impact": "light, fresh",
            "notes": "Low-carb stir-fry and bowl base.",
            "dietary_tags": ["vegan", "gluten-free"],
        },
    ],
    "pasta": [
        {
            "substitute": "Rice noodles",
            "ratio": "1:1",
            "flavor_impact": "light, silky",
            "notes": "Quick-cooking gluten-free alternative.",
            "dietary_tags": ["vegan", "gluten-free"],
        },
        {
            "substitute": "Zucchini noodles",
            "ratio": "1:1",
            "flavor_impact": "fresh, crisp-tender",
            "notes": "Sauté briefly for 2 minutes so they stay crisp.",
            "dietary_tags": ["vegan", "gluten-free"],
        },
    ],
}

# Parent fallback mappings so specific cuts/cheeses also get substitutions
_PARENT_FALLBACK = {
    "chicken breast": "chicken",
    "chicken thigh": "chicken",
    "ground chicken": "chicken",
    "cheddar": "cheese",
    "spaghetti": "pasta",
    "penne": "pasta",
    "basmati rice": "rice",
    "jasmine rice": "rice",
    "arborio rice": "rice",
    "thai basil": "basil",
}


def find_canonical_key(name: str) -> Optional[str]:
    """Match an ingredient name to our substitution database keys via canonical normalizer."""
    key = canonical_ingredient_key(name)
    if key in CULINARY_SUBSTITUTION_DATA:
        return key
    if key in _PARENT_FALLBACK and _PARENT_FALLBACK[key] in CULINARY_SUBSTITUTION_DATA:
        return _PARENT_FALLBACK[key]

    # Token fallback for compound phrases (skip false-positive animal traps)
    clean_lower = name.strip().lower()
    if "coconut milk" in clean_lower:
        return "coconut milk"
    if "eggplant" in clean_lower:
        return None
    for token in key.split():
        if token in CULINARY_SUBSTITUTION_DATA:
            return token
    return None


@lru_cache(maxsize=2048)
def _cached_substitutions_for_ingredient(normalized_name: str) -> Tuple[SubstitutionOption, ...]:
    """Cached curated + ML-discovered substitutions keyed by lowercased ingredient name."""
    options: List[SubstitutionOption] = []
    seen_subs: Set[str] = set()

    # 1. Include curated ratio/culinary-note swaps when known
    key = find_canonical_key(normalized_name)
    if key and key in CULINARY_SUBSTITUTION_DATA:
        for item in CULINARY_SUBSTITUTION_DATA[key]:
            sub_lower = item["substitute"].strip().lower()
            seen_subs.add(sub_lower)
            options.append(
                SubstitutionOption(
                    original=normalized_name.title(),
                    substitute=item["substitute"],
                    ratio=item["ratio"],
                    flavor_impact=item["flavor_impact"],
                    notes=item["notes"],
                    dietary_tags=list(item.get("dietary_tags", [])),
                )
            )

    # 2. Discover data-driven distributional substitutes from 37k-basket SPPMI+SVD embeddings
    try:
        from backend.app.ml.embeddings import get_embedding_model
        emb_model = get_embedding_model()
        learned = emb_model.discover_substitutes(normalized_name, top_k=4)
        for cand_token, affinity in learned:
            if cand_token.lower() in seen_subs or affinity < 0.38:
                continue
            seen_subs.add(cand_token.lower())
            options.append(
                SubstitutionOption(
                    original=normalized_name.title(),
                    substitute=cand_token.title(),
                    ratio="1:1 (adjust to taste)",
                    flavor_impact=f"ML culinary affinity {int(affinity * 100)}%",
                    notes=f"Learned from 37,000+ real recipe co-occurrence contexts ({int(affinity * 100)}% similarity).",
                    dietary_tags=["ml-discovered"],
                )
            )
            if len(options) >= 5:
                break
    except Exception:
        pass

    return tuple(options)


def get_substitutions_for_ingredient(ingredient_name: str) -> List[SubstitutionOption]:
    """Retrieve culinary substitutions: curated culinary ratios + ML-discovered distributional swaps."""
    norm = ingredient_name.strip().lower()
    if not norm:
        return []
    return [opt.model_copy(deep=True) for opt in _cached_substitutions_for_ingredient(norm)]


def find_pantry_substitute_for_key(missing_key: str, pantry_keys: Set[str]) -> Optional[str]:
    """Check if the user already owns a valid culinary substitute for a missing canonical key."""
    sub_key = missing_key if missing_key in CULINARY_SUBSTITUTION_DATA else _PARENT_FALLBACK.get(missing_key)
    if not sub_key or sub_key not in CULINARY_SUBSTITUTION_DATA:
        return None
    for item in CULINARY_SUBSTITUTION_DATA[sub_key]:
        cand_key = canonical_ingredient_key(item["substitute"])
        for pk in pantry_keys:
            if get_ingredient_match_strength(pk, cand_key) > 0:
                return item["substitute"]
    return None


def find_substitutions_for_recipe(
    missing_ingredients: List[str],
    available_pantry_names: Optional[List[str]] = None,
) -> List[SubstitutionOption]:
    """Find smart substitutions for ingredients missing from the recipe."""
    results: List[SubstitutionOption] = []
    pantry_keys = {canonical_ingredient_key(p) for p in (available_pantry_names or []) if p}
    pantry_raw = {p.lower() for p in (available_pantry_names or [])}

    for missing in missing_ingredients:
        subs = get_substitutions_for_ingredient(missing)
        for s in subs:
            sub_key = canonical_ingredient_key(s.substitute)
            has_in_pantry = (
                s.substitute.lower() in pantry_raw
                or any(get_ingredient_match_strength(pk, sub_key) > 0 for pk in pantry_keys)
            )
            if has_in_pantry:
                s.notes = f"⭐ You have this in your pantry! {s.notes}"
            results.append(s)

    return results


def apply_substitution_to_recipe(
    recipe: Dict[str, Any],
    replace_ingredient: str,
    with_substitute: str,
) -> Tuple[Dict[str, Any], Optional[SubstitutionOption]]:
    """Adapt a recipe by replacing an ingredient in ingredients, steps, and tags."""
    adapted = dict(recipe)
    target_key = canonical_ingredient_key(replace_ingredient)
    target_clean = replace_ingredient.strip().lower()
    sub_clean = with_substitute.strip().title()

    applied_option = None
    subs = get_substitutions_for_ingredient(replace_ingredient)
    for s in subs:
        if s.substitute.lower() == with_substitute.strip().lower():
            applied_option = s
            break

    if not applied_option:
        applied_option = SubstitutionOption(
            original=replace_ingredient.title(),
            substitute=sub_clean,
            ratio="1:1",
            flavor_impact="adapted",
            notes=f"Substituted {replace_ingredient} with {sub_clean}.",
            dietary_tags=[],
        )

    # 1. Update ingredients list using canonical or exact match
    new_ingredients = []
    for ing in adapted.get("ingredients", []):
        ing_dict = dict(ing) if isinstance(ing, dict) else ing.model_dump()
        ing_name = str(ing_dict.get("name", ""))
        ing_key = canonical_ingredient_key(ing_name)
        if ing_key == target_key or ing_name.strip().lower() == target_clean:
            ing_dict["name"] = sub_clean
        new_ingredients.append(ing_dict)
    adapted["ingredients"] = new_ingredients

    # 2. Update steps text (match both exact and singular/plural form)
    new_steps = []
    variants = {re.escape(replace_ingredient.strip())}
    if target_clean.endswith("s") and len(target_clean) > 3:
        variants.add(re.escape(target_clean[:-1]))
    else:
        variants.add(re.escape(target_clean + "s"))
    pattern = re.compile(rf"\b(?:{'|'.join(variants)})\b", re.IGNORECASE)
    for step in adapted.get("steps", []):
        updated_step = pattern.sub(sub_clean, step)
        new_steps.append(updated_step)
    adapted["steps"] = new_steps

    # 3. Add visual adaptation badge
    badges = list(adapted.get("badges", []))
    swap_badge = f"Swapped: {sub_clean}"
    if swap_badge not in badges:
        badges.insert(0, swap_badge)
    adapted["badges"] = badges[:4]

    # 4. Update substitution note
    adapted["substitution"] = (
        f"Using {sub_clean} in place of {replace_ingredient.title()} "
        f"({applied_option.ratio}). {applied_option.notes}"
    )

    return adapted, applied_option
