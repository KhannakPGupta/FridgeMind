"""SQLite database connection, schema management, FTS5 search, and user feedback persistence."""

import sqlite3
import json
import re
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.ml.normalizer import (
    canonical_ingredient_key,
    normalize_ingredient_name,
    expand_pantry_search_terms,
)

# Cache initialized DB path to avoid running DDL on every single query
_INITIALIZED_DB_PATH: Optional[str] = None


def get_db_connection() -> sqlite3.Connection:
    """Return an open SQLite database connection with row factory."""
    db_path = settings.DATABASE_PATH
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def _build_fts_ingredients_text(ingredients: Any) -> str:
    """Build enriched FTS text containing both raw and canonical ingredient tokens."""
    if isinstance(ingredients, str):
        try:
            ingredients = json.loads(ingredients)
        except Exception:
            return ingredients

    tokens: List[str] = []
    if isinstance(ingredients, list):
        for item in ingredients:
            raw = item.get("name", "") if isinstance(item, dict) else str(item)
            raw = raw.strip()
            if not raw:
                continue
            key = canonical_ingredient_key(raw)
            canon = normalize_ingredient_name(raw)
            tokens.append(raw)
            if key and key.lower() != raw.lower():
                tokens.append(key)
            if canon and canon.lower() != raw.lower():
                tokens.append(canon)
    return " | ".join(tokens)


def _rebuild_fts_index(cursor: sqlite3.Cursor) -> None:
    """Rebuild the FTS5 virtual table with enriched canonical + raw ingredient text."""
    cursor.execute("DROP TABLE IF EXISTS recipes_fts")
    cursor.execute("""
        CREATE VIRTUAL TABLE recipes_fts USING fts5(
            recipe_id UNINDEXED,
            name,
            cuisine,
            tags,
            ingredients_text,
            tastes,
            tokenize='porter unicode61'
        )
    """)
    cursor.execute("SELECT id, name, cuisine, tags, ingredients, tastes FROM recipes")
    rows = cursor.fetchall()
    fts_rows = [
        (
            r["id"],
            r["name"],
            r["cuisine"],
            r["tags"],
            _build_fts_ingredients_text(r["ingredients"]),
            r["tastes"],
        )
        for r in rows
    ]
    cursor.executemany(
        "INSERT INTO recipes_fts (recipe_id, name, cuisine, tags, ingredients_text, tastes) VALUES (?, ?, ?, ?, ?, ?)",
        fts_rows,
    )


