from pydantic import BaseModel
from typing import List
from app.models import Dataset

class SearchResponse(BaseModel):
    query: str
    combined_topk: List[Dataset]
    fts_topk: List[Dataset]
    vector_topk: List[Dataset]