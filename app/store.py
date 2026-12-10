import sqlite3, os, re, uuid
from . import config


def connect():
    os.makedirs(os.path.dirname(config.DATABASE_PATH) or '.', exist_ok=True)
    c = sqlite3.connect(config.DATABASE_PATH)
    c.row_factory = sqlite3.Row
    return c


def init_db():
    with connect() as c:
        c.execute('''CREATE TABLE IF NOT EXISTS accounts (
            id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE COLLATE NOCASE,
            password_hash TEXT NOT NULL, password_salt TEXT NOT NULL,
            email_verified INTEGER NOT NULL DEFAULT 0,
            token_version INTEGER NOT NULL DEFAULT 0,
            display_name TEXT NOT NULL DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )''')
        cols = {r["name"] for r in c.execute("PRAGMA table_info(accounts)").fetchall()}
        if "email_verified" not in cols:
            c.execute("ALTER TABLE accounts ADD COLUMN email_verified INTEGER NOT NULL DEFAULT 0")
        if "token_version" not in cols:
            c.execute("ALTER TABLE accounts ADD COLUMN token_version INTEGER NOT NULL DEFAULT 0")
        if "display_name" not in cols:
            c.execute("ALTER TABLE accounts ADD COLUMN display_name TEXT NOT NULL DEFAULT ''")
        c.execute('''CREATE TABLE IF NOT EXISTS email_verification_tokens (
            token_hash TEXT PRIMARY KEY, account_id TEXT NOT NULL, expires_at INTEGER NOT NULL,
            used_at INTEGER DEFAULT NULL
        )''')
        c.execute('''CREATE TABLE IF NOT EXISTS password_reset_tokens (
            token_hash TEXT PRIMARY KEY, account_id TEXT NOT NULL, expires_at INTEGER NOT NULL,
            used_at INTEGER DEFAULT NULL
        )''')
        c.execute('''CREATE TABLE IF NOT EXISTS auth_attempts (
            email TEXT PRIMARY KEY, attempts INTEGER NOT NULL DEFAULT 0,
            window_started INTEGER NOT NULL
        )''')
        c.execute('CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY, client TEXT, user TEXT, role TEXT, content TEXT)')
        c.execute('CREATE INDEX IF NOT EXISTS msg_idx ON messages(client,user,id)')
        c.execute('''CREATE TABLE IF NOT EXISTS app_api_keys (id TEXT PRIMARY KEY, account_id TEXT NOT NULL, name TEXT NOT NULL, key_hash TEXT NOT NULL UNIQUE, prefix TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP, revoked_at TEXT DEFAULT NULL)''')
        c.execute('CREATE INDEX IF NOT EXISTS app_api_keys_owner_idx ON app_api_keys(account_id,created_at)')
        c.execute('''CREATE TABLE IF NOT EXISTS app_chat_titles (account_id TEXT NOT NULL, chat_id TEXT NOT NULL, title TEXT NOT NULL, project_id TEXT DEFAULT NULL, updated_at TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(account_id,chat_id))''')
        chat_title_cols = {r["name"] for r in c.execute("PRAGMA table_info(app_chat_titles)").fetchall()}
        if "project_id" not in chat_title_cols:
            c.execute("ALTER TABLE app_chat_titles ADD COLUMN project_id TEXT DEFAULT NULL")
        c.execute('''CREATE TABLE IF NOT EXISTS app_files (
            id TEXT PRIMARY KEY, account_id TEXT NOT NULL, filename TEXT NOT NULL,
            mime_type TEXT DEFAULT '', extracted_text TEXT NOT NULL,
            project_id TEXT DEFAULT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )''')
        file_cols = {r["name"] for r in c.execute("PRAGMA table_info(app_files)").fetchall()}
        if "project_id" not in file_cols:
            c.execute("ALTER TABLE app_files ADD COLUMN project_id TEXT DEFAULT NULL")
        c.execute("CREATE INDEX IF NOT EXISTS app_files_project_idx ON app_files(account_id,project_id)")
        c.execute("CREATE INDEX IF NOT EXISTS app_chat_project_idx ON app_chat_titles(account_id,project_id)")
        c.execute('''CREATE TABLE IF NOT EXISTS app_projects (
            id TEXT PRIMARY KEY, account_id TEXT NOT NULL, name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )''')
        c.execute('CREATE INDEX IF NOT EXISTS app_projects_owner_idx ON app_projects(account_id,updated_at)')
        c.execute('CREATE INDEX IF NOT EXISTS app_files_owner_idx ON app_files(account_id,created_at)')
        c.execute('''CREATE TABLE IF NOT EXISTS shared_items (
            slug TEXT PRIMARY KEY, account_id TEXT NOT NULL, title TEXT NOT NULL,
            payload TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            revoked_at TEXT DEFAULT NULL
        )''')
        c.execute('CREATE INDEX IF NOT EXISTS shared_items_owner_idx ON shared_items(account_id,created_at)')
        c.execute('CREATE TABLE IF NOT EXISTS user_settings (client TEXT, user TEXT, key TEXT, value TEXT, PRIMARY KEY(client,user,key))')
        c.execute('''CREATE TABLE IF NOT EXISTS knowledge_documents (
            id TEXT PRIMARY KEY, title TEXT NOT NULL, source TEXT DEFAULT '',
            filename TEXT DEFAULT '', content_hash TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP, chunk_count INTEGER DEFAULT 0
        )''')
        c.execute('''CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5(
            chunk_text, doc_id UNINDEXED, title UNINDEXED, source UNINDEXED,
            tokenize='unicode61'
        )''')
        c.execute('''CREATE TABLE IF NOT EXISTS account_knowledge_documents (
            id TEXT PRIMARY KEY, account_id TEXT NOT NULL, title TEXT NOT NULL,
            source TEXT DEFAULT '', filename TEXT DEFAULT '', content_hash TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP, chunk_count INTEGER DEFAULT 0
        )''')
        c.execute('CREATE UNIQUE INDEX IF NOT EXISTS account_knowledge_hash_idx ON account_knowledge_documents(account_id,content_hash)')
        c.execute('CREATE INDEX IF NOT EXISTS account_knowledge_owner_idx ON account_knowledge_documents(account_id,created_at)')
        c.execute('''CREATE VIRTUAL TABLE IF NOT EXISTS account_knowledge_fts USING fts5(
            chunk_text, account_id UNINDEXED, doc_id UNINDEXED, title UNINDEXED, source UNINDEXED,
            tokenize='unicode61'
        )''')
        c.execute('''CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT, client TEXT NOT NULL, user TEXT NOT NULL,
            rating INTEGER NOT NULL, comment TEXT DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )''')
        c.execute('''CREATE TABLE IF NOT EXISTS learning_cycles (
            id INTEGER PRIMARY KEY AUTOINCREMENT, last_feedback_id INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL, detail TEXT DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )''')
        c.execute('''CREATE TABLE IF NOT EXISTS improvement_proposals (
            id TEXT PRIMARY KEY, proposal TEXT NOT NULL, rationale TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending', created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            approved_at TEXT DEFAULT NULL
        )''')


