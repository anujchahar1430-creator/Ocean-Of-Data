"""
OCEAN OF DATA — Database Layer
Unified SQLite schema for all public data sources.
"""
import sqlite3
import os
from contextlib import contextmanager
from backend.config import DB_PATH


def get_connection() -> sqlite3.Connection:
    """Get a database connection with optimized settings."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


@contextmanager
def get_db():
    """Context manager for database connections."""
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """Create all tables if they don't exist."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with get_db() as conn:
        conn.executescript("""
            -- ── Indicators: What data exists ────────────────────
            CREATE TABLE IF NOT EXISTS indicators (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                source      TEXT    NOT NULL,
                category    TEXT    NOT NULL,
                indicator_code TEXT NOT NULL,
                indicator_name TEXT NOT NULL,
                unit        TEXT,
                description TEXT,
                source_url  TEXT,
                source_license TEXT,
                last_updated TEXT,
                earliest_year INTEGER,
                latest_year   INTEGER,
                UNIQUE(source, indicator_code)
            );

            -- ── Entities: Countries, continents, states ─────────
            CREATE TABLE IF NOT EXISTS entities (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                iso_code  TEXT,
                name      TEXT    NOT NULL,
                type      TEXT    DEFAULT 'country',
                parent_iso TEXT,
                continent TEXT,
                UNIQUE(iso_code, type)
            );

            -- ── Datapoints: The actual values ───────────────────
            CREATE TABLE IF NOT EXISTS datapoints (
                indicator_id INTEGER NOT NULL REFERENCES indicators(id),
                entity_id    INTEGER NOT NULL REFERENCES entities(id),
                year         INTEGER NOT NULL,
                value        REAL,
                PRIMARY KEY(indicator_id, entity_id, year)
            );

            -- ── Saved queries ───────────────────────────────────
            CREATE TABLE IF NOT EXISTS saved_queries (
                id          TEXT PRIMARY KEY,
                title       TEXT NOT NULL,
                description TEXT,
                config      TEXT NOT NULL,
                is_public   INTEGER DEFAULT 1,
                created_at  TEXT,
                likes       INTEGER DEFAULT 0
            );

            -- ── Indexes for fast queries ────────────────────────
            CREATE INDEX IF NOT EXISTS idx_dp_indicator
                ON datapoints(indicator_id);
            CREATE INDEX IF NOT EXISTS idx_dp_entity
                ON datapoints(entity_id);
            CREATE INDEX IF NOT EXISTS idx_dp_year
                ON datapoints(year);
            CREATE INDEX IF NOT EXISTS idx_indicators_source
                ON indicators(source);
            CREATE INDEX IF NOT EXISTS idx_indicators_category
                ON indicators(category);
            CREATE INDEX IF NOT EXISTS idx_entities_type
                ON entities(type);
            CREATE INDEX IF NOT EXISTS idx_entities_continent
                ON entities(continent);
        """)

        # Full-text search (separate because FTS can't use IF NOT EXISTS easily)
        try:
            conn.execute("""
                CREATE VIRTUAL TABLE indicators_fts USING fts5(
                    indicator_name, category, description, source,
                    content=indicators,
                    content_rowid=id
                )
            """)
        except sqlite3.OperationalError:
            pass  # Already exists


# ── Query helpers ────────────────────────────────────────────

def search_indicators(query: str, source: str = None, category: str = None,
                      limit: int = 50) -> list[dict]:
    """Full-text search across all indicators."""
    with get_db() as conn:
        if query:
            sql = """
                SELECT i.* FROM indicators i
                JOIN indicators_fts fts ON i.id = fts.rowid
                WHERE indicators_fts MATCH ?
            """
            params = [query]
        else:
            sql = "SELECT * FROM indicators WHERE 1=1"
            params = []

        if source:
            sql += " AND i.source = ?" if query else " AND source = ?"
            params.append(source)
        if category:
            sql += " AND i.category = ?" if query else " AND category = ?"
            params.append(category)

        sql += f" LIMIT {limit}"
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]


