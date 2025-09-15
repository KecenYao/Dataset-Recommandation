import os, sys, json, time
from typing import List, Dict, Any
from dotenv import load_dotenv
import httpx

# Add the project root to Python path so we can import from app
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db import get_conn
from app.search import embed

load_dotenv()

HF_API = "https://huggingface.co/api/datasets?full=true&limit=200"  # 可调小点先试

def normalize(item: Dict[str, Any]) -> Dict[str, Any]:
    # 适配成我们的 schema；不同源可以写不同 normalizer
    ds_id = f"hf:{item.get('id')}"
    title = item.get("id","").replace("_"," ")
    card_data = item.get("cardData") or {}
    description = card_data.get("description") or item.get("description") or ""
    tags = item.get("tags") or []
    languages = card_data.get("language") or []
    if isinstance(languages, str):
        languages = [languages]
    license_ = card_data.get("license") or item.get("license") or None
    homepage_url = f"https://huggingface.co/datasets/{item.get('id')}"
    size_bytes = None  # HF 不一定提供；留空
    # 下载链接（示例：不实际下载，只存主页）
    download_urls = [homepage_url]
    
    return {
        "id": ds_id,
        "source": "hf",
        "title": title,
        "description": description,
        "tags": tags,
        "languages": languages,
        "license": license_,
        "homepage_url": homepage_url,
        "download_urls": download_urls,
        "size_bytes": size_bytes
    }

UPSERT_SQL = """
INSERT INTO datasets (id, source, title, description, tags, languages, license,
                      homepage_url, download_urls, size_bytes, embedding)
VALUES (%(id)s, %(source)s, %(title)s, %(description)s, %(tags)s, %(languages)s, %(license)s,
        %(homepage_url)s, %(download_urls)s, %(size_bytes)s, %(embedding)s)
ON CONFLICT (id) DO UPDATE
SET title=EXCLUDED.title,
    description=EXCLUDED.description,
    tags=EXCLUDED.tags,
    languages=EXCLUDED.languages,
    license=EXCLUDED.license,
    homepage_url=EXCLUDED.homepage_url,
    download_urls=EXCLUDED.download_urls,
    size_bytes=EXCLUDED.size_bytes,
    embedding=EXCLUDED.embedding;
"""

def main():
    print("Fetching from HF API ...")
    with httpx.Client(timeout=60.0) as client:
        resp = client.get(HF_API)
        resp.raise_for_status()
        data = resp.json()

    rows = []
    for it in data:
        doc = normalize(it)
        text_for_embed = (doc["title"] + "\n" + (doc["description"] or ""))[:8000]
        try:
            vec = embed(text_for_embed)
        except Exception as e:
            print("Embedding failed:", e)
            vec = None
        doc["embedding"] = vec
        rows.append(doc)

    print(f"Upserting {len(rows)} rows ...")
    with get_conn() as conn:
        with conn.cursor() as cur:
            for r in rows:
                cur.execute(UPSERT_SQL, r)
    
    # Update tsv column after inserting data
    print("Updating full-text search vectors...")
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE datasets SET tsv = 
                  setweight(to_tsvector('english', coalesce(title,'')), 'A') ||
                  setweight(to_tsvector('english', coalesce(description,'')), 'B') ||
                  setweight(to_tsvector('simple', array_to_string(tags,' ')), 'C')
                WHERE tsv IS NULL;
            """)
    
    print("Done.")

if __name__ == "__main__":
    main()
