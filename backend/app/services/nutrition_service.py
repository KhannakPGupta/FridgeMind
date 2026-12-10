"""Nutritional calculation service using standard USDA food composition values."""

from typing import List, Dict, Tuple, Optional
from backend.app.schemas.recipes import RecipeIngredient
from backend.app.schemas.nutrition import NutritionSummary, NutrientBreakdown
from backend.app.ml.normalizer import canonical_ingredient_key

# Standard nutrient profiles per 100g (USDA FoodData Central baseline averages)
# Values: (Calories, Protein_g, Carbs_g, Fat_g, Fiber_g)
NUTRIENT_TABLE: Dict[str, Tuple[float, float, float, float, float]] = {
    # Dairy & Eggs
    "egg": (143, 12.6, 0.7, 9.5, 0.0),
    "eggs": (143, 12.6, 0.7, 9.5, 0.0),
    "milk": (61, 3.2, 4.8, 3.3, 0.0),
    "oat milk": (48, 1.0, 6.7, 1.5, 0.8),
    "almond milk": (17, 0.6, 0.6, 1.2, 0.2),
    "coconut milk": (197, 2.0, 2.8, 21.3, 0.0),
    "cheese": (350, 25.0, 1.3, 28.0, 0.0),
    "paneer": (296, 18.3, 3.4, 23.0, 0.0),
    "butter": (717, 0.9, 0.1, 81.0, 0.0),
    "ghee": (884, 0.0, 0.0, 99.5, 0.0),
    "yogurt": (59, 3.5, 4.7, 3.3, 0.0),
    "curd": (59, 3.5, 4.7, 3.3, 0.0),
    "cream": (340, 2.8, 2.7, 36.1, 0.0),
    "heavy cream": (340, 2.8, 2.7, 36.1, 0.0),
    "sour cream": (198, 2.4, 4.6, 19.4, 0.0),
    "feta": (264, 14.2, 4.1, 21.3, 0.0),
    "mozzarella": (280, 22.0, 2.2, 21.0, 0.0),
    "cheddar": (403, 24.9, 1.3, 33.1, 0.0),
    "parmesan": (431, 38.5, 4.1, 28.6, 0.0),
    "halloumi": (321, 21.4, 1.8, 25.0, 0.0),
    "ricotta": (174, 11.3, 3.0, 13.0, 0.0),
    "cotija": (370, 22.0, 2.0, 30.0, 0.0),

    # Poultry, Meat & Seafood
    "chicken": (165, 31.0, 0.0, 3.6, 0.0),
    "chicken breast": (165, 31.0, 0.0, 3.6, 0.0),
    "chicken thigh": (209, 26.0, 0.0, 10.9, 0.0),
    "ground chicken": (172, 22.0, 0.0, 9.0, 0.0),
    "beef": (250, 26.0, 0.0, 15.0, 0.0),
    "ground beef": (254, 17.2, 0.0, 20.0, 0.0),
    "steak": (271, 25.0, 0.0, 19.0, 0.0),
    "pork": (242, 27.3, 0.0, 13.9, 0.0),
    "bacon": (541, 37.0, 1.4, 42.0, 0.0),
    "sausage": (301, 13.0, 2.0, 27.0, 0.0),
    "chorizo": (455, 24.1, 1.9, 38.3, 0.0),
    "lamb": (258, 25.6, 0.0, 16.5, 0.0),
    "mutton": (234, 25.0, 0.0, 14.0, 0.0),
    "salmon": (208, 20.4, 0.0, 13.4, 0.0),
    "fish": (115, 22.0, 0.0, 2.5, 0.0),
    "cod": (82, 17.8, 0.0, 0.7, 0.0),
    "tuna": (132, 28.2, 0.0, 1.3, 0.0),
    "shrimp": (99, 24.0, 0.2, 0.3, 0.0),
    "prawn": (99, 24.0, 0.2, 0.3, 0.0),
    "crab": (97, 19.4, 0.0, 1.5, 0.0),
    "calamari": (92, 15.6, 3.1, 1.4, 0.0),

    # Vegetables & Produce
    "tomato": (18, 0.9, 3.9, 0.2, 1.2),
    "tomatoes": (18, 0.9, 3.9, 0.2, 1.2),
    "spinach": (23, 2.9, 3.6, 0.4, 2.2),
    "kale": (49, 4.3, 8.8, 0.9, 3.6),
    "garlic": (149, 6.4, 33.1, 0.5, 2.1),
    "onion": (40, 1.1, 9.3, 0.1, 1.7),
    "leek": (61, 1.5, 14.2, 0.3, 1.8),
    "potato": (77, 2.0, 17.5, 0.1, 2.2),
    "sweet potato": (86, 1.6, 20.1, 0.1, 3.0),
    "carrot": (41, 0.9, 9.6, 0.2, 2.8),
    "broccoli": (34, 2.8, 6.6, 0.4, 2.6),
    "cauliflower": (25, 1.9, 5.0, 0.3, 2.0),
    "cabbage": (25, 1.3, 5.8, 0.1, 2.5),
    "mushroom": (22, 3.1, 3.3, 0.3, 1.0),
    "cucumber": (15, 0.7, 3.6, 0.1, 0.5),
    "bell pepper": (26, 1.0, 6.0, 0.3, 2.1),
    "poblano": (20, 0.9, 4.6, 0.2, 1.7),
    "lemon": (29, 1.1, 9.3, 0.3, 2.8),
    "lime": (30, 0.7, 10.5, 0.2, 2.8),
    "avocado": (160, 2.0, 8.5, 14.7, 6.7),
    "green peas": (81, 5.4, 14.5, 0.4, 5.7),
    "coriander": (23, 2.1, 3.7, 0.5, 2.8),
    "okra": (33, 1.9, 7.5, 0.2, 3.2),
    "bottle gourd": (14, 0.6, 3.4, 0.0, 0.5),
    "asparagus": (20, 2.2, 3.9, 0.1, 2.1),
    "celery": (16, 0.7, 3.0, 0.2, 1.6),
    "artichoke": (47, 3.3, 10.5, 0.2, 5.4),
    "beetroot": (43, 1.6, 9.6, 0.2, 2.8),
    "daikon": (18, 0.6, 4.1, 0.1, 1.6),
    "plantain": (122, 1.3, 31.9, 0.4, 2.3),
    "bok choy": (13, 1.5, 2.2, 0.2, 1.0),
    "eggplant": (25, 1.0, 6.0, 0.2, 3.0),
    "zucchini": (17, 1.2, 3.1, 0.3, 1.0),
    "scallion": (32, 1.8, 7.3, 0.2, 2.6),
    "kimchi": (15, 1.1, 2.4, 0.5, 1.6),

    # Grains & Legumes
    "bread": (265, 9.0, 49.0, 3.2, 2.7),
    "sourdough": (274, 10.8, 52.0, 2.1, 2.4),
    "baguette": (272, 10.6, 51.9, 2.4, 2.2),
    "naan": (290, 9.0, 50.0, 5.6, 2.0),
    "roti": (297, 9.5, 56.0, 3.7, 4.9),
    "paratha": (326, 6.4, 45.0, 13.0, 3.2),
    "pita": (275, 9.1, 55.7, 1.2, 2.2),
    "pasta": (371, 13.0, 74.0, 1.5, 3.2),
    "spaghetti": (158, 5.8, 30.9, 0.9, 1.8),
    "penne": (158, 5.8, 30.9, 0.9, 1.8),
    "rice": (130, 2.7, 28.0, 0.3, 0.4),
    "basmati rice": (130, 2.7, 28.0, 0.3, 0.4),
    "poha": (350, 6.8, 77.0, 1.2, 1.5),
    "quinoa": (120, 4.4, 21.3, 1.9, 2.8),
    "couscous": (112, 3.8, 23.2, 0.2, 1.4),
    "semolina": (360, 12.7, 72.8, 1.1, 3.9),
    "lentils": (116, 9.0, 20.0, 0.4, 7.9),
    "toor dal": (116, 9.0, 20.0, 0.4, 7.9),
    "moong dal": (105, 7.0, 19.2, 0.4, 7.6),
    "masoor dal": (116, 9.0, 20.0, 0.4, 7.9),
    "chickpeas": (164, 8.9, 27.4, 2.6, 7.6),
    "kidney beans": (127, 8.7, 22.8, 0.5, 6.4),
    "black beans": (132, 8.9, 23.7, 0.5, 8.7),
    "cannellini beans": (139, 9.7, 25.1, 0.4, 6.3),
    "soya chunks": (345, 52.0, 33.0, 0.5, 13.0),
    "besan": (387, 22.0, 58.0, 6.7, 10.8),
    "oats": (389, 16.9, 66.3, 6.9, 10.6),
    "noodles": (138, 4.5, 25.0, 2.1, 1.2),
    "ramen": (138, 4.5, 25.0, 2.1, 1.2),
    "udon": (127, 3.2, 26.8, 0.5, 1.1),
    "rice vermicelli": (109, 0.9, 24.9, 0.2, 1.0),
    "tortilla": (218, 5.7, 44.6, 2.8, 4.0),
    "corn": (86, 3.2, 19.0, 1.2, 2.0),

    # Plant Proteins & Condiments
    "tofu": (76, 8.0, 1.9, 4.8, 0.3),
    "tempeh": (193, 19.0, 9.4, 10.8, 0.0),
    "edamame": (121, 11.9, 8.9, 5.2, 5.2),
    "miso paste": (199, 11.8, 26.5, 6.0, 5.4),
    "tahini": (595, 17.0, 21.2, 53.8, 9.3),
    "peanut butter": (588, 25.1, 20.0, 50.4, 6.0),
    "peanuts": (567, 25.8, 16.1, 49.2, 8.5),
    "pesto": (420, 4.8, 6.0, 42.0, 1.5),
    "tomato sauce": (29, 1.3, 6.5, 0.2, 1.5),
    "mayonnaise": (680, 1.0, 0.6, 75.0, 0.0),
    "honey": (304, 0.3, 82.4, 0.0, 0.2),
    "maple syrup": (260, 0.0, 67.0, 0.1, 0.0),
    "olives": (115, 0.8, 6.0, 10.7, 3.2),
    "olive oil": (884, 0.0, 0.0, 100.0, 0.0),
    "cooking oil": (884, 0.0, 0.0, 100.0, 0.0),
    "sesame oil": (884, 0.0, 0.0, 100.0, 0.0),
    "soy sauce": (53, 8.1, 4.9, 0.6, 0.8),
    "tamari": (60, 10.5, 5.6, 0.1, 0.8),
    "hoisin sauce": (220, 3.3, 44.1, 3.4, 2.7),
}


