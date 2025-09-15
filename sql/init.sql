CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- 维度按 .env 的 EMBED_DIM 设；Postgres 需要固定值，这里先按 1536
-- 如改用 text-embedding-3-large，请手动改为 3072 并重建表
DROP TABLE IF EXISTS datasets CASCADE;
CREATE TABLE datasets (
  id TEXT PRIMARY KEY,             -- 全局唯一ID（source:id），如 "hf:ag_news"
  source TEXT NOT NULL,            -- 来源，例如 'hf'
  title TEXT NOT NULL,
  description TEXT,
  tags TEXT[],
  languages TEXT[],
  license TEXT,
  homepage_url TEXT,
  download_urls TEXT[],
  size_bytes BIGINT,
  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now(),
  -- 全文索引（标题/描述/标签）
  tsv tsvector GENERATED ALWAYS AS (
    setweight(to_tsvector('english', coalesce(title,'')), 'A') ||
    setweight(to_tsvector('english', coalesce(description,'')), 'B') ||
    setweight(to_tsvector('simple', array_to_string(tags,' ')), 'C')
  ) STORED,
  -- 向量嵌入（OpenAI text-embedding-3-small 维度 1536）
  embedding vector(1536)
);

CREATE INDEX IF NOT EXISTS idx_datasets_tsv ON datasets USING GIN (tsv);
-- pgvector 的 ivfflat 需要 ANALYZE 后效果更好；lists 可按规模调整
CREATE INDEX IF NOT EXISTS idx_datasets_embedding
  ON datasets USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

-- updated_at 自动更新
CREATE OR REPLACE FUNCTION set_updated_at() RETURNS TRIGGER AS $$
BEGIN NEW.updated_at = now(); RETURN NEW; END; $$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS trg_set_updated_at ON datasets;
CREATE TRIGGER trg_set_updated_at BEFORE UPDATE ON datasets
FOR EACH ROW EXECUTE FUNCTION set_updated_at();