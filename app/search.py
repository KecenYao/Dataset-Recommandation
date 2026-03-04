import os
import math
from typing import List, Tuple
from dotenv import load_dotenv
from app.models import Dataset
from app.db import get_conn
from openai import OpenAI

load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
EMBED_DIM = int(os.getenv("EMBED_DIM", "1536"))
client = OpenAI(api_key=OPENAI_API_KEY)

def embed(text: str) -> List[float]:
    """
    使用 OpenAI text-embedding-3-small 生成向量；如需更强可切到 -3-large（记得改表维度）
    """
    resp = client.embeddings.create(
        model="text-embedding-3-small",
        input=text[:8000]  # 保守截断
    )
    v = resp.data[0].embedding
    assert len(v) == EMBED_DIM, f"Embedding dim mismatch: {len(v)} != {EMBED_DIM}"
    return v

def search_fts(query: str, k: int = 20, source: str = None) -> List[Dataset]:
    source_filter = "AND source = %s" if source else ""
    sql = f"""
    SELECT id, source, title, description, tags, languages, license,
           homepage_url, download_urls, size_bytes,
           ts_rank(tsv, plainto_tsquery('english', %s)) AS score
    FROM datasets
    WHERE tsv @@ plainto_tsquery('english', %s)
    {source_filter}
    ORDER BY score DESC
    LIMIT %s;
    """
    params = (query, query, source, k) if source else (query, query, k)
    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [Dataset(**{**r, "score": float(r["score"])}) for r in rows]

def search_vector(query: str, k: int = 20, source: str = None) -> List[Dataset]:
    v = embed(query)
    source_filter = "AND source = %s" if source else ""
    sql = f"""
    SELECT id, source, title, description, tags, languages, license,
           homepage_url, download_urls, size_bytes,
           1 - (embedding <=> %s::vector) AS score
    FROM datasets
    WHERE embedding IS NOT NULL
    {source_filter}
    ORDER BY embedding <=> %s::vector
    LIMIT %s;
    """
    params = (v, source, v, k) if source else (v, v, k)
    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [Dataset(**{**r, "score": float(r["score"])}) for r in rows]

def _min_max(scores: List[float]) -> List[float]:
    if not scores:
        return scores
    mn, mx = min(scores), max(scores)
    if math.isclose(mx, mn):
        return [0.5 for _ in scores]
    return [(s - mn) / (mx - mn) for s in scores]

def hybrid_search(query: str, k_fts: int = 20, k_vec: int = 20, alpha: float = 0.5, source: str = None) -> List[Dataset]:
    """
    简单融合：归一化后 alpha*fts + (1-alpha)*vector
    """
    fts = search_fts(query, k_fts, source)
    vec = search_vector(query, k_vec, source)
    # 合并去重
    by_id = {}
    for rank, d in enumerate(fts):
        by_id.setdefault(d.id, {"fts": d.score, "vec": None, "obj": d})
    for rank, d in enumerate(vec):
        if d.id in by_id:
            by_id[d.id]["vec"] = d.score
        else:
            by_id[d.id] = {"fts": None, "vec": d.score, "obj": d}
    # 归一化
    fts_scores = [v["fts"] for v in by_id.values() if v["fts"] is not None]
    vec_scores = [v["vec"] for v in by_id.values() if v["vec"] is not None]
    f_norm_map, v_norm_map = {}, {}
    f_norm = _min_max(fts_scores)
    v_norm = _min_max(vec_scores)
    # 映射回 id
    fi = vi = 0
    for _id, v in by_id.items():
        if v["fts"] is not None:
            f_norm_map[_id] = f_norm[fi]; fi += 1
        if v["vec"] is not None:
            v_norm_map[_id] = v_norm[vi]; vi += 1
    # 融合得分
    results: List[Tuple[str, float, Dataset]] = []
    for _id, v in by_id.items():
        f_s = f_norm_map.get(_id, 0.0)
        v_s = v_norm_map.get(_id, 0.0)
        combined = alpha * f_s + (1 - alpha) * v_s
        obj = v["obj"]
        obj.score = combined
        results.append((_id, combined, obj))
    results.sort(key=lambda x: x[1], reverse=True)
    return [r[2] for r in results[: max(k_fts, k_vec)]]