def convert_ingredient_to_grams(name: str, amount: float, unit: str) -> float:
    """Approximate weight in grams based on standard culinary unit conversions."""
    unit_clean = unit.strip().lower()
    name_clean = name.strip().lower()

    if unit_clean in ("g", "grams"):
        return amount
    if unit_clean in ("kg",):
        return amount * 1000.0
    if unit_clean in ("ml", "milliliters"):
        return amount
    if unit_clean in ("l", "liter"):
        return amount * 1000.0
    if unit_clean in ("slices", "slice"):
        return amount * 35.0
    if unit_clean in ("cloves", "clove"):
        return amount * 4.0
    if unit_clean in ("tbsp", "tablespoon"):
        return amount * 15.0
    if unit_clean in ("tsp", "teaspoon"):
        return amount * 5.0
    if unit_clean in ("cup", "cups"):
        return amount * 240.0
    if unit_clean in ("bunch",):
        return amount * 50.0
    if unit_clean in ("leaves", "leaf"):
        return amount * 1.5
    if unit_clean in ("stalk", "stalks"):
        return amount * 25.0
    if unit_clean in ("pods", "pod"):
        return amount * 1.0

    # Piece counts
    if "egg" in name_clean and "eggplant" not in name_clean:
        return amount * 50.0
    if "tomato" in name_clean:
        return amount * 80.0
    if "onion" in name_clean:
        return amount * 110.0
    if "potato" in name_clean:
        return amount * 150.0
    if "lemon" in name_clean or "lime" in name_clean:
        return amount * 50.0
    if "avocado" in name_clean:
        return amount * 150.0
    if "bell pepper" in name_clean:
        return amount * 120.0
    if "tortilla" in name_clean or "roti" in name_clean or "naan" in name_clean or "pita" in name_clean or "paratha" in name_clean:
        return amount * 50.0

    return amount * 50.0


