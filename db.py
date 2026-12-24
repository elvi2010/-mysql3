"""Подключение flaskr к MySQL вместо sqlite3.

Главные отличия от sqlite-версии:
  - драйвер PyMySQL вместо встроенного sqlite3;
  - плейсхолдер в запросах - %s, а не ?;
  - курсор сразу отдаёт словари (DictCursor) - аналог row_factory;
  - реквизиты базы берутся из переменных окружения, в коде пароля нет.

Сначала: pip install pymysql python-dotenv
"""
import os

import pymysql
import pymysql.cursors
from flask import current_app, g


def get_db():
    """Открывает соединение на время запроса и переиспользует его внутри него."""
    if "db" not in g:
        g.db = pymysql.connect(
            host=current_app.config["DB_HOST"],
            port=current_app.config["DB_PORT"],
            user=current_app.config["DB_USER"],
            password=current_app.config["DB_PASSWORD"],
            database=current_app.config["DB_NAME"],
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=True,
            charset="utf8mb4",
        )
    return g.db


def close_db(e=None):
    """Закрывает соединение в конце запроса."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_app(app):
    app.teardown_appcontext(close_db)


# Пример запроса - как он меняется при переезде:
#
#   было  (sqlite3):  db.execute("SELECT * FROM post WHERE id = ?", (post_id,))
#   стало (mysql):    db.cursor().execute("SELECT * FROM posts WHERE id = %s", (post_id,))
#
# Обратите внимание: таблица теперь posts (множественное число),
# а в MySQL нет встроенного rowcount у соединения - он у курсора.
