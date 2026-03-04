"""
Kaggle Datasets ingestor.

Requires env vars:
  KAGGLE_USERNAME  — your Kaggle username
  KAGGLE_KEY       — your Kaggle API key (from https://www.kaggle.com/settings/account)
"""
import os, sys
from typing import List, Dict, Any
from dotenv import load_dotenv
import httpx

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
load_dotenv()

from scripts.ingestor_base import BaseIngestor

KAGGLE_API = "https://www.kaggle.com/api/v1/datasets/list"
PAGE_SIZE = 20   # max items per Kaggle API page
MAX_PAGES = 5    # set higher to ingest more datasets


class KaggleIngestor(BaseIngestor):
    def __init__(self) -> None:
        username = os.getenv("KAGGLE_USERNAME")
        key = os.getenv("KAGGLE_KEY")
        if not username or not key:
            raise EnvironmentError(
                "KAGGLE_USERNAME and KAGGLE_KEY must be set in the environment."
            )
        self._auth = (username, key)

    def fetch(self) -> List[Dict[str, Any]]:
        records: List[Dict[str, Any]] = []
        with httpx.Client(timeout=30.0) as client:
            for page in range(1, MAX_PAGES + 1):
                resp = client.get(
                    KAGGLE_API,
                    auth=self._auth,
                    params={"page": page, "pageSize": PAGE_SIZE, "sortBy": "hottest"},
                )
                resp.raise_for_status()
                batch = resp.json()
                if not batch:
                    break
                records.extend(batch)
        return records

    def normalize(self, item: Dict[str, Any]) -> Dict[str, Any]:
        owner = item.get("ownerRef") or item.get("creatorName") or "unknown"
        slug = item.get("ref") or item.get("id") or "unknown"
        # ref is typically "owner/dataset-slug"
        ds_id = f"kaggle:{slug}"
        title = item.get("title") or slug
        description = item.get("subtitle") or item.get("description") or ""
        tags = [t.get("name", "") for t in (item.get("tags") or [])]
        license_ = item.get("licenseName") or None
        homepage_url = f"https://www.kaggle.com/datasets/{slug}"
        size_bytes = item.get("totalBytes") or None
        return {
            "id": ds_id,
            "source": "kaggle",
            "title": title,
            "description": description,
            "tags": tags,
            "languages": [],
            "license": license_,
            "homepage_url": homepage_url,
            "download_urls": [homepage_url],
            "size_bytes": size_bytes,
        }


if __name__ == "__main__":
    KaggleIngestor().run()
