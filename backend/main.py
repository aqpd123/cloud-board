import os
import time

import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask, jsonify, request

app = Flask(__name__)

COLUMNS = "id, title, content, author, to_char(created_at, 'YYYY-MM-DD HH24:MI') AS created_at"


def get_conn():
    return psycopg2.connect(
        host=os.environ["DB_HOST"],
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        connect_timeout=5,
    )


def run(sql, params=(), fetch=None):
    conn = get_conn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, params)
            result = None
            if fetch == "all":
                result = cur.fetchall()
            elif fetch == "one":
                result = cur.fetchone()
        conn.commit()
        return result
    finally:
        conn.close()


def init_db():
    for _ in range(10):
        try:
            run(
                """CREATE TABLE IF NOT EXISTS posts (
                    id SERIAL PRIMARY KEY,
                    title VARCHAR(200) NOT NULL,
                    content TEXT NOT NULL,
                    author VARCHAR(50) NOT NULL DEFAULT '익명',
                    created_at TIMESTAMP NOT NULL DEFAULT NOW()
                )"""
            )
            return
        except Exception as e:
            print("DB 연결 재시도:", e, flush=True)
            time.sleep(3)


init_db()


def read_body():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    content = (data.get("content") or "").strip()
    author = (data.get("author") or "").strip() or "익명"
    return title, content, author


@app.get("/api/health")
def health():
    return jsonify(status="ok")


@app.get("/api/posts")
def list_posts():
    rows = run(f"SELECT {COLUMNS} FROM posts ORDER BY id DESC", fetch="all")
    return jsonify(rows)


@app.get("/api/posts/<int:post_id>")
def get_post(post_id):
    row = run(f"SELECT {COLUMNS} FROM posts WHERE id = %s", (post_id,), fetch="one")
    if row is None:
        return jsonify(error="게시글이 없습니다."), 404
    return jsonify(row)


@app.post("/api/posts")
def create_post():
    title, content, author = read_body()
    if not title or not content:
        return jsonify(error="제목과 내용을 입력하세요."), 400
    row = run(
        f"INSERT INTO posts (title, content, author) VALUES (%s, %s, %s) RETURNING {COLUMNS}",
        (title, content, author),
        fetch="one",
    )
    return jsonify(row), 201


@app.put("/api/posts/<int:post_id>")
def update_post(post_id):
    title, content, author = read_body()
    if not title or not content:
        return jsonify(error="제목과 내용을 입력하세요."), 400
    row = run(
        f"UPDATE posts SET title = %s, content = %s, author = %s WHERE id = %s RETURNING {COLUMNS}",
        (title, content, author, post_id),
        fetch="one",
    )
    if row is None:
        return jsonify(error="게시글이 없습니다."), 404
    return jsonify(row)


@app.delete("/api/posts/<int:post_id>")
def delete_post(post_id):
    row = run("DELETE FROM posts WHERE id = %s RETURNING id", (post_id,), fetch="one")
    if row is None:
        return jsonify(error="게시글이 없습니다."), 404
    return jsonify(deleted=post_id)
