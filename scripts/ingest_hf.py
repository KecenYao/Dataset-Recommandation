import os, sys
from typing import List, Dict, Any
from dotenv import load_dotenv
import httpx

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
load_dotenv()

from scripts.ingestor_base import BaseIngestor

HF_API = "https://huggingface.co/api/datasets?full=true&limit=200"


class HuggingFaceIngestor(BaseIngestor):
    def fetch(self) -> List[Dict[str, Any]]:
        with httpx.Client(timeout=60.0) as client:
            resp = client.get(HF_API)
            resp.raise_for_status()
            return resp.json()

    def normalize(self, item: Dict[str, Any]) -> Dict[str, Any]:
        ds_id = f"hf:{item.get('id')}"
        title = item.get("id", "").replace("_", " ")
        card_data = item.get("cardData") or {}
        description = card_data.get("description") or item.get("description") or ""
        tags = item.get("tags") or []
        languages = card_data.get("language") or []
        if isinstance(languages, str):
            languages = [languages]
        license_ = card_data.get("license") or item.get("license") or None
        homepage_url = f"https://huggingface.co/datasets/{item.get('id')}"
        return {
            "id": ds_id,
            "source": "hf",
            "title": title,
            "description": description,
            "tags": tags,
            "languages": languages,
            "license": license_,
            "homepage_url": homepage_url,
            "download_urls": [homepage_url],
            "size_bytes": None,
        }


if __name__ == "__main__":
    HuggingFaceIngestor().run()
