"""Проверка патча безопасности на копии кода: python3 тест.py /tmp/tt (в папке — пропатченный tiyin/)."""
import sys, types
sys.path.insert(0, sys.argv[1])
from tiyin.db import DB
from tiyin import server

db = DB(":memory:")
u = db.ensure_user(111, "T", "KGS", 360)
ingest = u["token"]
app = db.app_token(111)
assert app.startswith("app_") and app == db.app_token(111), "ключ приложения должен быть постоянным"
assert db.user_by_app_token(app)["tg_id"] == 111
assert db.user_by_app_token(ingest) is None, "ключ автозаписи не должен открывать приложение"
assert db.user_by_token(app) is None
new = db.rotate_app_token(111)
assert new != app and db.user_by_app_token(app) is None and db.user_by_app_token(new)["tg_id"] == 111
DB(":memory:")  # повторная инициализация схемы не падает


class H:  # заглушка запроса
    def __init__(self, ip, real=None):
        self.client_address = (ip, 1)
        self.headers = {"X-Real-IP": real} if real else {}


a = [server._login_ok(H("127.0.0.1", "1.2.3.4")) for _ in range(10)]
assert a == [True] * 8 + [False] * 2, a
assert server._login_ok(H("127.0.0.1", "5.6.7.8")), "другой адрес не должен блокироваться"
assert server._client_ip(H("9.9.9.9", "1.1.1.1")) == "9.9.9.9", "X-Real-IP верим только от nginx"
src = open(sys.argv[1] + "/tiyin/server.py").read()
assert "db.user_by_app_token(auth[7:].strip())" in src and "new_ids.append" in src and 'rate_ok("login:"' not in src
print("TEST OK")