def get_datapoints(indicator_ids: list[int], entity_ids: list[int],
                   year_start: int = 1900, year_end: int = 2024) -> list[dict]:
    """Fetch data points for given indicators and entities within year range."""
    with get_db() as conn:
        placeholders_ind = ",".join("?" * len(indicator_ids))
        placeholders_ent = ",".join("?" * len(entity_ids))
        sql = f"""
            SELECT d.year, d.value,
                   i.indicator_name, i.unit, i.source, i.source_url, i.source_license,
                   e.name as entity_name, e.iso_code, e.type as entity_type
            FROM datapoints d
            JOIN indicators i ON d.indicator_id = i.id
            JOIN entities e   ON d.entity_id = e.id
            WHERE d.indicator_id IN ({placeholders_ind})
              AND d.entity_id IN ({placeholders_ent})
              AND d.year BETWEEN ? AND ?
            ORDER BY d.year
        """
        params = [*indicator_ids, *entity_ids, year_start, year_end]
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]


def get_entities(entity_type: str = None, continent: str = None,
                 parent_iso: str = None) -> list[dict]:
    """Get geographic entities with optional filters."""
    with get_db() as conn:
        sql = "SELECT * FROM entities WHERE 1=1"
        params = []
        if entity_type:
            sql += " AND type = ?"
            params.append(entity_type)
        if continent:
            sql += " AND continent = ?"
            params.append(continent)
        if parent_iso:
            sql += " AND parent_iso = ?"
            params.append(parent_iso)
        sql += " ORDER BY name"
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]


def get_categories() -> list[str]:
    """Get all unique data categories."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT DISTINCT category FROM indicators ORDER BY category"
        ).fetchall()
        return [r["category"] for r in rows]


def get_sources() -> list[str]:
    """Get all unique data sources."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT DISTINCT source FROM indicators ORDER BY source"
        ).fetchall()
        return [r["source"] for r in rows]


def get_stats() -> dict:
    """Get database statistics."""
    with get_db() as conn:
        indicators = conn.execute("SELECT COUNT(*) as c FROM indicators").fetchone()["c"]
        entities = conn.execute("SELECT COUNT(*) as c FROM entities").fetchone()["c"]
        datapoints = conn.execute("SELECT COUNT(*) as c FROM datapoints").fetchone()["c"]
        sources = conn.execute("SELECT COUNT(DISTINCT source) as c FROM indicators").fetchone()["c"]
        return {
            "indicators": indicators,
            "entities": entities,
            "datapoints": datapoints,
            "sources": sources
        }


# ── Insert helpers (used by ETL connectors) ─────────────────

def upsert_entity(iso_code: str, name: str, entity_type: str = "country",
                  parent_iso: str = None, continent: str = None,
                  conn: sqlite3.Connection = None) -> int:
    """Insert or update an entity, return its id."""
    def _do(c):
        c.execute("""
            INSERT INTO entities (iso_code, name, type, parent_iso, continent)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(iso_code, type) DO UPDATE SET
                name = excluded.name,
                parent_iso = excluded.parent_iso,
                continent = excluded.continent
        """, (iso_code, name, entity_type, parent_iso, continent))
        row = c.execute(
            "SELECT id FROM entities WHERE iso_code = ? AND type = ?",
            (iso_code, entity_type)
        ).fetchone()
        return row["id"]

    if conn:
        return _do(conn)
    with get_db() as c:
        return _do(c)