def _lookup_nutrient_profile(raw_name: str) -> Tuple[float, float, float, float, float]:
    """Lookup USDA nutrient profile by canonical key first, then longest exact substring."""
    key = canonical_ingredient_key(raw_name)
    if key in NUTRIENT_TABLE:
        return NUTRIENT_TABLE[key]

    name_lower = raw_name.strip().lower()
    if name_lower in NUTRIENT_TABLE:
        return NUTRIENT_TABLE[name_lower]

    # Longest-key match prevents "milk" matching "coconut milk" or "butter" matching "peanut butter"
    for table_key in sorted(NUTRIENT_TABLE.keys(), key=len, reverse=True):
        if table_key in name_lower:
            return NUTRIENT_TABLE[table_key]

    return (50.0, 1.0, 10.0, 0.5, 1.0)


def calculate_recipe_nutrition(
    ingredients: List[RecipeIngredient],
    servings: int = 2,
    base_servings: Optional[int] = None,
) -> NutritionSummary:
    """Calculate per-serving and scaled-total recipe nutrition.

    When `base_servings` is provided (e.g. a 2-serving recipe scaled to `servings=4`),
    per-serving macros stay constant while `total_*` fields scale by `servings / base_servings`.
    When `base_servings` is omitted, `servings` is treated as the recipe's own base serving count.
    """
    raw_total_cal = 0.0
    raw_total_protein = 0.0
    raw_total_carbs = 0.0
    raw_total_fat = 0.0
    raw_total_fiber = 0.0

    for item in ingredients:
        grams = convert_ingredient_to_grams(item.name, item.amount, item.unit)
        profile = _lookup_nutrient_profile(item.name)

        factor = grams / 100.0
        raw_total_cal += profile[0] * factor
        raw_total_protein += profile[1] * factor
        raw_total_carbs += profile[2] * factor
        raw_total_fat += profile[3] * factor
        raw_total_fiber += profile[4] * factor

    target_servings = max(1, servings)
    denom_servings = max(1, base_servings if base_servings is not None else target_servings)

    per_serving_cal = int(round(raw_total_cal / denom_servings))
    per_serving_protein = round(raw_total_protein / denom_servings, 1)
    per_serving_carbs = round(raw_total_carbs / denom_servings, 1)
    per_serving_fat = round(raw_total_fat / denom_servings, 1)
    per_serving_fiber = round(raw_total_fiber / denom_servings, 1)

    scale = target_servings / denom_servings
    scaled_total_cal = int(round(raw_total_cal * scale))
    scaled_total_protein = round(raw_total_protein * scale, 1)
    scaled_total_carbs = round(raw_total_carbs * scale, 1)
    scaled_total_fat = round(raw_total_fat * scale, 1)

    details = [
        NutrientBreakdown(name="Calories", amount=float(per_serving_cal), unit="kcal"),
        NutrientBreakdown(name="Protein", amount=per_serving_protein, unit="g"),
        NutrientBreakdown(name="Carbohydrates", amount=per_serving_carbs, unit="g"),
        NutrientBreakdown(name="Fat", amount=per_serving_fat, unit="g"),
        NutrientBreakdown(name="Fiber", amount=per_serving_fiber, unit="g"),
    ]

    macro_cal = (per_serving_protein * 4.0) + (per_serving_carbs * 4.0) + (per_serving_fat * 9.0)
    if macro_cal > 0:
        protein_pct = round((per_serving_protein * 4.0 / macro_cal) * 100, 1)
        carbs_pct = round((per_serving_carbs * 4.0 / macro_cal) * 100, 1)
        fat_pct = round((per_serving_fat * 9.0 / macro_cal) * 100, 1)
    else:
        protein_pct, carbs_pct, fat_pct = 0.0, 0.0, 0.0

    macro_ratios = {
        "protein_pct": protein_pct,
        "carbs_pct": carbs_pct,
        "fat_pct": fat_pct,
    }

    badges = []
    if per_serving_protein >= 20.0 or protein_pct >= 25.0:
        badges.append(f"High Protein ({int(per_serving_protein)}g)")
    if per_serving_cal <= 300:
        badges.append("Low Calorie (<300 kcal)")
    if per_serving_fiber >= 4.0:
        badges.append("High Fiber")
    if per_serving_carbs <= 15.0 and per_serving_fat >= 12.0:
        badges.append("Keto Friendly")

    return NutritionSummary(
        calories=per_serving_cal,
        protein_g=per_serving_protein,
        carbs_g=per_serving_carbs,
        fat_g=per_serving_fat,
        fiber_g=per_serving_fiber,
        total_calories=scaled_total_cal,
        total_protein_g=scaled_total_protein,
        total_carbs_g=scaled_total_carbs,
        total_fat_g=scaled_total_fat,
        servings=target_servings,
        basis="Standard USDA FoodData Central composition tables",
        assumptions=f"Per-serving nutrition (total {scaled_total_cal} kcal for {target_servings} servings); raw USDA weights before cooking absorption.",
        details=details,
        badges=badges,
        macro_ratios=macro_ratios,
    )
