"""Безопасность входа и чеки (17.12.2026).
1. Отдельный ключ приложения (users.app_token, «app_…»): API мини-приложения по Bearer принимает только его.
   Ключ автозаписи (users.token — в шорткате/макросе) больше не открывает данные, им можно только присылать пуши.
   /api/ingest принимает оба ключа (старый APK шлёт пуши ключом входа). /rotate в боте меняет оба.
2. /api/app/login: не больше 8 попыток за 10 минут с одного адреса (адрес берётся из X-Real-IP от nginx).
3. Чеки: одинаковые позиции одного чека больше не считаются дублями друг друга.
Запуск: python3 патч.py [папка]  — с папкой ничего не копирует (проверка на копии)."""
import re, shutil, sys, time
from pathlib import Path
TEST = len(sys.argv) > 1
R = Path(sys.argv[1]) if TEST else Path("/opt/tiyin/tiyin-bot")
P = {k: R / v for k, v in dict(db="tiyin/db.py", srv="tiyin/server.py", bot="tiyin/bot.py").items()}
T = {k: p.read_text() for k, p in P.items()}
assert "user_by_app_token" not in T["db"], "уже применено"


def sub1(key, pat, repl, name):
    s2, n = re.subn(pat, repl, T[key], count=1, flags=re.M)
    assert n == 1, "не найдено: " + name
    T[key] = s2


# ---------- db.py ----------
sub1("db", r'^(\s*)self\.conn\.executescript\(SCHEMA\)\n', lambda m: m.group(0) + (lambda i: (
    f'{i}try:\n{i}    self.conn.execute("ALTER TABLE users ADD COLUMN app_token TEXT")\n'
    f'{i}except sqlite3.OperationalError:\n{i}    pass\n'
    f'{i}self.conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS users_app_token ON users(app_token)")\n'))(m.group(1)),
     "schema")
sub1("db", r'^(\s*)def rotate_token\(self, tg_id\):\n', lambda m: (lambda i: (
    f'{i}def app_token(self, tg_id):\n'
    f'{i}    """Ключ входа в приложение. Отдельный от ключа автозаписи (token)."""\n'
    f'{i}    row = self.one("SELECT app_token FROM users WHERE tg_id=?", (tg_id,))\n'
    f'{i}    return row["app_token"] if row and row["app_token"] else self.rotate_app_token(tg_id)\n\n'
    f'{i}def rotate_app_token(self, tg_id):\n'
    f'{i}    token = "app_" + secrets.token_urlsafe(32)\n'
    f'{i}    self.x("UPDATE users SET app_token=? WHERE tg_id=?", (token, tg_id))\n'
    f'{i}    return token\n\n'
    f'{i}def user_by_app_token(self, token):\n'
    f'{i}    if not token or not token.startswith("app_"):\n'
    f'{i}        return None\n'
    f'{i}    return self.one("SELECT * FROM users WHERE app_token=?", (token,))\n\n'))(m.group(1)) + m.group(0),
     "rotate_token")

# ---------- server.py ----------
sub1("srv", r'^(\s*)u = db\.user_by_token\(auth\[7:\]\.strip\(\)\)\n',
     lambda m: f'{m.group(1)}u = db.user_by_app_token(auth[7:].strip())\n', "_user bearer")
sub1("srv", r'^(\s*)user = db\.user_by_token\(token\)\n',
     lambda m: f'{m.group(1)}user = db.user_by_token(token) or db.user_by_app_token(token)\n', "_ingest")
sub1("srv", r'if not app\.rate_ok\("login:" \+ self\.client_address\[0\]\):', lambda m: 'if not _login_ok(self):', "login rate")
sub1("srv", r'self\._json\(200, \{"ok": True, "token": user\["token"\], "name": user\["name"\] or ""\}\)',
     lambda m: 'self._json(200, {"ok": True, "token": db.app_token(user["tg_id"]), "name": user["name"] or ""})', "login token")
# чеки: одинаковые позиции одного чека
sub1("srv", r'^(\s*)added = skipped = 0\n', lambda m: m.group(0) + f'{m.group(1)}new_ids = []\n', "receipt ids")
sub1("srv", r'if db\.one\("SELECT 1 FROM tx WHERE user_id=\? AND amount_minor=\? AND kind=\? AND abs\(ts-\?\)<=120 LIMIT 1",\n\s*\(user\["tg_id"\], amount, kind, ts\)\):',
     lambda m: 'if [r for r in db.q("SELECT id FROM tx WHERE user_id=? AND amount_minor=? AND kind=? AND abs(ts-?)<=120",\n'
               '                            (user["tg_id"], amount, kind, ts)) if r["id"] not in new_ids]:', "receipt dup")
sub1("srv", r'^(\s*)added \+= 1\n', lambda m: m.group(0) + f'{m.group(1)}new_ids.append(res["tx"]["id"])\n', "receipt added")
T["srv"] = T["srv"].rstrip("\n") + '''


# --- вход по коду: не больше 8 попыток за 10 минут с одного адреса ---
import threading as _th
_LOGIN_HITS, _LOGIN_LOCK = {}, _th.Lock()


def _client_ip(h):
    ip = h.client_address[0]
    if ip in ("127.0.0.1", "::1"):  # запрос пришёл через nginx: настоящий адрес в X-Real-IP
        ip = (h.headers.get("X-Real-IP") or ip).strip()
    return ip


def _login_ok(h, limit=8, window=600):
    now, ip = time.time(), _client_ip(h)
    with _LOGIN_LOCK:
        for k in [k for k, v in _LOGIN_HITS.items() if not v or now - v[-1] > window]:
            _LOGIN_HITS.pop(k, None)
        hits = [t for t in _LOGIN_HITS.get(ip, []) if now - t < window]
        ok = len(hits) < limit
        if ok:
            hits.append(now)
        _LOGIN_HITS[ip] = hits
        return ok
'''

# ---------- bot.py: /rotate меняет и ключ приложения ----------
sub1("bot", r'^(\s*)db\.rotate_token\(user\["tg_id"\]\)\n',
     lambda m: m.group(0) + f'{m.group(1)}db.rotate_app_token(user["tg_id"])\n', "bot rotate")

if not TEST:
    bak = Path("/opt/tiyin") / ("backup-sec-" + time.strftime("%Y%m%d-%H%M%S"))
    bak.mkdir()
    for p in P.values():
        shutil.copy2(p, bak / p.name)
    print("копия:", bak)
    print("откат: cp -a %s/*.py %s/tiyin/ && systemctl restart tiyin" % (bak, R))
for k, p in P.items():
    p.write_text(T[k])
print("PATCH OK")
