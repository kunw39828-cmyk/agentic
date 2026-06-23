PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS cities (
    code TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    province TEXT NOT NULL,
    city_tier TEXT DEFAULT '',
    is_popular INTEGER NOT NULL DEFAULT 1,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    aliases TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    display_name TEXT NOT NULL DEFAULT '',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);

CREATE TABLE IF NOT EXISTS pois (
    id TEXT PRIMARY KEY,
    city_code TEXT NOT NULL,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    lat REAL NOT NULL,
    lng REAL NOT NULL,
    ticket_price INTEGER NOT NULL DEFAULT 0,
    student_ticket INTEGER NOT NULL DEFAULT 0,
    duration_minutes INTEGER NOT NULL DEFAULT 60,
    open_time TEXT NOT NULL DEFAULT '09:00',
    close_time TEXT NOT NULL DEFAULT '18:00',
    closed_days TEXT NOT NULL DEFAULT '[]',
    photo_score INTEGER NOT NULL DEFAULT 5,
    stamina_cost INTEGER NOT NULL DEFAULT 3,
    description TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (city_code) REFERENCES cities(code)
);

CREATE INDEX IF NOT EXISTS idx_pois_city_code ON pois(city_code);
CREATE INDEX IF NOT EXISTS idx_pois_name ON pois(name);
CREATE INDEX IF NOT EXISTS idx_pois_category ON pois(category);

CREATE TABLE IF NOT EXISTS poi_tags (
    poi_id TEXT NOT NULL,
    tag TEXT NOT NULL,
    PRIMARY KEY (poi_id, tag),
    FOREIGN KEY (poi_id) REFERENCES pois(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_poi_tags_tag ON poi_tags(tag);

CREATE TABLE IF NOT EXISTS rag_documents (
    id TEXT PRIMARY KEY,
    source_type TEXT NOT NULL,
    source_id TEXT NOT NULL,
    city_code TEXT NOT NULL DEFAULT '',
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    metadata TEXT NOT NULL DEFAULT '{}',
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_rag_documents_source
ON rag_documents(source_type, source_id);

CREATE INDEX IF NOT EXISTS idx_rag_documents_city_code
ON rag_documents(city_code);

CREATE TABLE IF NOT EXISTS rag_chunks (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    city_code TEXT NOT NULL DEFAULT '',
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    searchable_text TEXT NOT NULL,
    metadata TEXT NOT NULL DEFAULT '{}',
    FOREIGN KEY (document_id) REFERENCES rag_documents(id) ON DELETE CASCADE
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_rag_chunks_doc_index
ON rag_chunks(document_id, chunk_index);

CREATE INDEX IF NOT EXISTS idx_rag_chunks_city_code
ON rag_chunks(city_code);

CREATE VIRTUAL TABLE IF NOT EXISTS rag_chunks_fts
USING fts5(
    chunk_id UNINDEXED,
    title,
    content,
    searchable_text,
    tokenize = 'unicode61'
);

CREATE TRIGGER IF NOT EXISTS rag_chunks_ai
AFTER INSERT ON rag_chunks
BEGIN
    INSERT INTO rag_chunks_fts (rowid, chunk_id, title, content, searchable_text)
    VALUES (new.rowid, new.id, new.title, new.content, new.searchable_text);
END;

CREATE TRIGGER IF NOT EXISTS rag_chunks_ad
AFTER DELETE ON rag_chunks
BEGIN
    INSERT INTO rag_chunks_fts(rag_chunks_fts, rowid, chunk_id, title, content, searchable_text)
    VALUES ('delete', old.rowid, old.id, old.title, old.content, old.searchable_text);
END;

CREATE TRIGGER IF NOT EXISTS rag_chunks_au
AFTER UPDATE ON rag_chunks
BEGIN
    INSERT INTO rag_chunks_fts(rag_chunks_fts, rowid, chunk_id, title, content, searchable_text)
    VALUES ('delete', old.rowid, old.id, old.title, old.content, old.searchable_text);
    INSERT INTO rag_chunks_fts (rowid, chunk_id, title, content, searchable_text)
    VALUES (new.rowid, new.id, new.title, new.content, new.searchable_text);
END;
