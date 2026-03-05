"""
OCEAN OF DATA — FastAPI Server
REST API for the frontend dashboard.
"""
import json
import math
import uuid
from datetime import datetime, timezone
from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from contextlib import asynccontextmanager
from pathlib import Path

from backend.config import CORS_ORIGINS
from backend.database import (
    init_db, search_indicators, get_datapoints, get_entities,
    get_categories, get_sources, get_stats, get_db,
    get_correlation_data
)
from backend.models import (
    IndicatorOut, EntityOut, DatapointOut, CompareRequest,
    SavedQueryIn, SavedQueryOut, StatsOut,
    CorrelationRequest, CorrelationResult
)
from backend.etl.registry import SOURCE_INFO


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="OCEAN OF DATA",
    description="Unified public data for long-term analysis. Compare any dataset across countries, continents, and time.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Health Check ─────────────────────────────────────────────

@app.get("/api/health")
def api_health():
    """Health check endpoint for deployment monitoring."""
    try:
        stats = get_stats()
        return {"status": "healthy", "stats": stats}
    except Exception as e:
        return {"status": "unhealthy", "error": str(e)}


# ── Stats & Info ─────────────────────────────────────────────

@app.get("/api/stats", response_model=StatsOut)
def api_stats():
    """Get database statistics."""
    return get_stats()


@app.get("/api/sources")
def api_sources():
    """Get all data sources with their metadata."""
    return SOURCE_INFO


# ── Indicators ───────────────────────────────────────────────

@app.get("/api/indicators", response_model=list[IndicatorOut])
def api_indicators(
    q: str = Query(default="", description="Search query"),
    source: str = Query(default=None, description="Filter by source"),
    category: str = Query(default=None, description="Filter by category"),
    limit: int = Query(default=50, le=200),
):
    """Search indicators across all data sources."""
    return search_indicators(query=q, source=source, category=category, limit=limit)


@app.get("/api/categories")
def api_categories():
    """Get all available data categories."""
    return get_categories()


# ── Entities (Geographic) ───────────────────────────────────

@app.get("/api/entities", response_model=list[EntityOut])
def api_entities(
    type: str = Query(default=None, description="country, continent, state, world"),
    continent: str = Query(default=None, description="Filter by continent"),
    parent_iso: str = Query(default=None, description="Filter states by parent country ISO code"),
):
    """Get geographic entities."""
    return get_entities(entity_type=type, continent=continent, parent_iso=parent_iso)


# ── Data Comparison (Core Feature!) ─────────────────────────

@app.post("/api/compare", response_model=list[DatapointOut])
def api_compare(req: CompareRequest):
    """
    THE CORE ENDPOINT: Compare multiple indicators across entities and time.
    User selects indicators + countries → gets overlaid data for graphing.
    """
    if not req.indicator_ids or not req.entity_ids:
        raise HTTPException(400, "Must provide at least one indicator and one entity")
    if len(req.indicator_ids) > 10:
        raise HTTPException(400, "Maximum 10 indicators per comparison")
    if len(req.entity_ids) > 20:
        raise HTTPException(400, "Maximum 20 entities per comparison")

    return get_datapoints(
        indicator_ids=req.indicator_ids,
        entity_ids=req.entity_ids,
        year_start=req.year_start,
        year_end=req.year_end,
    )


# ── Correlation Calculator ──────────────────────────────────