def init_db(force: bool = False):
    """Create recipe table, FTS5 virtual table, user_feedback table, and indexes once per path."""
    global _INITIALIZED_DB_PATH
    current_path = str(settings.DATABASE_PATH.resolve())
    if not force and _INITIALIZED_DB_PATH == current_path and settings.DATABASE_PATH.exists():
        return

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS recipes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                cuisine TEXT NOT NULL,
                time TEXT NOT NULL,
                difficulty TEXT NOT NULL,
                tags TEXT NOT NULL,
                desc TEXT NOT NULL,
                image TEXT NOT NULL,
                cal TEXT NOT NULL,
                rating REAL NOT NULL,
                accent TEXT NOT NULL,
                servings INTEGER NOT NULL,
                ingredients TEXT NOT NULL,
                steps TEXT NOT NULL,
                step_timers TEXT NOT NULL,
                substitution TEXT NOT NULL,
                tastes TEXT NOT NULL,
                effort TEXT NOT NULL,
                source TEXT DEFAULT 'catalog',
                review_count INTEGER DEFAULT 0,
                nutrition_json TEXT DEFAULT ''
            )
        """)
        cursor.execute("PRAGMA table_info(recipes)")
        columns = [row["name"] for row in cursor.fetchall()]
        if "source" not in columns:
            cursor.execute("ALTER TABLE recipes ADD COLUMN source TEXT DEFAULT 'catalog'")
        if "review_count" not in columns:
            cursor.execute("ALTER TABLE recipes ADD COLUMN review_count INTEGER DEFAULT 0")
        if "nutrition_json" not in columns:
            cursor.execute("ALTER TABLE recipes ADD COLUMN nutrition_json TEXT DEFAULT ''")

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recipe_id INTEGER NOT NULL,
                action TEXT NOT NULL,
                pantry_json TEXT NOT NULL,
                preferences_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_feedback_recipe ON user_feedback(recipe_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_recipes_cuisine ON recipes(cuisine)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_recipes_effort ON recipes(effort)")
        cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_recipes_name_unique ON recipes(lower(name))")

        cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='recipes_fts'")
        fts_meta = cursor.fetchone()
        if not fts_meta or "porter" not in (fts_meta["sql"] or "").lower():
            _rebuild_fts_index(cursor)
        else:
            cursor.execute("SELECT COUNT(*) FROM recipes_fts")
            fts_count = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM recipes")
            main_count = cursor.fetchone()[0]
            if fts_count != main_count:
                _rebuild_fts_index(cursor)

        conn.commit()
    _INITIALIZED_DB_PATH = current_path


def row_to_recipe_dict(row: sqlite3.Row) -> Dict[str, Any]:
    """Convert an SQLite row to a recipe dictionary matching RecipeResponse schema."""
    keys = row.keys()
    review_count = int(row["review_count"]) if "review_count" in keys and row["review_count"] is not None else 0
    nutr_raw = row["nutrition_json"] if "nutrition_json" in keys else ""
    nutrition = None
    if nutr_raw:
        try:
            nutrition = json.loads(nutr_raw)
        except Exception:
            nutrition = None

    return {
        "id": row["id"],
        "name": row["name"],
        "cuisine": row["cuisine"],
        "time": row["time"],
        "difficulty": row["difficulty"],
        "tags": json.loads(row["tags"]) if isinstance(row["tags"], str) else row["tags"],
        "desc": row["desc"],
        "image": row["image"],
        "cal": row["cal"],
        "rating": float(row["rating"]),
        "review_count": review_count,
        "nutrition_data": nutrition,
        "match": 95,
        "accent": row["accent"],
        "servings": int(row["servings"]),
        "ingredients": json.loads(row["ingredients"]) if isinstance(row["ingredients"], str) else row["ingredients"],
        "steps": json.loads(row["steps"]) if isinstance(row["steps"], str) else row["steps"],
        "stepTimers": json.loads(row["step_timers"]) if isinstance(row["step_timers"], str) else row["step_timers"],
        "substitution": row["substitution"],
        "tastes": json.loads(row["tastes"]) if isinstance(row["tastes"], str) else row["tastes"],
        "effort": row["effort"],
    }


def get_all_recipes() -> List[Dict[str, Any]]:
    """Fetch all recipes from SQLite catalog."""
    init_db()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM recipes ORDER BY id ASC")
        rows = cursor.fetchall()
        return [row_to_recipe_dict(r) for r in rows]


def get_recipes_by_ids(recipe_ids: List[int]) -> List[Dict[str, Any]]:
    """Fetch recipes matching an explicit list of IDs, preserving requested order."""
    if not recipe_ids:
        return []
    init_db()
    placeholders = ",".join("?" for _ in recipe_ids)
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(f"SELECT * FROM recipes WHERE id IN ({placeholders})", recipe_ids)
        by_id = {r["id"]: row_to_recipe_dict(r) for r in cursor.fetchall()}
    return [by_id[rid] for rid in recipe_ids if rid in by_id]


def get_recipe_by_id(recipe_id: int) -> Optional[Dict[str, Any]]:
    """Retrieve single recipe by ID."""
    init_db()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM recipes WHERE id = ?", (recipe_id,))
        row = cursor.fetchone()
        return row_to_recipe_dict(row) if row else None


def get_recipe_count() -> int:
    """Return total number of recipes stored in the catalog."""
    init_db()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM recipes")
        return cursor.fetchone()[0]


def save_recipe(recipe: Dict[str, Any], source: str = "gemini") -> int:
    """Insert or update a recipe safely with case-insensitive deduplication."""
    init_db()
    clean_name = recipe["name"].strip()
    ingredients_json = json.dumps(recipe.get("ingredients", []))
    steps_json = json.dumps(recipe.get("steps", []))
    timers_json = json.dumps(recipe.get("stepTimers", recipe.get("step_timers", [0] * len(recipe.get("steps", [])))))
    tags_json = json.dumps(recipe.get("tags", []))
    tastes_json = json.dumps(recipe.get("tastes", ["savory"]))
    review_count = int(recipe.get("review_count", 0))
    nutrition_json = json.dumps(recipe["nutrition_data"]) if recipe.get("nutrition_data") else ""

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM recipes WHERE lower(name) = lower(?)", (clean_name,))
        existing = cursor.fetchone()

        if existing:
            recipe_id = existing["id"]
            cursor.execute("""
                UPDATE recipes SET
                    cuisine=?, time=?, difficulty=?, tags=?, desc=?, image=?,
                    cal=?, rating=?, accent=?, servings=?, ingredients=?,
                    steps=?, step_timers=?, substitution=?, tastes=?, effort=?,
                    review_count=?, nutrition_json=?
                WHERE id = ?
            """, (
                recipe.get("cuisine", "Global"),
                recipe.get("time", "20 min"),
                recipe.get("difficulty", "Easy"),
                tags_json,
                recipe.get("desc", ""),
                recipe.get("image", "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=600&h=380&fit=crop&auto=format"),
                recipe.get("cal", "300 cal"),
                float(recipe.get("rating", 4.8)),
                recipe.get("accent", "#FFD5C2"),
                int(recipe.get("servings", 2)),
                ingredients_json,
                steps_json,
                timers_json,
                recipe.get("substitution", ""),
                tastes_json,
                recipe.get("effort", "easy"),
                review_count,
                nutrition_json,
                recipe_id,
            ))
        else:
            cursor.execute("""
                INSERT INTO recipes (
                    name, cuisine, time, difficulty, tags, desc, image,
                    cal, rating, accent, servings, ingredients, steps, step_timers,
                    substitution, tastes, effort, source, review_count, nutrition_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                clean_name,
                recipe.get("cuisine", "Global"),
                recipe.get("time", "20 min"),
                recipe.get("difficulty", "Easy"),
                tags_json,
                recipe.get("desc", ""),
                recipe.get("image", "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=600&h=380&fit=crop&auto=format"),
                recipe.get("cal", "300 cal"),
                float(recipe.get("rating", 4.8)),
                recipe.get("accent", "#FFD5C2"),
                int(recipe.get("servings", 2)),
                ingredients_json,
                steps_json,
                timers_json,
                recipe.get("substitution", ""),
                tastes_json,
                recipe.get("effort", "easy"),
                source,
                review_count,
                nutrition_json,
            ))
            recipe_id = cursor.lastrowid or 0

        try:
            cursor.execute("DELETE FROM recipes_fts WHERE recipe_id = ?", (recipe_id,))
            cursor.execute("""
                INSERT INTO recipes_fts (recipe_id, name, cuisine, tags, ingredients_text, tastes)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                recipe_id,
                clean_name,
                recipe.get("cuisine", "Global"),
                tags_json,
                _build_fts_ingredients_text(recipe.get("ingredients", [])),
                tastes_json,
            ))
        except Exception as fts_exc:
            logger.warning("Could not sync FTS for recipe %s: %s", clean_name, fts_exc)

        conn.commit()
        return recipe_id


def bulk_insert_recipes(recipes: List[Dict[str, Any]], source: str = "catalog", upsert_existing: bool = False) -> int:
    """Insert (or upsert) multiple recipes efficiently and rebuild the FTS5 index."""
    init_db()
    inserted = 0

    unique_batch = []
    seen = set()
    for r in recipes:
        clean_name = r.get("name", "").strip().lower()
        if clean_name and clean_name not in seen:
            seen.add(clean_name)
            unique_batch.append(r)

    with get_db_connection() as conn:
        cursor = conn.cursor()
        for r in unique_batch:
            try:
                clean_name = r["name"].strip()
                ingredients_json = json.dumps(r.get("ingredients", []))
                steps_json = json.dumps(r.get("steps", []))
                timers_json = json.dumps(r.get("step_timers", r.get("stepTimers", [0] * len(r.get("steps", [])))))
                tags_json = json.dumps(r.get("tags", []))
                tastes_json = json.dumps(r.get("tastes", ["savory"]))
                review_count = int(r.get("review_count", 0))
                nutrition_json = json.dumps(r["nutrition_data"]) if r.get("nutrition_data") else ""

                cursor.execute("SELECT id FROM recipes WHERE lower(name) = lower(?)", (clean_name,))
                existing = cursor.fetchone()
                if existing:
                    if upsert_existing:
                        cursor.execute("""
                            UPDATE recipes SET
                                cuisine=?, time=?, difficulty=?, tags=?, desc=?, image=?,
                                cal=?, rating=?, accent=?, servings=?, ingredients=?,
                                steps=?, step_timers=?, substitution=?, tastes=?, effort=?,
                                review_count=?, nutrition_json=?
                            WHERE id = ?
                        """, (
                            r.get("cuisine", "Global"),
                            r.get("time", "20 min"),
                            r.get("difficulty", "Easy"),
                            tags_json,
                            r.get("desc", ""),
                            r.get("image", "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=600&h=380&fit=crop&auto=format"),
                            r.get("cal", "300 cal"),
                            float(r.get("rating", 4.8)),
                            r.get("accent", "#FFD5C2"),
                            int(r.get("servings", 2)),
                            ingredients_json,
                            steps_json,
                            timers_json,
                            r.get("substitution", ""),
                            tastes_json,
                            r.get("effort", "easy"),
                            review_count,
                            nutrition_json,
                            existing["id"],
                        ))
                    continue

                explicit_id = r.get("id")
                if explicit_id is not None:
                    cursor.execute("SELECT id FROM recipes WHERE id = ?", (explicit_id,))
                    if cursor.fetchone() is not None:
                        explicit_id = None

                if explicit_id is not None:
                    cursor.execute("""
                        INSERT INTO recipes (
                            id, name, cuisine, time, difficulty, tags, desc, image,
                            cal, rating, accent, servings, ingredients, steps, step_timers,
                            substitution, tastes, effort, source, review_count, nutrition_json
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        int(explicit_id),
                        clean_name,
                        r.get("cuisine", "Global"),
                        r.get("time", "20 min"),
                        r.get("difficulty", "Easy"),
                        tags_json,
                        r.get("desc", ""),
                        r.get("image", "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=600&h=380&fit=crop&auto=format"),
                        r.get("cal", "300 cal"),
                        float(r.get("rating", 4.8)),
                        r.get("accent", "#FFD5C2"),
                        int(r.get("servings", 2)),
                        ingredients_json,
                        steps_json,
                        timers_json,
                        r.get("substitution", ""),
                        tastes_json,
                        r.get("effort", "easy"),
                        source,
                        review_count,
                        nutrition_json,
                    ))
                else:
                    cursor.execute("""
                        INSERT INTO recipes (
                            name, cuisine, time, difficulty, tags, desc, image,
                            cal, rating, accent, servings, ingredients, steps, step_timers,
                            substitution, tastes, effort, source, review_count, nutrition_json
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        clean_name,
                        r.get("cuisine", "Global"),
                        r.get("time", "20 min"),
                        r.get("difficulty", "Easy"),
                        tags_json,
                        r.get("desc", ""),
                        r.get("image", "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=600&h=380&fit=crop&auto=format"),
                        r.get("cal", "300 cal"),
                        float(r.get("rating", 4.8)),
                        r.get("accent", "#FFD5C2"),
                        int(r.get("servings", 2)),
                        ingredients_json,
                        steps_json,
                        timers_json,
                        r.get("substitution", ""),
                        tastes_json,
                        r.get("effort", "easy"),
                        source,
                        review_count,
                        nutrition_json,
                    ))
                if cursor.rowcount > 0:
                    inserted += 1
            except Exception as exc:
                logger.warning("Could not insert recipe '%s': %s", r.get("name"), exc)

        try:
            _rebuild_fts_index(cursor)
        except Exception as fts_exc:
            logger.warning("Could not refresh FTS after bulk insert: %s", fts_exc)

        conn.commit()
    return inserted


def search_candidate_recipes_fts(pantry_terms: List[str], limit: int = 120) -> List[Dict[str, Any]]:
    """Sub-millisecond candidate retrieval using SQLite FTS5 porter-stemmed index."""
    init_db()
    if not pantry_terms:
        return get_all_recipes()

    expanded = expand_pantry_search_terms(pantry_terms)
    clean_terms = []
    for t in expanded:
        cleaned = re.sub(r"[^\w\s]", "", t).strip()
        if cleaned and len(cleaned) > 1:
            clean_terms.append(f'"{cleaned}"')

    if not clean_terms:
        return get_all_recipes()

    fts_query = " OR ".join(clean_terms)

    with get_db_connection() as conn:
        cursor = conn.cursor()
        try:
            cursor.execute("""
                SELECT r.* FROM recipes r
                JOIN recipes_fts fts ON r.id = fts.recipe_id
                WHERE recipes_fts MATCH ?
                ORDER BY bm25(recipes_fts, 1.0, 0.5, 0.5, 4.0, 0.5)
                LIMIT ?
            """, (fts_query, limit))
            rows = cursor.fetchall()

            results: List[Dict[str, Any]] = []
            seen_names = set()
            for r in rows:
                recipe_dict = row_to_recipe_dict(r)
                name_key = recipe_dict["name"].strip().lower()
                if name_key not in seen_names:
                    seen_names.add(name_key)
                    results.append(recipe_dict)

            if len(results) < 15:
                cursor.execute("SELECT * FROM recipes ORDER BY review_count DESC, rating DESC LIMIT ?", (min(limit, 40),))
                for r in cursor.fetchall():
                    recipe_dict = row_to_recipe_dict(r)
                    name_key = recipe_dict["name"].strip().lower()
                    if name_key not in seen_names:
                        results.append(recipe_dict)
                        seen_names.add(name_key)
                    if len(results) >= min(limit, 40):
                        break

            return results
        except Exception as exc:
            logger.warning("FTS search failed for query '%s' (%s), using top-rated fallback", fts_query, exc)
            with get_db_connection() as conn2:
                c2 = conn2.cursor()
                c2.execute("SELECT * FROM recipes ORDER BY review_count DESC, rating DESC LIMIT ?", (limit,))
                return [row_to_recipe_dict(r) for r in c2.fetchall()]


def record_user_feedback(
    recipe_id: int,
    action: str,
    pantry: List[str],
    preferences: Dict[str, Any],
) -> int:
    """Persist real user interaction (view, save, cook_complete, swap, skip) for online ML retraining."""
    init_db()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO user_feedback (recipe_id, action, pantry_json, preferences_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                int(recipe_id),
                action.strip().lower(),
                json.dumps(pantry),
                json.dumps(preferences),
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        conn.commit()
        return cursor.lastrowid or 0


def get_feedback_records(limit: int = 5000) -> List[Dict[str, Any]]:
    """Fetch logged user interaction records for online ML fine-tuning."""
    init_db()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, recipe_id, action, pantry_json, preferences_json, created_at FROM user_feedback ORDER BY id DESC LIMIT ?",
            (limit,),
        )
        rows = cursor.fetchall()
        out = []
        for r in rows:
            out.append({
                "id": r["id"],
                "recipe_id": r["recipe_id"],
                "action": r["action"],
                "pantry": json.loads(r["pantry_json"]),
                "preferences": json.loads(r["preferences_json"]),
                "created_at": r["created_at"],
            })
        return out


def get_catalog_stats() -> Dict[str, Any]:
    """Return database statistics: count by cuisine, count by source, total count, feedback count."""
    init_db()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM recipes")
        total = cursor.fetchone()[0]

        cursor.execute("SELECT cuisine, COUNT(*) as count FROM recipes GROUP BY cuisine ORDER BY count DESC")
        by_cuisine = {row["cuisine"]: row["count"] for row in cursor.fetchall()}

        cursor.execute("SELECT source, COUNT(*) as count FROM recipes GROUP BY source ORDER BY count DESC")
        by_source = {row["source"]: row["count"] for row in cursor.fetchall()}

        cursor.execute("SELECT COUNT(*) FROM user_feedback")
        feedback_count = cursor.fetchone()[0]

        return {
            "total_recipes": total,
            "by_cuisine": by_cuisine,
            "by_source": by_source,
            "feedback_events": feedback_count,
        }
