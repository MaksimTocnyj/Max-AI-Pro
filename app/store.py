import sqlite3, os
from . import config

def connect():
    os.makedirs(os.path.dirname(config.DATABASE_PATH) or '.',exist_ok=True)
    return sqlite3.connect(config.DATABASE_PATH)

def init_db():
    with connect() as c:
        c.execute('CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY, client TEXT, user TEXT, role TEXT, content TEXT)')
        c.execute('CREATE INDEX IF NOT EXISTS msg_idx ON messages(client,user,id)')
        c.execute('CREATE TABLE IF NOT EXISTS user_settings (client TEXT, user TEXT, key TEXT, value TEXT, PRIMARY KEY(client,user,key))')

def history(client,user):
    with connect() as c:
        rows=c.execute('SELECT role,content FROM messages WHERE client=? AND user=? ORDER BY id DESC LIMIT ?', (client,user,config.MAX_HISTORY)).fetchall()
    return [{'role':r,'content':t} for r,t in reversed(rows)]

def save(client,user,role,content):
    with connect() as c: c.execute('INSERT INTO messages(client,user,role,content) VALUES(?,?,?,?)',(client,user,role,content))

def clear(client,user):
    with connect() as c: c.execute('DELETE FROM messages WHERE client=? AND user=?',(client,user))

def get_setting(client,user,key,default=None):
    with connect() as c:
        row=c.execute('SELECT value FROM user_settings WHERE client=? AND user=? AND key=?',(client,user,key)).fetchone()
    return row[0] if row else default

def set_setting(client,user,key,value):
    with connect() as c:
        c.execute('INSERT INTO user_settings(client,user,key,value) VALUES(?,?,?,?) ON CONFLICT(client,user,key) DO UPDATE SET value=excluded.value',(client,user,key,str(value)))
