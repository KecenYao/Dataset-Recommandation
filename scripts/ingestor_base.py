"""
Shared base class and utilities for all dataset source ingestors.
"""
import os, sys
from abc import ABC, abstractmethod
from typing import List, Dict, Any

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db import get_conn
from app.search import embed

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

UPDATE_TSV_SQL = """
UPDATE datasets SET tsv =
  setweight(to_tsvector('english', coalesce(title,'')), 'A') ||
  setweight(to_tsvector('english', coalesce(description,'')), 'B') ||
  setweight(to_tsvector('simple', array_to_string(tags,' ')), 'C')
WHERE tsv IS NULL;
"""


def upsert(rows: List[Dict[str, Any]]) -> None:
    """Upsert a list of normalized dataset dicts and refresh TSV vectors."""
    print(f"Upserting {len(rows)} rows ...")
    with get_conn() as conn:
        with conn.cursor() as cur:
            for r in rows:
                cur.execute(UPSERT_SQL, r)
    print("Updating full-text search vectors ...")
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(UPDATE_TSV_SQL)
    print("Done.")


class BaseIngestor(ABC):
    """Abstract base for a dataset source ingestor."""

    @abstractmethod
    def fetch(self) -> List[Dict[str, Any]]:
        """Fetch raw records from the source API."""

    @abstractmethod
    def normalize(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        """Map a raw record to the unified dataset schema."""

    def run(self) -> None:
        print(f"Fetching from {self.__class__.__name__} ...")
        raw_records = self.fetch()
        rows = []
        for item in raw_records:
            doc = self.normalize(item)
            text = (doc["title"] + "\n" + (doc["description"] or ""))[:8000]
            try:
                doc["embedding"] = embed(text)
            except Exception as e:
                print(f"Embedding failed for {doc.get('id')}: {e}")
                doc["embedding"] = None
            rows.append(doc)
        upsert(rows)
