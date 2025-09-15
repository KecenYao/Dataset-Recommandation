from pydantic import BaseModel, Field
from typing import List, Optional

class Dataset(BaseModel):
    id: str
    source: str
    title: str
    description: Optional[str] = None
    tags: List[str] = []
    languages: List[str] = []
    license: Optional[str] = None
    homepage_url: Optional[str] = None
    download_urls: List[str] = []
    size_bytes: Optional[int] = None
    score: Optional[float] = Field(default=None, description="combined score (search)")