"""Real-world Allrecipes (Shengtao/recipe) dataset ingestion pipeline.

Downloads (if absent) and ingests thousands of top-rated real human-authored
recipes with real ratings, review counts, measured nutrition, images, and
step-by-step instructions into SQLite, while also exporting a full 32k-recipe
normalized ingredient basket corpus for unsupervised distributional embedding
and ML substitution training.

Run via:
    python -m backend.app.data.ingest_allrecipes --limit 5000
"""

import argparse
import ast
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
import pyarrow.parquet as pq

from backend.app.core.logging import logger
from backend.app.data.database import bulk_insert_recipes, get_catalog_stats, init_db
from backend.app.data.seed_data import seed_database
from backend.app.services.image_service import resolve_dish_image

RAW_PARQUET_PATH = Path(__file__).resolve().parent / "raw" / "allrecipes.parquet"
BASKET_CORPUS_PATH = Path(__file__).resolve().parent / "raw" / "ingredient_baskets.json"
ALLRECIPES_PARQUET_URL = (
    "https://huggingface.co/datasets/Shengtao/recipe/resolve/refs%2Fconvert%2Fparquet/default/train/0000.parquet"
)

ACCENTS = ["#FFD5C2", "#F5D66F", "#C9DCC5", "#F6C8D0"]

FRACTION_MAP = {
    "¼": 0.25, "½": 0.5, "¾": 0.75, "⅓": 0.33, "⅔": 0.67, "⅛": 0.125, "⅜": 0.375, "⅝": 0.625, "⅞": 0.875,
}

UNITS_PATTERN = (
    r"cups?|tablespoons?|tbsp\.?|teaspoons?|tsp\.?|ounces?|oz\.?|pounds?|lbs?\.?|"
    r"grams?|g\.?|kilograms?|kg\.?|milliliters?|ml\.?|liters?|l\.?|cloves?|slices?|"
    r"cans?|jars?|packages?|pkgs?\.?|boxes?|bags?|bunches?|bunch|stalks?|sprigs?|"
    r"heads?|pinch(?:es)?|dash(?:es)?|quarts?|pints?|sticks?|ears?|fillets?|halves?|"
    r"pieces?|pcs\.?|strips?|loaves?|loaf|bottles?|sheets?|leaves?|drops?"
)

# Prep/state adjectives stripped when extracting clean ingredient names from raw recipe lines
PREP_NOISE_WORDS = re.compile(
    r"\b("
    r"freshly|fresh|dried|frozen|canned|cooked|uncooked|raw|hot|warm|cold|chilled|lukewarm|boiling|melted|softened|room temperature|"
    r"finely|coarsely|thinly|thickly|lightly|heavily|roughly|very|extra|super|"
    r"chopped|diced|minced|sliced|grated|shredded|crushed|mashed|peeled|seeded|cored|pitted|halved|quartered|cubed|"
    r"beaten|whisked|sifted|drained|rinsed|packed|divided|trimmed|deveined|thawed|toasted|roasted|blanched|steamed|boiled|"
    r"skinless|boneless|lean|trimmed|cut into.*|or to taste|to taste|as needed|optional|for garnish|for serving|"
    r"large|medium|small|whole|lean|low-fat|fat-free|reduced-fat|unsalted|salted|plain|pure|organic|all-natural|"
    r"such as.*|about|approximately|plus more.*"
    r")\b",
    re.IGNORECASE,
)

BRAND_CLEAN_RE = re.compile(r"\b\w+[®™]\b")


def ensure_raw_parquet() -> Path:
    """Download the real Allrecipes Parquet dataset if not already cached locally."""
    if RAW_PARQUET_PATH.exists() and RAW_PARQUET_PATH.stat().st_size > 1_000_000:
        return RAW_PARQUET_PATH
    RAW_PARQUET_PATH.parent.mkdir(parents=True, exist_ok=True)
    logger.info("Downloading real Allrecipes dataset (~31MB) from Hugging Face...")
    resp = httpx.get(ALLRECIPES_PARQUET_URL, follow_redirects=True, timeout=180)
    resp.raise_for_status()
    RAW_PARQUET_PATH.write_bytes(resp.content)
    logger.info("Downloaded %d bytes to %s", RAW_PARQUET_PATH.stat().st_size, RAW_PARQUET_PATH)
    return RAW_PARQUET_PATH