def history(client, user):
    with connect() as c:
        rows = c.execute('SELECT role,content FROM messages WHERE client=? AND user=? ORDER BY id DESC LIMIT ?', (client,user,config.MAX_HISTORY)).fetchall()
    return [{'role':r['role'],'content':r['content']} for r in reversed(rows)]


def list_app_chats(account_id, limit=50):
    with connect() as c:
        rows = c.execute("""SELECT client, MAX(id) AS last_id
                            FROM messages
                            WHERE user=? AND client LIKE 'max-app-%'
                            GROUP BY client ORDER BY last_id DESC LIMIT ?""",
                         (account_id, max(1, min(int(limit), 100)))).fetchall()
        result = []
        for row in rows:
            client = row["client"]
            chat_id = client.removeprefix("max-app-")
            first = c.execute("SELECT content FROM messages WHERE client=? AND user=? AND role='user' ORDER BY id LIMIT 1",
                              (client, account_id)).fetchone()
            last = c.execute("SELECT content FROM messages WHERE id=?", (row["last_id"],)).fetchone()
            title_row = c.execute("SELECT project_id FROM app_chat_titles WHERE account_id=? AND chat_id=?",
                                  (account_id, chat_id)).fetchone()
            result.append({"id": chat_id,
                           "title": ((first["content"] if first else "Новый чат") or "Новый чат")[:60],
                           "preview": ((last["content"] if last else "") or "")[:120],
                           "project_id": title_row["project_id"] if title_row else None,
                           "updated_id": row["last_id"]})
        return result


def save(client, user, role, content):
    with connect() as c:
        c.execute('INSERT INTO messages(client,user,role,content) VALUES(?,?,?,?)',(client,user,role,content))


def clear(client, user):
    with connect() as c:
        c.execute('DELETE FROM messages WHERE client=? AND user=?',(client,user))


