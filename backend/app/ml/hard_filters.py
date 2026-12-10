"""Hard constraint filtering for dietary restrictions and food allergies.

Uses canonical ingredient keys instead of naive substring checks so plant-based
items like Eggplant (egg-free) and Coconut Milk (dairy-free) are never falsely
rejected, while actual allergens like Mozzarella, Feta, Spaghetti, Penne, Ramen,
and Soy Sauce are accurately enforced.
"""

from typing import List, Dict, Any, Set
from backend.app.ml.normalizer import canonical_ingredient_key

# Strict canonical sets
DAIRY_CANONICAL: Set[str] = {
    "milk", "cheese", "cheddar", "mozzarella", "parmesan", "feta",
    "halloumi", "ricotta", "cotija", "paneer", "butter", "ghee",
    "yogurt", "cream", "sour cream",
}

EGG_CANONICAL: Set[str] = {
    "egg", "mayonnaise",
}

MEAT_CANONICAL: Set[str] = {
    "chicken", "chicken breast", "chicken thigh", "ground chicken",
    "beef", "ground beef", "steak", "pork", "bacon", "sausage", "chorizo",
    "lamb", "mutton", "salmon", "fish", "tuna", "cod", "shrimp", "prawn",
    "crab", "calamari", "fish sauce", "oyster sauce",
}

GLUTEN_CANONICAL: Set[str] = {
    "bread", "sourdough", "baguette", "naan", "roti", "paratha", "pita",
    "pav", "breadcrumbs", "pasta", "spaghetti", "penne", "noodles",
    "ramen", "udon", "couscous", "wheat flour", "all purpose flour",
    "semolina", "soy sauce", "hoisin sauce",
}

HIGH_PROTEIN_CANONICAL: Set[str] = {
    "egg", "chicken", "chicken breast", "chicken thigh", "ground chicken",
    "beef", "ground beef", "steak", "pork", "bacon", "sausage", "chorizo",
    "lamb", "mutton", "salmon", "fish", "tuna", "cod", "shrimp", "prawn",
    "crab", "calamari", "paneer", "tofu", "tempeh", "halloumi", "ricotta",
    "lentils", "toor dal", "moong dal", "masoor dal", "urad dal",
    "chickpeas", "kidney beans", "black beans", "cannellini beans",
    "soya chunks", "edamame", "quinoa", "besan", "peanuts", "peanut butter",
    "yogurt", "cheddar", "mozzarella", "feta", "parmesan",
}

# Plant-based exceptions that contain animal words in their raw text
PLANT_DAIRY_EXCEPTIONS = ("coconut milk", "coconut cream", "oat milk", "almond milk", "soy milk", "peanut butter", "almond butter", "cashew cream")
GLUTEN_FREE_TORTILLA_MARKERS = ("corn tortilla", "corn tortillas")

# Backward-compatible exported constants
DAIRY_INGREDIENTS = DAIRY_CANONICAL
EGG_INGREDIENTS = EGG_CANONICAL
GLUTEN_INGREDIENTS = GLUTEN_CANONICAL
MEAT_INGREDIENTS = MEAT_CANONICAL


def _ingredient_has_dairy(raw_name: str, key: str) -> bool:
    raw_l = raw_name.lower()
    if any(exc in raw_l for exc in PLANT_DAIRY_EXCEPTIONS):
        return False
    return key in DAIRY_CANONICAL


def _ingredient_has_egg(raw_name: str, key: str) -> bool:
    raw_l = raw_name.lower()
    if "eggplant" in raw_l:
        return False
    return key in EGG_CANONICAL


def _ingredient_has_meat(raw_name: str, key: str) -> bool:
    return key in MEAT_CANONICAL


def _ingredient_has_gluten(raw_name: str, key: str) -> bool:
    raw_l = raw_name.lower()
    if any(m in raw_l for m in GLUTEN_FREE_TORTILLA_MARKERS):
        return False
    if key == "tortilla":
        # Flour/unspecified tortillas contain gluten unless explicitly corn
        return True
    if any(gf in raw_l for gf in ("rice noodle", "rice vermicelli", "rice paper", "gluten-free", "tamari")):
        return False
    return key in GLUTEN_CANONICAL


def is_recipe_diet_compliant(recipe: Dict[str, Any], selected_diets: List[str]) -> bool:
    """Check whether a recipe satisfies all user-selected dietary & allergy constraints."""
    if not selected_diets:
        return True

    tags_lower: Set[str] = {str(t).lower() for t in recipe.get("tags", [])}
    raw_ings = [str(item.get("name", "")).strip() for item in recipe.get("ingredients", [])]
    keyed_ings = [(raw, canonical_ingredient_key(raw)) for raw in raw_ings if raw]

    for diet in selected_diets:
        d = diet.strip().lower()

        # Vegetarian filter
        if d in ("veg", "vegetarian"):
            if any(_ingredient_has_meat(raw, key) for raw, key in keyed_ings):
                return False

        # Vegan filter
        elif d in ("vegan",):
            if any(
                _ingredient_has_meat(raw, key)
                or _ingredient_has_dairy(raw, key)
                or _ingredient_has_egg(raw, key)
                or key == "honey"
                for raw, key in keyed_ings
            ):
                return False

        # Dairy-free filter
        elif d in ("df", "dairy-free", "dairy_free"):
            if any(_ingredient_has_dairy(raw, key) for raw, key in keyed_ings):
                return False

        # Egg-free filter
        elif d in ("ef", "egg-free", "egg_free"):
            if any(_ingredient_has_egg(raw, key) for raw, key in keyed_ings):
                return False

        # Gluten-free filter
        elif d in ("gf", "gluten-free", "gluten_free"):
            if any(_ingredient_has_gluten(raw, key) for raw, key in keyed_ings):
                return False

        # High-protein filter
        elif d in ("hp", "high-protein", "high_protein"):
            has_hp_tag = "high-protein" in tags_lower
            has_hp_ing = any(key in HIGH_PROTEIN_CANONICAL for _, key in keyed_ings)
            if not (has_hp_tag or has_hp_ing):
                return False

    return True


def filter_recipes_by_diet(recipes: List[Dict[str, Any]], selected_diets: List[str]) -> List[Dict[str, Any]]:
    """Return only recipes that comply with all dietary constraints."""
    return [r for r in recipes if is_recipe_diet_compliant(r, selected_diets)]
