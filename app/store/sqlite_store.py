"""线程安全的 SQLite 持久化存储：用户长期记忆 + 会话临时记忆 + Checkpointer 快照清理"""

import json
import sqlite3
import time
from contextlib import contextmanager
from threading import Lock
from typing import Optional

from app.models.config import settings


class SafeSQLiteStore:
    """线程安全的 SQLite 存储，支持用户记忆与会话记忆"""

    def __init__(self, db_path: str = ""):
        self.db_path = db_path or settings.memory_db
        self._lock = Lock()
        self._init_tables()

    def _init_tables(self):
        with self._get_conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS user_memory (
                    user_id TEXT NOT NULL,
                    key TEXT NOT NULL,
                    value TEXT NOT NULL,
                    updated_at REAL NOT NULL,
                    PRIMARY KEY (user_id, key)
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS session_memory (
                    thread_id TEXT NOT NULL,
                    key TEXT NOT NULL,
                    value TEXT NOT NULL,
                    updated_at REAL NOT NULL,
                    PRIMARY KEY (thread_id, key)
                )
            """)

    @contextmanager
    def _get_conn(self):
        conn = sqlite3.connect(self.db_path, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    # ── 用户长期记忆 ──

    def set_user_memory(self, user_id: str, key: str, value: dict):
        with self._lock:
            with self._get_conn() as conn:
                conn.execute(
                    """INSERT INTO user_memory (user_id, key, value, updated_at)
                       VALUES (?, ?, ?, ?)
                       ON CONFLICT(user_id, key)
                       DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at""",
                    (user_id, key, json.dumps(value, ensure_ascii=False), time.time()),
                )

    def get_user_memory(self, user_id: str, key: str, default: Optional[dict] = None) -> dict:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT value FROM user_memory WHERE user_id = ? AND key = ?",
                (user_id, key),
            ).fetchone()
            return json.loads(row["value"]) if row else (default or {})

    def get_all_user_memories(self, user_id: str) -> dict[str, dict]:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT key, value FROM user_memory WHERE user_id = ?", (user_id,)
            ).fetchall()
            return {row["key"]: json.loads(row["value"]) for row in rows}

    def delete_user_memory(self, user_id: str, key: str):
        with self._lock:
            with self._get_conn() as conn:
                conn.execute(
                    "DELETE FROM user_memory WHERE user_id = ? AND key = ?",
                    (user_id, key),
                )

    # ── 会话临时记忆 ──

    def set_session_memory(self, thread_id: str, key: str, value: dict):
        with self._lock:
            with self._get_conn() as conn:
                conn.execute(
                    """INSERT INTO session_memory (thread_id, key, value, updated_at)
                       VALUES (?, ?, ?, ?)
                       ON CONFLICT(thread_id, key)
                       DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at""",
                    (thread_id, key, json.dumps(value, ensure_ascii=False), time.time()),
                )

    def get_session_memory(self, thread_id: str, key: str, default: Optional[dict] = None) -> dict:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT value FROM session_memory WHERE thread_id = ? AND key = ?",
                (thread_id, key),
            ).fetchone()
            return json.loads(row["value"]) if row else (default or {})

    # ── 清理 ──

    def clean_expired_session_memory(self, max_age_seconds: int = 86400):
        """清理超过 max_age_seconds 的会话临时记忆"""
        cutoff = time.time() - max_age_seconds
        with self._lock:
            with self._get_conn() as conn:
                conn.execute(
                    "DELETE FROM session_memory WHERE updated_at < ?", (cutoff,)
                )

    def close(self):
        pass  # 连接每次自动关闭


# 全局单例
memory_store = SafeSQLiteStore()