def get_setting(client, user, key, default=None):
    with connect() as c:
        row = c.execute('SELECT value FROM user_settings WHERE client=? AND user=? AND key=?',(client,user,key)).fetchone()
    return row['value'] if row else default


def set_setting(client, user, key, value):
    with connect() as c:
        c.execute('INSERT INTO user_settings(client,user,key,value) VALUES(?,?,?,?) ON CONFLICT(client,user,key) DO UPDATE SET value=excluded.value',(client,user,key,str(value)))


def add_knowledge_document(title, text, source='', filename='', content_hash=''):
    from .knowledge import split_chunks
    chunks = split_chunks(text)
    if not chunks:
        raise ValueError('Document contains no indexable text')
    with connect() as c:
        if content_hash:
            existing = c.execute('SELECT id,title,source,filename,chunk_count FROM knowledge_documents WHERE content_hash=?',(content_hash,)).fetchone()
            if existing:
                return {'id':existing['id'],'title':existing['title'],'source':existing['source'],'filename':existing['filename'],'chunks':existing['chunk_count'],'duplicate':True}
        doc_id = str(uuid.uuid4())
        c.execute('INSERT INTO knowledge_documents(id,title,source,filename,content_hash,chunk_count) VALUES(?,?,?,?,?,?)',
                  (doc_id, title[:300], source[:2000], filename[:255], content_hash, len(chunks)))
        c.executemany('INSERT INTO knowledge_fts(chunk_text,doc_id,title,source) VALUES(?,?,?,?)',
                      [(part, doc_id, title[:300], source[:2000]) for part in chunks])
    return {'id':doc_id,'title':title[:300],'source':source,'filename':filename,'chunks':len(chunks),'duplicate':False}


def search_knowledge(query, limit=5):
    """Rank knowledge chunks with FTS5 and return source-aware excerpts."""
    terms = re.findall(r'[\w-]{2,}', str(query).lower(), flags=re.UNICODE)[:16]
    if not terms:
        return []
    match = ' OR '.join('"' + term.replace('"', '""') + '"' for term in terms)
    bounded_limit = max(1, min(int(limit), 10))
    with connect() as c:
        rows = c.execute('''SELECT doc_id,title,source,chunk_text,
                                   snippet(knowledge_fts,0,'[',']',' … ',32) AS excerpt,
                                   bm25(knowledge_fts) AS score
                            FROM knowledge_fts WHERE knowledge_fts MATCH ?
                            ORDER BY score LIMIT ?''', (match, bounded_limit)).fetchall()
    return [dict(r) for r in rows]


def knowledge_stats():
    with connect() as c:
        row = c.execute('''SELECT COUNT(*) AS documents,
                                  COALESCE(SUM(chunk_count),0) AS chunks
                           FROM knowledge_documents''').fetchone()
        fts = c.execute('SELECT COUNT(*) AS indexed_chunks FROM knowledge_fts').fetchone()
    return {"documents": int(row["documents"]), "chunks": int(row["chunks"]),
            "indexed_chunks": int(fts["indexed_chunks"])}


def list_knowledge_documents(limit=100):
    with connect() as c:
        rows = c.execute('SELECT id,title,source,filename,created_at,updated_at,chunk_count FROM knowledge_documents ORDER BY updated_at DESC LIMIT ?',
                         (max(1,min(int(limit),500)),)).fetchall()
    return [dict(r) for r in rows]


def delete_knowledge_document(doc_id):
    with connect() as c:
        c.execute('DELETE FROM knowledge_fts WHERE doc_id=?',(doc_id,))
        cur = c.execute('DELETE FROM knowledge_documents WHERE id=?',(doc_id,))
        return cur.rowcount > 0




def add_account_knowledge_document(account_id, title, text, source='', filename='', content_hash=''):
    """Add a private knowledge document belonging to one authenticated account."""
    from .knowledge import split_chunks
    chunks = split_chunks(text)
    if not chunks:
        raise ValueError("Document contains no indexable text")
    digest = content_hash or __import__("hashlib").sha256(text.encode("utf-8")).hexdigest()
    with connect() as c:
        existing = c.execute("SELECT id,title,source,filename,chunk_count FROM account_knowledge_documents WHERE account_id=? AND content_hash=?",
                              (account_id, digest)).fetchone()
        if existing:
            return {"id": existing["id"], "title": existing["title"], "source": existing["source"],
                    "filename": existing["filename"], "chunks": existing["chunk_count"], "duplicate": True}
        doc_id = str(uuid.uuid4())
        c.execute("INSERT INTO account_knowledge_documents(id,account_id,title,source,filename,content_hash,chunk_count) VALUES(?,?,?,?,?,?,?)",
                  (doc_id, account_id, title[:300], source[:2000], filename[:255], digest, len(chunks)))
        c.executemany("INSERT INTO account_knowledge_fts(chunk_text,account_id,doc_id,title,source) VALUES(?,?,?,?,?)",
                      [(part, account_id, doc_id, title[:300], source[:2000]) for part in chunks])
    return {"id": doc_id, "title": title[:300], "source": source, "filename": filename,
            "chunks": len(chunks), "duplicate": False}


