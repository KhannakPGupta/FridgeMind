"""Regression tests for all fixed bugs and trained ML retrieval/ranking accuracy."""

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.ml.hard_filters import is_recipe_diet_compliant
from backend.app.ml.ranking import calculate_detailed_coverage, rank_recipes
from backend.app.ml.substitutions import get_substitutions_for_ingredient
from backend.app.schemas.ingredients import IngredientItem
from backend.app.schemas.recipes import PreferencesInput

client = TestClient(app)


def test_no_substring_false_positives_in_coverage():
    """Verify canonical matcher prevents false positives like egg/eggplant or milk/coconut milk."""
    false_pairs = [
        ("Egg", "Eggplant"),
        ("Milk", "Coconut Milk"),
        ("Butter", "Peanut Butter"),
        ("Corn", "Cornstarch"),
        ("Peas", "Chickpeas"),
        ("Rice", "Rice Vinegar"),
        ("Rice", "Rice Paper"),
        ("Rice", "Rice Vermicelli"),
        ("Bread", "Breadcrumbs"),
        ("Black Pepper", "Bell Pepper"),
    ]
    for pantry_ing, recipe_ing in false_pairs:
        cov, matched_cnt, _, matched, _, _ = calculate_detailed_coverage(
            [{"name": recipe_ing, "amount": 100, "unit": "g"}],
            {pantry_ing},
        )
        assert matched_cnt == 0, f"False positive: pantry {pantry_ing!r} matched {recipe_ing!r} (matched={matched})"
        assert cov == 0.0


def test_hard_filters_plant_exceptions_and_allergens():
    """Verify eggplant is egg-free, coconut milk is dairy-free, mozzarella fails DF, pasta/soy fail GF, and hp works."""
    eggplant_dish = {
        "name": "Baingan Bharta",
        "tags": ["Vegan", "Gluten-free"],
        "ingredients": [{"name": "Eggplant"}, {"name": "Tomatoes"}, {"name": "Onion"}],
    }
    coconut_curry = {
        "name": "Thai Green Curry",
        "tags": ["Vegan", "Gluten-free"],
        "ingredients": [{"name": "Coconut Milk"}, {"name": "Tofu"}, {"name": "Basil"}],
    }
    mozzarella_flatbread = {
        "name": "Margherita Flatbread",
        "tags": ["Vegetarian"],
        "ingredients": [{"name": "Bread"}, {"name": "Mozzarella"}, {"name": "Tomatoes"}],
    }
    spaghetti_dish = {
        "name": "Spaghetti Aglio e Olio",
        "tags": ["Vegan"],
        "ingredients": [{"name": "Spaghetti"}, {"name": "Garlic"}, {"name": "Olive Oil"}],
    }
    soy_stir_fry = {
        "name": "Soy Stir Fry",
        "tags": ["Vegan", "Gluten-free"],  # even with bad tag, ingredient check must catch it
        "ingredients": [{"name": "Tofu"}, {"name": "Soy Sauce"}],
    }
    salad_low_protein = {
        "name": "Simple Cucumber Salad",
        "tags": ["Vegan", "Gluten-free"],
        "ingredients": [{"name": "Cucumber"}, {"name": "Lemon"}, {"name": "Olive Oil"}],
    }

    assert is_recipe_diet_compliant(eggplant_dish, ["ef"]) is True
    assert is_recipe_diet_compliant(coconut_curry, ["df"]) is True
    assert is_recipe_diet_compliant(coconut_curry, ["vegan"]) is True
    assert is_recipe_diet_compliant(mozzarella_flatbread, ["df"]) is False
    assert is_recipe_diet_compliant(spaghetti_dish, ["gf"]) is False
    assert is_recipe_diet_compliant(soy_stir_fry, ["gf"]) is False
    assert is_recipe_diet_compliant(coconut_curry, ["hp"]) is True
    assert is_recipe_diet_compliant(salad_low_protein, ["hp"]) is False