def upsert_indicator(source: str, category: str, indicator_code: str,
                     indicator_name: str, unit: str = None,
                     description: str = None, source_url: str = None,
                     source_license: str = None, last_updated: str = None,
                     conn: sqlite3.Connection = None) -> int:
    """Insert or update an indicator, return its id."""
    def _do(c):
        c.execute("""
            INSERT INTO indicators
                (source, category, indicator_code, indicator_name, unit,
                 description, source_url, source_license, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(source, indicator_code) DO UPDATE SET
                indicator_name = excluded.indicator_name,
                unit = excluded.unit,
                description = excluded.description,
                source_url = excluded.source_url,
                source_license = excluded.source_license,
                last_updated = excluded.last_updated
        """, (source, category, indicator_code, indicator_name, unit,
              description, source_url, source_license, last_updated))
        row = c.execute(
            "SELECT id FROM indicators WHERE source = ? AND indicator_code = ?",
            (source, indicator_code)
        ).fetchone()
        return row["id"]

    if conn:
        return _do(conn)
    with get_db() as c:
        return _do(c)


def insert_datapoints_batch(rows: list[tuple], conn: sqlite3.Connection = None):
    """
    Bulk insert datapoints. Each row: (indicator_id, entity_id, year, value).
    Skips duplicates.
    """
    def _do(c):
        c.executemany("""
            INSERT OR IGNORE INTO datapoints (indicator_id, entity_id, year, value)
            VALUES (?, ?, ?, ?)
        """, rows)

    if conn:
        _do(conn)
    else:
        with get_db() as c:
            _do(c)


def rebuild_fts():
    """Rebuild the full-text search index."""
    with get_db() as conn:
        conn.execute("INSERT INTO indicators_fts(indicators_fts) VALUES('rebuild')")


def get_correlation_data(indicator_id_x: int, indicator_id_y: int,
                         entity_ids: list[int],
                         year_start: int = 1900, year_end: int = 2024) -> dict:
    """
    Get paired data for two indicators across entities for correlation calculation.
    Returns matched (year, entity) pairs where both indicators have values.
    """
    with get_db() as conn:
        placeholders = ",".join("?" * len(entity_ids))
        sql = f"""
            SELECT d1.year, d1.value as value_x, d2.value as value_y,
                   e.name as entity_name, e.iso_code,
                   i1.indicator_name as indicator_x, i2.indicator_name as indicator_y
            FROM datapoints d1
            JOIN datapoints d2 ON d1.entity_id = d2.entity_id AND d1.year = d2.year
            JOIN entities e ON d1.entity_id = e.id
            JOIN indicators i1 ON d1.indicator_id = i1.id
            JOIN indicators i2 ON d2.indicator_id = i2.id
            WHERE d1.indicator_id = ? AND d2.indicator_id = ?
              AND d1.entity_id IN ({placeholders})
              AND d1.year BETWEEN ? AND ?
            ORDER BY d1.year
        """
        params = [indicator_id_x, indicator_id_y, *entity_ids, year_start, year_end]
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]


def get_population_data(entity_ids: list[int],
                        year_start: int = 1900, year_end: int = 2024) -> dict:
    """Get population data for per-capita normalization."""
    with get_db() as conn:
        placeholders = ",".join("?" * len(entity_ids))
        sql = f"""
            SELECT d.entity_id, d.year, d.value
            FROM datapoints d
            JOIN indicators i ON d.indicator_id = i.id
            WHERE (i.indicator_name LIKE '%Population%' OR i.indicator_code LIKE '%population%')
              AND i.unit IN ('people', 'thousands', 'millions', '1000 persons')
              AND d.entity_id IN ({placeholders})
              AND d.year BETWEEN ? AND ?
            ORDER BY d.year
        """
        params = [*entity_ids, year_start, year_end]
        rows = conn.execute(sql, params).fetchall()

        # Build lookup: {entity_id: {year: population_value}}
        pop_data = {}
        for r in rows:
            eid = r["entity_id"]
            if eid not in pop_data:
                pop_data[eid] = {}
            val = r["value"]
            unit_check = conn.execute(
                "SELECT unit FROM indicators i JOIN datapoints d ON i.id = d.indicator_id WHERE d.entity_id = ? AND d.year = ? LIMIT 1",
                (eid, r["year"])
            ).fetchone()
            # Normalize to actual people count
            if val and val < 1e6:  # Likely in thousands or millions
                val = val * 1000  # Assume thousands
            pop_data[eid][r["year"]] = val
        return pop_data