def search_account_knowledge(account_id, query, limit=4):
    terms = re.findall(r'[\w-]{2,}', str(query).lower(), flags=re.UNICODE)[:16]
    if not terms:
        return []
    match = ' OR '.join('"' + term.replace('"', '""') + '"' for term in terms)
    with connect() as c:
        rows = c.execute('''SELECT doc_id,title,source,chunk_text,
                                   snippet(account_knowledge_fts,0,'[',']',' … ',32) AS excerpt,
                                   bm25(account_knowledge_fts) AS score
                            FROM account_knowledge_fts
                            WHERE account_knowledge_fts MATCH ? AND account_id=?
                            ORDER BY score LIMIT ?''',
                         (match, account_id, max(1, min(int(limit), 8)))).fetchall()
    return [dict(row) for row in rows]


def list_account_knowledge_documents(account_id, limit=100):
    with connect() as c:
        rows = c.execute("SELECT id,title,source,filename,created_at,chunk_count FROM account_knowledge_documents WHERE account_id=? ORDER BY created_at DESC LIMIT ?",
                         (account_id, max(1, min(int(limit), 200)))).fetchall()
    return [dict(row) for row in rows]


def account_knowledge_stats(account_id):
    with connect() as c:
        row = c.execute("SELECT COUNT(*) AS documents,COALESCE(SUM(chunk_count),0) AS chunks FROM account_knowledge_documents WHERE account_id=?",
                        (account_id,)).fetchone()
    return {"documents": int(row["documents"]), "chunks": int(row["chunks"])}


def delete_account_knowledge_document(account_id, doc_id):
    with connect() as c:
        row = c.execute("SELECT id FROM account_knowledge_documents WHERE account_id=? AND id=?",
                        (account_id, doc_id)).fetchone()
        if not row:
            return False
        c.execute("DELETE FROM account_knowledge_fts WHERE account_id=? AND doc_id=?", (account_id, doc_id))
        c.execute("DELETE FROM account_knowledge_documents WHERE account_id=? AND id=?", (account_id, doc_id))
        return True


def save_feedback(client, user, rating, comment=''):
    with connect() as c:
        cur = c.execute('INSERT INTO feedback(client,user,rating,comment) VALUES(?,?,?,?)',
                        (client[:100], user[:150], int(rating), comment[:2000]))
        return cur.lastrowid


def recent_feedback(limit=100):
    with connect() as c:
        rows = c.execute('SELECT id,client,user,rating,comment,created_at FROM feedback ORDER BY id DESC LIMIT ?',
                         (max(1, min(int(limit), 500)),)).fetchall()
    return [dict(r) for r in rows]


def create_improvement_proposal(proposal, rationale):
    proposal_id = str(uuid.uuid4())
    with connect() as c:
        c.execute('INSERT INTO improvement_proposals(id,proposal,rationale,status) VALUES(?,?,?,?)',
                  (proposal_id, proposal[:6000], rationale[:3000], 'pending'))
    return proposal_id


def list_improvement_proposals(limit=50):
    with connect() as c:
        rows = c.execute('SELECT id,proposal,rationale,status,created_at,approved_at FROM improvement_proposals ORDER BY created_at DESC LIMIT ?',
                         (max(1, min(int(limit), 100)),)).fetchall()
    return [dict(r) for r in rows]


def approve_improvement_proposal(proposal_id):
    with connect() as c:
        row = c.execute('SELECT proposal,status FROM improvement_proposals WHERE id=?', (proposal_id,)).fetchone()
        if not row or row['status'] != 'pending':
            return None
        c.execute('UPDATE improvement_proposals SET status=?,approved_at=CURRENT_TIMESTAMP WHERE id=?',
                  ('approved', proposal_id))
        c.execute('INSERT INTO user_settings(client,user,key,value) VALUES(?,?,?,?) '
                  'ON CONFLICT(client,user,key) DO UPDATE SET value=excluded.value',
                  ('global', 'system', 'system_prompt_override', row['proposal']))
        return row['proposal']



