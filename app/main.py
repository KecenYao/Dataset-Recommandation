import os
from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional
from app.search import search_fts, search_vector, hybrid_search
from app.schemas import SearchResponse
from app.models import Dataset
from app.db import get_conn

app = FastAPI(title="Dataset Recommender (Local MVP)")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],  # Frontend URLs
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)

@app.get("/health")
def health():
    return {"ok": True}

@app.get("/datasets/{ds_id}", response_model=Dataset)
def get_dataset(ds_id: str):
    sql = "SELECT * FROM datasets WHERE id = %s"
    with get_conn() as conn:
        row = conn.execute(sql, (ds_id,)).fetchone()
    if not row:
        return JSONResponse(status_code=404, content={"error": "not found"})
    return Dataset(**row)

@app.get("/search", response_model=SearchResponse)
def search(q: str = Query(..., min_length=1),
           k: int = 20,
           mode: str = Query("hybrid", enum=["fts","vector","hybrid"]),
           alpha: float = 0.5,
           source: Optional[str] = Query(None, description="Filter by source, e.g. 'hf', 'kaggle', 'openml'")):
    if mode == "fts":
        fts = search_fts(q, k, source)
        return SearchResponse(query=q, combined_topk=fts, fts_topk=fts, vector_topk=[])
    elif mode == "vector":
        vec = search_vector(q, k, source)
        return SearchResponse(query=q, combined_topk=vec, fts_topk=[], vector_topk=vec)
    else:
        combined = hybrid_search(q, k, k, alpha, source)
        fts = search_fts(q, k, source)
        vec = search_vector(q, k, source)
        return SearchResponse(query=q, combined_topk=combined, fts_topk=fts, vector_topk=vec)