def test_substitutions_tomatoes_curd_yogurt():
    """Verify plural and regional aliases resolve properly in substitutions engine."""
    assert len(get_substitutions_for_ingredient("Tomatoes")) >= 1
    assert len(get_substitutions_for_ingredient("Tomato")) >= 1
    assert len(get_substitutions_for_ingredient("Curd")) >= 1
    assert len(get_substitutions_for_ingredient("Yogurt")) >= 1
    assert len(get_substitutions_for_ingredient("Dahi")) >= 1
    assert len(get_substitutions_for_ingredient("Heavy Cream")) >= 1


def test_perishability_boost_wins_regardless_of_input_order():
    """Verify expiring 'use_first' ingredient beats shelf-stable even when listed second."""
    recipes = [
        {
            "id": 2,
            "name": "Potato Roast",
            "ingredients": [{"name": "Potato"}],
            "tastes": ["savory"],
            "effort": "easy",
            "rating": 4.5,
            "time": "10 min",
        },
        {
            "id": 1,
            "name": "Spinach Sauté",
            "ingredients": [{"name": "Spinach"}],
            "tastes": ["savory"],
            "effort": "easy",
            "rating": 4.5,
            "time": "10 min",
        },
    ]
    pantry = [
        IngredientItem(id=1, name="Spinach", qty="100g", emoji="🥬", shelf="use_first"),
        IngredientItem(id=2, name="Potato", qty="2", emoji="🥔", shelf="fresh_finds"),
    ]
    ranked = rank_recipes(recipes, pantry, PreferencesInput(tastes=["savory"], effort="easy"))
    assert ranked[0]["name"] == "Spinach Sauté"


def test_time_preference_influences_ranking():
    """Verify user time budget ('10 min') ranks quick recipe above 45 min recipe with same ingredients."""
    recipes = [
        {
            "id": 1,
            "name": "Slow Braised Eggs",
            "ingredients": [{"name": "Eggs"}, {"name": "Tomatoes"}],
            "tastes": ["savory"],
            "effort": "easy",
            "rating": 4.8,
            "time": "45 min",
        },
        {
            "id": 2,
            "name": "Quick Skillet Eggs",
            "ingredients": [{"name": "Eggs"}, {"name": "Tomatoes"}],
            "tastes": ["savory"],
            "effort": "easy",
            "rating": 4.8,
            "time": "10 min",
        },
    ]
    pantry = [
        IngredientItem(id=1, name="Eggs", qty="3", emoji="🥚"),
        IngredientItem(id=2, name="Tomato", qty="2", emoji="🍅"),
    ]
    ranked = rank_recipes(recipes, pantry, PreferencesInput(tastes=["savory"], effort="easy", time="10 min"))
    assert ranked[0]["name"] == "Quick Skillet Eggs"


