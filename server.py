#!/usr/bin/env python3
"""
HavitChan — общий сервер имиджборда на Python + SQLite (без внешних зависимостей).
Запуск: python3 server.py
По умолчанию слушает 0.0.0.0:8080 (или порт из переменной окружения PORT).
"""
import json
import os
import sqlite3
import time
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

PORT = int(os.environ.get("PORT", "8080"))
DB_PATH = os.environ.get("DB_PATH", os.path.join(os.path.dirname(os.path.abspath(__file__)), "board.db"))
STATIC_DIR = os.path.dirname(os.path.abspath(__file__))

DAYS_RU = ["Пнд", "Втр", "Срд", "Чтв", "Птн", "Сбт", "Вск"]


def format_timestamp() -> str:
    now = datetime.now()
    yr = str(now.year)[-2:]
    return f"{now.day:02d}/{now.month:02d}/{yr}({DAYS_RU[now.weekday()]}){now.hour:02d}:{now.minute:02d}:{now.second:02d}"


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS threads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            board TEXT NOT NULL,
            name TEXT NOT NULL,
            trip TEXT DEFAULT '',
            email TEXT DEFAULT '',
            subject TEXT DEFAULT '',
            message TEXT NOT NULL,
            sticker TEXT DEFAULT '',
            image TEXT,
            image_name TEXT,
            timestamp TEXT NOT NULL,
            bumped_at INTEGER NOT NULL
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS replies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            thread_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            trip TEXT DEFAULT '',
            email TEXT DEFAULT '',
            message TEXT NOT NULL,
            sticker TEXT DEFAULT '',
            image TEXT,
            image_name TEXT,
            timestamp TEXT NOT NULL,
            FOREIGN KEY (thread_id) REFERENCES threads(id) ON DELETE CASCADE
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
        """
    )
    cur.execute("INSERT OR IGNORE INTO meta (key, value) VALUES ('hits', '492')")

    count = cur.execute("SELECT COUNT(*) FROM threads").fetchone()[0]
    if count == 0:
        seed_demo(conn)
    conn.commit()
    conn.close()


def seed_demo(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    ts = format_timestamp()
    cur.execute(
        """
        INSERT INTO threads (board, name, trip, email, subject, message, sticker, timestamp, bumped_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "b",
            "Аноним",
            "!98old",
            "",
            "Добро пожаловать в 1998 год, анон!",
            ">быть мной\n>наконец-то подключился по модему 56k\n>мама не берёт трубку\n>листаю общую имиджборду в Netscape\n\nТеперь эта стена общая — любой, кто откроет ссылку, увидит твой пост и сможет ответить!",
            "pc",
            ts,
            int(time.time() * 1000) + 3,
        ),
    )
    t1 = cur.lastrowid
    cur.execute(
        """
        INSERT INTO replies (thread_id, name, trip, email, message, sticker, timestamp)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            t1,
            "Вебмастер",
            "!sysop",
            "sage",
            f">>{t1}\nБорда подключена к SQLite. Пишите, кидайте стикеры и картинки, используйте sage чтобы не бампать тред.",
            "dialup",
            ts,
        ),
    )
    cur.execute(
        """
        INSERT INTO threads (board, name, trip, email, subject, message, sticker, timestamp, bumped_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "retro",
            "Аноним",
            "",
            "",
            "Лучший носитель информации",
            "Дискета 3.5 дюйма на 1.44 МБ — вершина инженерной мысли. Щелчок затвора до сих пор успокаивает нервы.",
            "floppy",
            ts,
            int(time.time() * 1000) + 2,
        ),
    )
    cur.execute(
        """
        INSERT INTO threads (board, name, trip, email, subject, message, sticker, timestamp, bumped_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "music",
            "DJ_Winamp",
            "!llama",
            "",
            "Что у вас сейчас играет в Winamp?",
            ">включаешь классический скин\n>выкручиваешь эквалайзер буквой V\n>идёшь пить чай с бутербродом\n\nКидайте треки, которые ассоциируются с поздними 90-ми!",
            "cassette",
            ts,
            int(time.time() * 1000) + 1,
        ),
    )
    conn.commit()


def load_board_payload(bump_hit: bool = False) -> dict:
    conn = get_db()
    cur = conn.cursor()
    if bump_hit:
        row = cur.execute("SELECT value FROM meta WHERE key = 'hits'").fetchone()
        hits = (int(row["value"]) if row else 492) + 1
        cur.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('hits', ?)", (str(hits),))
        conn.commit()
    else:
        row = cur.execute("SELECT value FROM meta WHERE key = 'hits'").fetchone()
        hits = int(row["value"]) if row else 492

    threads = []
    for t in cur.execute("SELECT * FROM threads ORDER BY bumped_at DESC, id DESC").fetchall():
        replies = [
            {
                "id": r["id"],
                "name": r["name"],
                "trip": r["trip"],
                "email": r["email"],
                "message": r["message"],
                "sticker": r["sticker"],
                "image": r["image"],
                "imageName": r["image_name"],
                "timestamp": r["timestamp"],
            }
            for r in cur.execute(
                "SELECT * FROM replies WHERE thread_id = ? ORDER BY id ASC", (t["id"],)
            ).fetchall()
        ]
        threads.append(
            {
                "id": t["id"],
                "board": t["board"],
                "name": t["name"],
                "trip": t["trip"],
                "email": t["email"],
                "subject": t["subject"],
                "message": t["message"],
                "sticker": t["sticker"],
                "image": t["image"],
                "imageName": t["image_name"],
                "timestamp": t["timestamp"],
                "bumpedAt": t["bumped_at"],
                "replies": replies,
            }
        )
    conn.close()
    return {"hits": hits, "threads": threads}


class BoardHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=STATIC_DIR, **kwargs)

    def log_message(self, format, *args):
        print(f"[{format_timestamp()}] {self.address_string()} - {format % args}", flush=True)

    def send_json(self, data: dict, status: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        if length > 3 * 1024 * 1024:
            raise ValueError("Payload too large")
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/board":
            bump = "hit=1" in (parsed.query or "")
            self.send_json(load_board_payload(bump_hit=bump))
            return
        if parsed.path == "/health":
            self.send_json({"ok": True})
            return
        return super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        try:
            body = self.read_json()
        except Exception:
            self.send_json({"error": "Некорректный JSON или слишком большой файл"}, status=400)
            return

        if parsed.path == "/api/threads":
            board = (body.get("board") or "b").strip()
            if board not in ("b", "retro", "tech", "music"):
                board = "b"
            name = (body.get("name") or "Аноним").strip()[:40]
            trip = (body.get("trip") or "").strip()[:16]
            email = (body.get("email") or "").strip()[:60]
            subject = (body.get("subject") or "").strip()[:120]
            message = (body.get("message") or "").strip()[:4000]
            sticker = (body.get("sticker") or "").strip()[:20]
            image = body.get("image") or None
            image_name = (body.get("imageName") or "")[:80] or None

            if not message and not subject and not sticker and not image:
                self.send_json({"error": "Пустой пост"}, status=400)
                return
            if not message:
                message = "..."

            conn = get_db()
            cur = conn.cursor()
            ts = format_timestamp()
            bumped_at = int(time.time() * 1000)
            cur.execute(
                """
                INSERT INTO threads (board, name, trip, email, subject, message, sticker, image, image_name, timestamp, bumped_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (board, name, trip, email, subject, message, sticker, image, image_name, ts, bumped_at),
            )
            new_id = cur.lastrowid
            conn.commit()
            conn.close()
            self.send_json({"ok": True, "id": new_id, **load_board_payload(bump_hit=False)}, status=201)
            return

        if parsed.path.startswith("/api/threads/") and parsed.path.endswith("/replies"):
            parts = parsed.path.strip("/").split("/")
            if len(parts) != 4:
                self.send_json({"error": "Неверный путь"}, status=400)
                return
            try:
                thread_id = int(parts[2])
            except ValueError:
                self.send_json({"error": "Неверный ID треда"}, status=400)
                return

            name = (body.get("name") or "Аноним").strip()[:40]
            trip = (body.get("trip") or "").strip()[:16]
            email = (body.get("email") or "").strip()[:60]
            message = (body.get("message") or "").strip()[:4000]
            sticker = (body.get("sticker") or "").strip()[:20]
            image = body.get("image") or None
            image_name = (body.get("imageName") or "")[:80] or None
            if not message and not sticker and not image:
                self.send_json({"error": "Пустой ответ"}, status=400)
                return
            if not message:
                message = "..."

            conn = get_db()
            cur = conn.cursor()
            exists = cur.execute("SELECT id FROM threads WHERE id = ?", (thread_id,)).fetchone()
            if not exists:
                conn.close()
                self.send_json({"error": "Тред не найден"}, status=404)
                return

            ts = format_timestamp()
            cur.execute(
                """
                INSERT INTO replies (thread_id, name, trip, email, message, sticker, image, image_name, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (thread_id, name, trip, email, message, sticker, image, image_name, ts),
            )
            reply_id = cur.lastrowid
            if "sage" not in email.lower():
                cur.execute(
                    "UPDATE threads SET bumped_at = ? WHERE id = ?",
                    (int(time.time() * 1000), thread_id),
                )
            conn.commit()
            conn.close()
            self.send_json({"ok": True, "id": reply_id, **load_board_payload(bump_hit=False)}, status=201)
            return

        self.send_json({"error": "Not found"}, status=404)


if __name__ == "__main__":
    init_db()
    server = ThreadingHTTPServer(("0.0.0.0", PORT), BoardHandler)
    print(f"HavitChan запущен на http://0.0.0.0:{PORT}", flush=True)
    server.serve_forever()