@app.post("/api/correlate", response_model=CorrelationResult)
def api_correlate(req: CorrelationRequest):
    """
    Calculate Pearson correlation between two indicators.
    Returns r-value, r², interpretation, and paired data.
    """
    if not req.entity_ids:
        raise HTTPException(400, "Must provide at least one entity")

    pairs = get_correlation_data(
        indicator_id_x=req.indicator_id_x,
        indicator_id_y=req.indicator_id_y,
        entity_ids=req.entity_ids,
        year_start=req.year_start,
        year_end=req.year_end,
    )

    if len(pairs) < 3:
        raise HTTPException(400, "Need at least 3 data pairs for correlation")

    # Calculate Pearson correlation
    xs = [p["value_x"] for p in pairs]
    ys = [p["value_y"] for p in pairs]
    n = len(xs)

    mean_x = sum(xs) / n
    mean_y = sum(ys) / n

    cov = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    std_x = math.sqrt(sum((x - mean_x) ** 2 for x in xs))
    std_y = math.sqrt(sum((y - mean_y) ** 2 for y in ys))

    if std_x == 0 or std_y == 0:
        r = 0.0
    else:
        r = cov / (std_x * std_y)

    r_sq = r ** 2

    # Interpret
    abs_r = abs(r)
    if abs_r >= 0.9:
        strength = "Very strong"
    elif abs_r >= 0.7:
        strength = "Strong"
    elif abs_r >= 0.5:
        strength = "Moderate"
    elif abs_r >= 0.3:
        strength = "Weak"
    else:
        strength = "Very weak / no"

    direction = "positive" if r > 0 else "negative" if r < 0 else "no"
    interp = f"{strength} {direction} correlation (r = {r:.3f})"
    if abs_r >= 0.5:
        interp += ". ⚠️ Remember: correlation ≠ causation!"

    return CorrelationResult(
        r_value=round(r, 4),
        r_squared=round(r_sq, 4),
        interpretation=interp,
        n_points=n,
        indicator_x=pairs[0]["indicator_x"] if pairs else "",
        indicator_y=pairs[0]["indicator_y"] if pairs else "",
        data_pairs=[{"year": p["year"], "x": p["value_x"], "y": p["value_y"],
                     "entity": p["entity_name"]} for p in pairs],
    )


# ── Saved Queries ────────────────────────────────────────────

@app.post("/api/queries", response_model=SavedQueryOut)
def api_save_query(query: SavedQueryIn):
    """Save a comparison query (public or private)."""
    query_id = str(uuid.uuid4())[:8]
    now = datetime.now(timezone.utc).isoformat()

    with get_db() as conn:
        conn.execute("""
            INSERT INTO saved_queries (id, title, description, config, is_public, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (query_id, query.title, query.description,
              json.dumps(query.config), 1 if query.is_public else 0, now))

    return SavedQueryOut(
        id=query_id, title=query.title, description=query.description,
        config=query.config, is_public=query.is_public, created_at=now,
    )


@app.get("/api/queries", response_model=list[SavedQueryOut])
def api_list_queries(limit: int = Query(default=20, le=100)):
    """List public saved queries."""
    with get_db() as conn:
        rows = conn.execute("""
            SELECT * FROM saved_queries WHERE is_public = 1
            ORDER BY likes DESC, created_at DESC LIMIT ?
        """, (limit,)).fetchall()
        results = []
        for r in rows:
            results.append(SavedQueryOut(
                id=r["id"], title=r["title"], description=r["description"],
                config=json.loads(r["config"]), is_public=bool(r["is_public"]),
                created_at=r["created_at"], likes=r["likes"],
            ))
        return results


@app.get("/api/queries/{query_id}", response_model=SavedQueryOut)
def api_get_query(query_id: str):
    """Get a saved query by ID."""
    with get_db() as conn:
        r = conn.execute("SELECT * FROM saved_queries WHERE id = ?", (query_id,)).fetchone()
        if not r:
            raise HTTPException(404, "Query not found")
        return SavedQueryOut(
            id=r["id"], title=r["title"], description=r["description"],
            config=json.loads(r["config"]), is_public=bool(r["is_public"]),
            created_at=r["created_at"], likes=r["likes"],
        )


@app.post("/api/queries/{query_id}/like")
def api_like_query(query_id: str):
    """Like a public query."""
    with get_db() as conn:
        conn.execute(
            "UPDATE saved_queries SET likes = likes + 1 WHERE id = ? AND is_public = 1",
            (query_id,)
        )
    return {"status": "ok"}


# ── Serve Frontend in Production ─────────────────────────────

FRONTEND_DIST = Path(__file__).parent.parent / "frontend" / "dist"
if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{path:path}")
    def serve_frontend(path: str):
        """Serve the built frontend for any non-API route."""
        file = FRONTEND_DIST / path
        if file.exists() and file.is_file():
            return FileResponse(file)
        return FileResponse(FRONTEND_DIST / "index.html")
