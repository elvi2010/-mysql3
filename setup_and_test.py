# -*- coding: utf-8 -*-
"""Поднимает базу flaskr в MySQL и проверяет её.

Что делает:
  1. создаёт базу, если её нет, и разворачивает схему из schema.sql;
  2. делает тестовый запрос к таблицам;
  3. проверяет, что повторный лайк отвергает сама база;
  4. проверяет, что удаление поста не оставляет мусора (CASCADE).

Запуск:  python setup_and_test.py
Данные подключения - из переменных окружения DB_* (файл .env).
"""
import os

import pymysql

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    print("Подсказка: pip install python-dotenv - тогда DB_* читаются из .env")


DB = {
    "host": os.environ.get("DB_HOST", "127.0.0.1"),
    "port": int(os.environ.get("DB_PORT", "3306")),
    "user": os.environ.get("DB_USER", "root"),
    "password": os.environ.get("DB_PASSWORD", ""),
    "database": os.environ.get("DB_NAME", "flaskr"),
    "charset": "utf8mb4",
    "autocommit": True,
}


def run_script(conn, path):
    """Выполняет SQL-файл по операторам."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    with conn.cursor() as cur:
        for stmt in filter(None, map(str.strip, text.split(";"))):
            cur.execute(stmt)


def main():
    print(f"Подключаюсь к {DB['host']}:{DB['port']} как {DB['user']} ...")
    server = {k: v for k, v in DB.items() if k != "database"}
    conn = pymysql.connect(**server)

    # 1. База и схема
    with conn.cursor() as cur:
        cur.execute(
            "CREATE DATABASE IF NOT EXISTS `{}` "
            "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci".format(DB["database"])
        )
    conn.select_db(DB["database"])
    run_script(conn, "schema.sql")
    print(f"[ok] база {DB['database']} создана, схема развёрнута")

    # 2. Тестовые данные
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO users (username, password) VALUES (%s, %s)",
            ("alice", "$2b$12$...hash..."),
        )
        alice = cur.lastrowid
        cur.execute(
            "INSERT INTO users (username, password) VALUES (%s, %s)",
            ("bob", "$2b$12$...hash..."),
        )
        bob = cur.lastrowid
        cur.execute(
            "INSERT INTO posts (author_id, title, body) VALUES (%s, %s, %s)",
            (alice, "Первый пост", "Переезжаем на MySQL!"),
        )
        post = cur.lastrowid
        for tag in ("mysql", "flask"):
            cur.execute("INSERT IGNORE INTO tags (name) VALUES (%s)", (tag,))
        cur.execute("SELECT id FROM tags WHERE name IN ('mysql', 'flask')")
        tag_ids = [row["id"] for row in cur.fetchall()]
        for t in tag_ids:
            cur.execute(
                "INSERT INTO post_tags (post_id, tag_id) VALUES (%s, %s)",
                (post, t),
            )
        cur.execute(
            "INSERT INTO likes (user_id, post_id) VALUES (%s, %s)", (bob, post)
        )

    # 3. Тестовый запрос: посты с автором, тегами и числом лайков
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT p.id, p.title, u.username AS author,
                   GROUP_CONCAT(t.name) AS tags,
                   COUNT(DISTINCT l.user_id) AS likes
            FROM posts p
            JOIN users u        ON u.id = p.author_id
            LEFT JOIN post_tags pt ON pt.post_id = p.id
            LEFT JOIN tags t       ON t.id = pt.tag_id
            LEFT JOIN likes l      ON l.post_id = p.id
            GROUP BY p.id, p.title, u.username
            ORDER BY p.created DESC
            """
        )
        rows = cur.fetchall()
        print("[ok] тестовый запрос:")
        for r in rows:
            print(f"     #{r['id']} {r['title']!r} - {r['author']}, "
                  f"теги: {r['tags']}, лайков: {r['likes']}")

    # 4. Повторный лайк должен упасть на стороне базы
    with conn.cursor() as cur:
        try:
            cur.execute(
                "INSERT INTO likes (user_id, post_id) VALUES (%s, %s)",
                (bob, post),
            )
            print("[FAIL] повторный лайк прошёл - UNIQUE не работает!")
        except pymysql.err.IntegrityError as e:
            print(f"[ok] повторный лайк отвергнут базой: {e.args[0]}")

    # 5. Удаление поста не оставляет мусора
    with conn.cursor() as cur:
        cur.execute("DELETE FROM posts WHERE id = %s", (post,))
        for table in ("likes", "post_tags"):
            cur.execute(f"SELECT COUNT(*) AS n FROM {table} WHERE post_id = %s", (post,))
            n = cur.fetchone()["n"]
            assert n == 0, f"в {table} остался мусор!"
        print("[ok] после DELETE FROM posts лайки и теги поста каскадом удалены")

    conn.close()
    print("Готово: база поднята, все проверки пройдены.")


if __name__ == "__main__":
    main()