def latest_feedback_id():
    with connect() as c:
        row = c.execute('SELECT COALESCE(MAX(id),0) AS value FROM feedback').fetchone()
    return int(row['value'])


def last_learning_feedback_id():
    with connect() as c:
        row = c.execute('SELECT COALESCE(MAX(last_feedback_id),0) AS value FROM learning_cycles').fetchone()
    return int(row['value'])


def record_learning_cycle(last_id, status, detail=''):
    with connect() as c:
        c.execute('INSERT INTO learning_cycles(last_feedback_id,status,detail) VALUES(?,?,?)',
                  (int(last_id), status[:50], detail[:2000]))


def learning_cycle_history(limit=20):
    with connect() as c:
        rows = c.execute('SELECT status,detail,last_feedback_id,created_at FROM learning_cycles ORDER BY id DESC LIMIT ?',
                         (max(1,min(int(limit),100)),)).fetchall()
    return [dict(r) for r in rows]


def has_pending_improvement():
    with connect() as c:
        row = c.execute("SELECT 1 FROM improvement_proposals WHERE status='pending' LIMIT 1").fetchone()
    return bool(row)


def save_app_file(file_id, account_id, filename, mime_type, extracted_text):
    with connect() as c:
        c.execute("INSERT INTO app_files(id,account_id,filename,mime_type,extracted_text) VALUES(?,?,?,?,?)",
                  (file_id, account_id, filename[:255], mime_type[:150], extracted_text[:200000]))


def get_app_files(file_ids, account_id):
    if not file_ids:
        return []
    ids = list(dict.fromkeys(str(x) for x in file_ids))[:5]
    placeholders = ",".join("?" for _ in ids)
    with connect() as c:
        rows = c.execute(f"SELECT id,filename,mime_type,extracted_text FROM app_files WHERE account_id=? AND id IN ({placeholders})",
                         [account_id, *ids]).fetchall()
    return [dict(row) for row in rows]


def create_shared_item(slug, account_id, title, payload):
    with connect() as c:
        c.execute("INSERT INTO shared_items(slug,account_id,title,payload) VALUES(?,?,?,?)",
                  (slug, account_id, title[:180], payload))


def get_shared_item(slug):
    with connect() as c:
        row = c.execute("SELECT title,payload,created_at FROM shared_items WHERE slug=? AND revoked_at IS NULL",
                        (slug,)).fetchone()
    return dict(row) if row else None


def revoke_shared_item(slug, account_id):
    with connect() as c:
        cur = c.execute("UPDATE shared_items SET revoked_at=CURRENT_TIMESTAMP WHERE slug=? AND account_id=? AND revoked_at IS NULL",
                        (slug, account_id))
        return cur.rowcount > 0


def set_app_chat_title(account_id, chat_id, title):
    with connect() as c:
        c.execute("""INSERT INTO app_chat_titles(account_id,chat_id,title) VALUES(?,?,?) ON CONFLICT(account_id,chat_id) DO UPDATE SET title=excluded.title, updated_at=CURRENT_TIMESTAMP""", (account_id, chat_id, title[:100]))
    return title[:100]


def get_app_chat_title(account_id, chat_id, default="Новый чат"):
    with connect() as c:
        row = c.execute("SELECT title FROM app_chat_titles WHERE account_id=? AND chat_id=?", (account_id, chat_id)).fetchone()
    return row["title"] if row else default


def add_account_api_key(account_id, name, key_hash, prefix, key_id):
    with connect() as c:
        c.execute("INSERT INTO app_api_keys(id,account_id,name,key_hash,prefix) VALUES(?,?,?,?,?)", (key_id, account_id, name[:80], key_hash, prefix))


def list_account_api_keys(account_id):
    with connect() as c:
        rows = c.execute("SELECT id,name,prefix,created_at,revoked_at FROM app_api_keys WHERE account_id=? ORDER BY created_at DESC", (account_id,)).fetchall()
    return [dict(row) for row in rows]


def revoke_account_api_key(account_id, key_id):
    with connect() as c:
        cur = c.execute("UPDATE app_api_keys SET revoked_at=CURRENT_TIMESTAMP WHERE id=? AND account_id=? AND revoked_at IS NULL", (key_id, account_id))
        return cur.rowcount > 0


