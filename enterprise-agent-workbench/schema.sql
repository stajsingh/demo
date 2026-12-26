CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS knowledge (
  id text PRIMARY KEY,
  source text NOT NULL,
  text text NOT NULL,
  tenant text NOT NULL,
  roles text[] NOT NULL,
  embedding vector NOT NULL
);
-- Exact search is used for this small corpus. For ANN, select and enforce one
-- embedding dimension and evaluate recall after tenant and role filtering.