def test_zero_match_is_honest_not_floored_at_60():
    """Verify completely unrelated pantry ingredients never show a fake 60% match."""
    resp = client.post(
        "/api/recipes/recommend",
        json={
            "ingredients": [
                {"id": 1, "name": "Dragonfruit", "qty": "1", "emoji": "🐉"},
                {"id": 2, "name": "Truffle", "qty": "1", "emoji": "🍄"},
            ],
            "preferences": {"tastes": [], "effort": None, "time": None, "diets": []},
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["recipes"]) > 0
    assert data["recipes"][0]["match"] < 30


def test_ml_accuracy_paneer_spinach_chicken_salmon_beef():
    """Verify trained ML pipeline ranks truly relevant dishes #1 for diverse real fridge inputs."""
    cases = [
        (
            ["Paneer", "Spinach", "Tomato", "Garlic"],
            {"tastes": ["spicy"], "effort": "easy", "time": "20 min", "diets": ["veg"]},
            {"paneer", "spinach"},
        ),
        (
            ["Chicken", "Broccoli", "Garlic", "Soy Sauce"],
            {"tastes": ["savory"], "effort": "easy", "time": "20 min", "diets": []},
            {"chicken"},
        ),
        (
            ["Salmon", "Lemon", "Garlic", "Butter"],
            {"tastes": ["savory"], "effort": "easy", "time": "20 min", "diets": []},
            {"salmon"},
        ),
        (
            ["Ground Beef", "Spaghetti", "Tomato", "Garlic"],
            {"tastes": ["comfort"], "effort": "easy", "time": "30 min", "diets": []},
            {"beef", "spaghetti"},
        ),
        (
            ["Potato", "Green Peas", "Cumin Seeds"],
            {"tastes": ["savory"], "effort": "easy", "time": "25 min", "diets": ["veg"]},
            {"potato", "peas"},
        ),
    ]
    for raw_ings, prefs, expected_tokens in cases:
        items = [{"id": i + 1, "name": name, "qty": "1", "emoji": "🥗"} for i, name in enumerate(raw_ings)]
        resp = client.post(
            "/api/recipes/recommend",
            json={"ingredients": items, "preferences": prefs, "theme": "cozy", "surprise": False},
        )
        assert resp.status_code == 200
        recipes = resp.json()["recipes"]
        assert len(recipes) > 0
        top = recipes[0]
        top_text = (top["name"] + " " + " ".join(i["name"] for i in top["ingredients"])).lower()
        assert any(tok in top_text for tok in expected_tokens), (
            f"For {raw_ings}, top recipe {top['name']!r} lacked expected anchor {expected_tokens}"
        )


def test_nutrition_servings_scaling_and_custom_swap_recalculation():
    """Verify servings scaling keeps per-serving calories constant and scales total_calories."""
    r2 = client.get("/api/recipes/1/nutrition?servings=2").json()
    r4 = client.get("/api/recipes/1/nutrition?servings=4").json()
    assert r2["calories"] == r4["calories"]
    assert abs(r4["total_calories"] - r2["total_calories"] * 2) <= 1

    # Custom calculation reflects swapped ingredients (e.g. heavy butter vs olive oil / oat milk)
    c1 = client.post(
        "/api/recipes/nutrition/calculate",
        json={
            "ingredients": [{"name": "Milk", "amount": 200, "unit": "ml"}],
            "servings": 2,
            "base_servings": 2,
        },
    ).json()
    c2 = client.post(
        "/api/recipes/nutrition/calculate",
        json={
            "ingredients": [{"name": "Almond Milk", "amount": 200, "unit": "ml"}],
            "servings": 2,
            "base_servings": 2,
        },
    ).json()
    assert c2["calories"] < c1["calories"]


def test_ml_status_endpoint():
    """Verify ML status endpoint reports LightGBM LambdaRank, 37k-basket embeddings, and unseen metrics."""
    resp = client.get("/api/recipes/ml/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["model_type"] == "LightGBM_LambdaRank"
    assert data["feature_count"] == 22
    assert data["catalog_size"] >= 4000
    assert data["embedding_vocab_size"] >= 1000
    assert data["baskets_trained"] >= 30000
    assert data["metrics"]["ndcg_at_5"] >= 0.85
    assert data["metrics"]["ndcg_at_5"] > data["baselines"]["unsupervised_tfidf"]["ndcg_at_5"]


def test_ml_discovered_substitutions_and_feedback_logging():
    """Verify distributional embedding substitutions work on real vocabulary and feedback logs to SQLite."""
    # Ingredient not in curated dict still gets ML-discovered culinary swaps
    broc_subs = client.get("/api/recipes/substitutions/lookup?ingredient=broccoli").json()
    assert isinstance(broc_subs, list)
    assert len(broc_subs) >= 1

    # Log real user feedback event
    fb_resp = client.post(
        "/api/recipes/feedback",
        json={
            "recipe_id": 1,
            "action": "cook_complete",
            "pantry": ["Eggs", "Tomato", "Spinach", "Cheese"],
            "preferences": {"tastes": ["savory"], "effort": "easy", "time": "20 min", "diets": ["veg"]},
        },
    )
    assert fb_resp.status_code == 200
    fb_data = fb_resp.json()
    assert fb_data["status"] == "recorded"
    assert fb_data["total_feedback_events"] >= 1

