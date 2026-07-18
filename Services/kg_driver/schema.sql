-- Run this once against your Postgres DB before anything else.
-- Requires pgvector extension for proper vector similarity (optional but recommended).

-- CREATE EXTENSION IF NOT EXISTS vector; -- commented out because pgvector not installed

CREATE TABLE IF NOT EXISTS cases (
    case_id TEXT PRIMARY KEY,
    equipment_type TEXT NOT NULL,
    failure_mode TEXT NOT NULL,
    description TEXT NOT NULL,
    resolution TEXT,
    embedding_vector FLOAT8[],   -- plain float array; swap to VECTOR(384) if pgvector is enabled
    timestamp TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_equipment_failure
    ON cases (equipment_type, failure_mode);

-- If pgvector is available, replace FLOAT8[] with VECTOR(384) to unlock fast
-- similarity search natively later. For now, plain arrays + Python cosine work fine.