def is_account_api_key_valid(key_hash):
    with connect() as c:
        row = c.execute("SELECT 1 FROM app_api_keys WHERE key_hash=? AND revoked_at IS NULL", (key_hash,)).fetchone()
    return bool(row)



def list_account_projects(account_id: str):
    with connect() as c:
        rows = c.execute("SELECT id,name,description,created_at,updated_at FROM app_projects WHERE account_id=? ORDER BY updated_at DESC",
                         (account_id,)).fetchall()
    return [dict(row) for row in rows]


def create_account_project(account_id: str, name: str, description: str = ""):
    project_id = str(uuid.uuid4())
    with connect() as c:
        c.execute("INSERT INTO app_projects(id,account_id,name,description) VALUES(?,?,?,?)",
                  (project_id, account_id, name, description))
        row = c.execute("SELECT id,name,description,created_at,updated_at FROM app_projects WHERE id=? AND account_id=?",
                        (project_id, account_id)).fetchone()
    return dict(row)


def update_account_project(account_id: str, project_id: str, name: str, description: str = ""):
    with connect() as c:
        cur = c.execute("UPDATE app_projects SET name=?,description=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND account_id=?",
                        (name, description, project_id, account_id))
        if not cur.rowcount:
            return None
        row = c.execute("SELECT id,name,description,created_at,updated_at FROM app_projects WHERE id=? AND account_id=?",
                        (project_id, account_id)).fetchone()
    return dict(row)


def delete_account_project(account_id: str, project_id: str) -> bool:
    with connect() as c:
        c.execute("UPDATE app_chat_titles SET project_id=NULL WHERE account_id=? AND project_id=?", (account_id, project_id))
        c.execute("UPDATE app_files SET project_id=NULL WHERE account_id=? AND project_id=?", (account_id, project_id))
        cur = c.execute("DELETE FROM app_projects WHERE id=? AND account_id=?", (project_id, account_id))
    return bool(cur.rowcount)


def set_app_chat_project(account_id: str, chat_id: str, project_id: str | None):
    with connect() as c:
        exists = c.execute("SELECT 1 FROM messages WHERE client=? AND user=? LIMIT 1",
                           ("max-app-" + chat_id, account_id)).fetchone()
        if not exists:
            return None
        if project_id is not None:
            project = c.execute("SELECT 1 FROM app_projects WHERE id=? AND account_id=?",
                                (project_id, account_id)).fetchone()
            if not project:
                return None
        first = c.execute("SELECT content FROM messages WHERE client=? AND user=? AND role='user' ORDER BY id LIMIT 1",
                           ("max-app-" + chat_id, account_id)).fetchone()
        fallback_title = ((first["content"] if first else "Новый чат") or "Новый чат")[:60]
        c.execute("""INSERT INTO app_chat_titles(account_id,chat_id,title,project_id)
                     VALUES(?,?,?,?) ON CONFLICT(account_id,chat_id) DO UPDATE SET
                     project_id=excluded.project_id,updated_at=CURRENT_TIMESTAMP""",
                  (account_id, chat_id, fallback_title, project_id))
        row = c.execute("SELECT project_id FROM app_chat_titles WHERE account_id=? AND chat_id=?",
                        (account_id, chat_id)).fetchone()
    return row["project_id"]


def set_app_file_project(account_id: str, file_id: str, project_id: str | None):
    with connect() as c:
        if project_id is not None:
            project = c.execute("SELECT 1 FROM app_projects WHERE id=? AND account_id=?",
                                (project_id, account_id)).fetchone()
            if not project:
                return None
        cur = c.execute("UPDATE app_files SET project_id=? WHERE id=? AND account_id=?",
                        (project_id, file_id, account_id))
        if not cur.rowcount:
            return None
        row = c.execute("SELECT project_id FROM app_files WHERE id=? AND account_id=?",
                        (file_id, account_id)).fetchone()
    return row["project_id"]


def list_app_files(account_id: str):
    with connect() as c:
        rows = c.execute("SELECT id,filename,mime_type,LENGTH(extracted_text) AS characters,project_id,created_at FROM app_files WHERE account_id=? ORDER BY created_at DESC",
                         (account_id,)).fetchall()
    return [dict(row) for row in rows]


def delete_app_file(file_id: str, account_id: str) -> bool:
    with connect() as c:
        cur = c.execute("DELETE FROM app_files WHERE id=? AND account_id=?", (file_id, account_id))
    return bool(cur.rowcount)