def _parse_amount(qty_str: str) -> float:
    s = qty_str.strip()
    if not s:
        return 1.0
    total = 0.0
    for ch, val in FRACTION_MAP.items():
        if ch in s:
            total += val
            s = s.replace(ch, " ")
    for tok in s.split():
        if "/" in tok:
            parts = tok.split("/", 1)
            try:
                num, den = float(parts[0]), float(parts[1])
                if den > 0:
                    total += num / den
            except ValueError:
                pass
        else:
            try:
                total += float(tok)
            except ValueError:
                pass
    return round(total, 2) if total > 0 else 1.0


LEADING_UNIT_CLEAN_RE = re.compile(
    rf"^(?:(?:to|\d+|[-/¼½¾⅓⅔⅛]+)\s+)*({UNITS_PATTERN})\b\s*(?:of\s+)?",
    re.IGNORECASE,
)


def parse_allrecipes_ingredient_line(line: str) -> Optional[Dict[str, Any]]:
    """Parse a raw Allrecipes ingredient string into clean {name, amount, unit}."""
    raw = line.strip()
    if not raw or len(raw) < 2:
        return None

    # Normalize thin spaces, brand symbols, and range phrases like '1 to 2 cups'
    text = raw.replace("\u2009", " ").replace("\xa0", " ")
    text = BRAND_CLEAN_RE.sub("", text)
    text = re.sub(r"\([^)]*\)", " ", text)
    text = re.sub(r"(\d+)\s+to\s+(\d+)", r"\2", text, flags=re.IGNORECASE)

    # Extract leading quantity + optional unit
    m = re.match(
        rf"^\s*([0-9¼½¾⅓⅔⅛⅜⅝⅞/\.\s-]+?)\s*({UNITS_PATTERN})?\b\s*(.*)$",
        text,
        re.IGNORECASE,
    )
    amount = 1.0
    unit = ""
    rest = text
    if m:
        qty_raw = m.group(1).strip()
        if any(c.isdigit() or c in FRACTION_MAP for c in qty_raw):
            amount = _parse_amount(qty_raw)
            unit = (m.group(2) or "").strip().rstrip(".").lower()
            rest = m.group(3).strip()

    # Strip trailing comma clauses & any leftover leading unit words (e.g. 'cups arborio rice', 'cubes chicken bouillon')
    rest = rest.split(",")[0].strip()
    rest = re.sub(r"^of\s+", "", rest, flags=re.IGNORECASE).strip()
    rest = LEADING_UNIT_CLEAN_RE.sub("", rest).strip()

    # Preserve compound 'sun-dried' before noise removal
    rest = re.sub(r"\bsun[\s-]+dried\b", "sun_dried", rest, flags=re.IGNORECASE)
    cleaned = PREP_NOISE_WORDS.sub(" ", rest)
    cleaned = cleaned.replace("sun_dried", "sun-dried")
    cleaned = re.sub(r"[^a-zA-Z0-9\s'-]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()

    # Clean compound salt & pepper seasoning
    if re.search(r"\bsalt\s+and\s+(?:ground\s+)?(?:black\s+)?pepper\b", cleaned, re.IGNORECASE):
        cleaned = "Salt"

    if len(cleaned) < 2:
        cleaned = re.sub(r"[^a-zA-Z0-9\s'-]", " ", rest.replace("sun_dried", "sun-dried"))
        cleaned = re.sub(r"\s+", " ", cleaned).strip()

    if len(cleaned) < 2 or len(cleaned) > 48:
        return None

    if cleaned.lower() in ("to taste", "as needed", "water as needed", "cooking spray"):
        return None

    return {
        "name": cleaned.title(),
        "amount": amount,
        "unit": unit,
    }


def _parse_total_minutes(total_time: Optional[str], prep_time: Optional[str], cook_time: Optional[str]) -> int:
    for val in (total_time, cook_time, prep_time):
        if not val or not isinstance(val, str):
            continue
        mins = 0
        h = re.search(r"(\d+)\s*h", val, re.IGNORECASE)
        m = re.search(r"(\d+)\s*m", val, re.IGNORECASE)
        if h:
            mins += int(h.group(1)) * 60
        if m:
            mins += int(m.group(1))
        if mins > 0:
            return min(mins, 240)
    return 25


def _extract_step_timers(steps: List[str]) -> List[int]:
    """Extract realistic countdown timer seconds from real step instructions."""
    timers: List[int] = []
    for step in steps:
        m = re.search(r"(\d+)\s*(?:to\s*\d+\s*)?(minutes?|mins?)", step, re.IGNORECASE)
        if m:
            mins = min(int(m.group(1)), 90)
            timers.append(mins * 60)
        else:
            h = re.search(r"(\d+)\s*(?:hours?|hrs?)", step, re.IGNORECASE)
            if h:
                timers.append(min(int(h.group(1)), 2) * 3600)
            else:
                timers.append(0)
    return timers


def _infer_cuisine(title: str, category: str, ing_text: str) -> str:
    combined = f"{title} {category} {ing_text}".lower()
    rules = [
        ("Indian", ("curry", "masala", "tikka", "paneer", "tandoori", "biryani", "naan", "dal", "chutney", "garam", "samosa")),
        ("Italian", ("pasta", "spaghetti", "penne", "lasagna", "risotto", "parmesan", "mozzarella", "pesto", "marinara", "alfredo", "pizza", "bruschetta", "gnocchi", "ravioli")),
        ("Mexican", ("taco", "burrito", "enchilada", "quesadilla", "salsa", "guacamole", "jalapeno", "cilantro", "tortilla", "fajita", "chili con", "nachos")),
        ("Chinese", ("stir fry", "stir-fry", "fried rice", "lo mein", "chow mein", "kung pao", "szechuan", "wonton", "sesame chicken", "general tso", "bok choy")),
        ("Japanese", ("teriyaki", "ramen", "miso", "udon", "sushi", "katsu", "tempura", "yakitori", "edamame")),
        ("Thai", ("thai", "pad thai", "lemongrass", "fish sauce", "coconut milk", "basil chicken")),
        ("Korean", ("korean", "kimchi", "bulgogi", "gochujang", "bibimbap")),
        ("Mediterranean", ("greek", "feta", "hummus", "tzatziki", "falafel", "tahini", "mediterranean", "olives", "couscous", "shawarma")),
        ("French", ("french", "crepe", "quiche", "ratatouille", "brioche", "béchamel", "dijon", "bourguignon", "gratin")),
        ("Spanish", ("paella", "tapas", "chorizo", "gazpacho", "sangria")),
    ]
    for cuisine, keywords in rules:
        if any(k in combined for k in keywords):
            return cuisine
    return "American"


def _infer_tastes(title: str, category: str, ing_text: str) -> List[str]:
    combined = f"{title} {category} {ing_text}".lower()
    tastes: List[str] = []
    if any(w in combined for w in ("spicy", "chili", "jalapeno", "cayenne", "sriracha", "hot sauce", "curry", "buffalo", "cajun", "pepper flakes")):
        tastes.append("spicy")
    if any(w in combined for w in ("dessert", "cake", "cookie", "brownie", "pie", "sweet", "honey", "maple", "chocolate", "cinnamon", "sugar", "berry", "apple")):
        tastes.append("sweet")
    if any(w in combined for w in ("creamy", "cream", "cheese", "butter", "alfredo", "ricotta", "yogurt", "sour cream", "mayonnaise", "coconut milk")):
        tastes.append("creamy")
    if any(w in combined for w in ("lemon", "lime", "vinegar", "tangy", "citrus", "tomato", "mustard", "bbq", "teriyaki")):
        tastes.append("tangy")
    if any(w in combined for w in ("salad", "fresh", "herb", "cucumber", "avocado", "mint", "basil", "zucchini", "grilled")):
        tastes.append("fresh")
    if any(w in combined for w in ("soup", "stew", "casserole", "baked", "roast", "mac", "pasta", "chili", "pot pie", "risotto", "mashed")):
        tastes.append("comfort")
    if "savory" not in tastes and "sweet" not in tastes:
        tastes.append("savory")
    return tastes[:3]


def _derive_tags(ing_names: List[str], protein_g: float) -> List[str]:
    from backend.app.ml.hard_filters import (
        _ingredient_has_dairy,
        _ingredient_has_egg,
        _ingredient_has_gluten,
        _ingredient_has_meat,
    )
    from backend.app.ml.normalizer import canonical_ingredient_key

    keyed = [(n, canonical_ingredient_key(n)) for n in ing_names]
    meat = any(_ingredient_has_meat(n, k) for n, k in keyed)
    dairy = any(_ingredient_has_dairy(n, k) for n, k in keyed)
    egg = any(_ingredient_has_egg(n, k) for n, k in keyed)
    gluten = any(_ingredient_has_gluten(n, k) for n, k in keyed)
    honey = any("honey" in n.lower() for n in ing_names)

    tags: List[str] = []
    if not meat:
        tags.append("Vegetarian")
    if not meat and not dairy and not egg and not honey:
        tags.append("Vegan")
    if not dairy:
        tags.append("Dairy-free")
    if not gluten:
        tags.append("Gluten-free")
    if protein_g >= 20.0:
        tags.append("High-protein")
    return tags


def ingest_allrecipes(limit: int = 4500, min_reviews: int = 5, min_rating: float = 3.9) -> Dict[str, Any]:
    """Ingest real Allrecipes data into SQLite and export the full 32k basket corpus."""
    parquet_path = ensure_raw_parquet()
    table = pq.read_table(
        parquet_path,
        columns=[
            "title", "category", "description", "rating", "review_count",
            "ingredients", "instructions_list", "prep_time", "cook_time",
            "total_time", "servings", "calories", "carbohydrates_g",
            "fat_g", "protein_g", "dietary_fiber_g", "image",
        ],
    )

    total_rows = table.num_rows
    logger.info("Loaded %d raw Allrecipes rows from %s", total_rows, parquet_path.name)

    all_baskets: List[List[str]] = []
    scored_candidates: List[Tuple[float, Dict[str, Any]]] = []
    seen_titles = set()

    for batch in table.to_batches(max_chunksize=4000):
        for row in batch.to_pylist():
            raw_ings = row.get("ingredients")
            if not raw_ings or not isinstance(raw_ings, str):
                continue

            parsed_ings: List[Dict[str, Any]] = []
            seen_ing_names = set()
            for part in raw_ings.split(";"):
                parsed = parse_allrecipes_ingredient_line(part)
                if parsed:
                    nl = parsed["name"].lower()
                    if nl not in seen_ing_names:
                        seen_ing_names.add(nl)
                        parsed_ings.append(parsed)

            if len(parsed_ings) >= 2:
                all_baskets.append([i["name"] for i in parsed_ings])

            # Filter high-quality recipes for SQLite catalog
            title = (row.get("title") or "").strip()
            if not title or len(title) < 3 or len(title) > 90:
                continue
            title_key = title.lower()
            if title_key in seen_titles:
                continue

            cat = (row.get("category") or "").strip().lower()
            if cat in ("drinks", "trusted-brands-recipes-and-tips"):
                continue

            if not (3 <= len(parsed_ings) <= 14):
                continue

            rating = float(row.get("rating") or 0.0)
            reviews = int(row.get("review_count") or 0)
            if rating < min_rating or reviews < min_reviews:
                continue

            # Parse instructions list
            inst_raw = row.get("instructions_list")
            steps: List[str] = []
            if isinstance(inst_raw, list):
                steps = [str(s).strip() for s in inst_raw if str(s).strip()]
            elif isinstance(inst_raw, str) and inst_raw.strip().startswith("["):
                try:
                    parsed_steps = ast.literal_eval(inst_raw)
                    if isinstance(parsed_steps, list):
                        steps = [str(s).strip() for s in parsed_steps if str(s).strip()]
                except Exception:
                    pass
            if not (2 <= len(steps) <= 10):
                continue

            minutes = _parse_total_minutes(row.get("total_time"), row.get("prep_time"), row.get("cook_time"))
            if minutes > 90:
                continue

            servings = max(1, min(12, int(round(float(row.get("servings") or 4)))))
            calories = int(round(float(row.get("calories") or 320)))
            protein_g = round(float(row.get("protein_g") or 12.0), 1)
            carbs_g = round(float(row.get("carbohydrates_g") or 30.0), 1)
            fat_g = round(float(row.get("fat_g") or 14.0), 1)
            fiber_g = round(float(row.get("dietary_fiber_g") or 3.0), 1)

            ing_names = [i["name"] for i in parsed_ings]
            ing_blob = " ".join(ing_names)
            cuisine = _infer_cuisine(title, cat, ing_blob)
            tastes = _infer_tastes(title, cat, ing_blob)
            tags = _derive_tags(ing_names, protein_g)

            if minutes <= 15 and len(steps) <= 4:
                effort, difficulty = "lazy", "Easy"
            elif minutes <= 35 and len(steps) <= 6:
                effort, difficulty = "easy", "Easy"
            else:
                effort, difficulty = "chef", "Medium"

            image = (row.get("image") or "").strip()
            if not image.startswith("http"):
                image = resolve_dish_image(title, cuisine, ing_names)

            desc = (row.get("description") or "").strip()
            if not desc or len(desc) < 12:
                desc = f"Community-rated {cuisine} dish made with {', '.join(ing_names[:4])}."
            elif len(desc) > 180:
                desc = desc[:177].rsplit(" ", 1)[0] + "…"

            # Prioritize non-dessert everyday cooking & high community engagement
            category_bonus = 1.15 if cat in ("main-dish", "world-cuisine", "meat-and-poultry", "seafood", "soups-stews-and-chili", "breakfast-and-brunch", "salad", "everyday-cooking") else (0.55 if cat == "desserts" else 0.85)
            quality_score = (rating * (1.0 + min(3.0, (reviews ** 0.35) / 4.0))) * category_bonus

            seen_titles.add(title_key)
            scored_candidates.append(
                (
                    quality_score,
                    {
                        "name": title,
                        "cuisine": cuisine,
                        "time": f"{minutes} min",
                        "difficulty": difficulty,
                        "tags": tags,
                        "desc": desc,
                        "image": image,
                        "cal": f"{calories} cal",
                        "rating": round(rating, 2),
                        "review_count": reviews,
                        "nutrition_data": {
                            "calories": calories,
                            "protein_g": protein_g,
                            "carbs_g": carbs_g,
                            "fat_g": fat_g,
                            "fiber_g": fiber_g,
                        },
                        "accent": ACCENTS[len(scored_candidates) % len(ACCENTS)],
                        "servings": servings,
                        "ingredients": parsed_ings,
                        "steps": steps,
                        "stepTimers": _extract_step_timers(steps),
                        "substitution": "",
                        "tastes": tastes,
                        "effort": effort,
                    },
                )
            )

    # Save all ~32k normalized ingredient baskets for unsupervised distributional embedding training
    BASKET_CORPUS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(BASKET_CORPUS_PATH, "w", encoding="utf-8") as f:
        json.dump(all_baskets, f)
    logger.info("Exported %d real culinary ingredient baskets to %s", len(all_baskets), BASKET_CORPUS_PATH)

    # Sort candidates by real quality & engagement, keep top `limit`
    scored_candidates.sort(key=lambda x: x[0], reverse=True)
    selected = [rec for _, rec in scored_candidates[:limit]]

    # Ensure baseline curated world recipes exist first (preserving IDs 1..221)
    init_db()
    seed_database()
    inserted = bulk_insert_recipes(selected, source="allrecipes_real", upsert_existing=False)
    stats = get_catalog_stats()
    logger.info("Ingested %d real Allrecipes dishes. Total DB catalog: %d", inserted, stats["total_recipes"])

    return {
        "raw_rows_processed": total_rows,
        "baskets_exported": len(all_baskets),
        "qualified_candidates": len(scored_candidates),
        "selected_for_catalog": len(selected),
        "newly_inserted": inserted,
        "catalog_stats": stats,
    }


def main():
    parser = argparse.ArgumentParser(description="Ingest real Allrecipes dataset into FridgeMind SQLite")
    parser.add_argument("--limit", type=int, default=4500, help="Number of top-rated real recipes to insert")
    args = parser.parse_args()
    summary = ingest_allrecipes(limit=args.limit)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

