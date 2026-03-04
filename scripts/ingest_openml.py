"""
OpenML Datasets ingestor.

No API key required. Uses the public OpenML REST API.
"""
import os, sys
from typing import List, Dict, Any
from dotenv import load_dotenv
import httpx

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
load_dotenv()

from scripts.ingestor_base import BaseIngestor

OPENML_API = "https://www.openml.org/api/v1/json/data/list"
OPENML_BASE = "https://www.openml.org/d"
MAX_RESULTS = 200  # adjust as needed; OpenML returns up to 10 000


class OpenMLIngestor(BaseIngestor):
    def fetch(self) -> List[Dict[str, Any]]:
        with httpx.Client(timeout=60.0) as client:
            resp = client.get(
                OPENML_API,
                params={"limit": MAX_RESULTS, "offset": 0},
                headers={"Accept": "application/json"},
            )
            resp.raise_for_status()
            payload = resp.json()
        # OpenML wraps results under data.dataset
        datasets = payload.get("data", {}).get("dataset", [])
        return datasets

    def normalize(self, item: Dict[str, Any]) -> Dict[str, Any]:
        did = item.get("did") or item.get("id")
        ds_id = f"openml:{did}"
        title = item.get("name") or str(did)
        description = item.get("description") or ""
        # tags can be a list of dicts {"tag": "..."} or plain strings
        raw_tags = item.get("tag") or []
        if isinstance(raw_tags, list):
            tags = [t["tag"] if isinstance(t, dict) else str(t) for t in raw_tags]
        else:
            tags = [str(raw_tags)]
        homepage_url = f"{OPENML_BASE}/{did}"
        file_id = item.get("file_id")
        download_urls = [
            f"https://api.openml.org/data/v1/download/{file_id}"
        ] if file_id else [homepage_url]
        return {
            "id": ds_id,
            "source": "openml",
            "title": title,
            "description": description,
            "tags": tags,
            "languages": [],
            "license": None,
            "homepage_url": homepage_url,
            "download_urls": download_urls,
            "size_bytes": None,
        }


if __name__ == "__main__":
    OpenMLIngestor().run()
