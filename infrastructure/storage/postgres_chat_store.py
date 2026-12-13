from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
from uuid import UUID

import psycopg
from psycopg.rows import class_row

import core.config as config
from core.exceptions import ServiceError
from domain.chat import AnswerType, ChatSession, ChatTurn


class PostgresChatStore:
    def __init__(self, uri: str) -> None:
        self._uri = uri

    @contextmanager
    def _connect(self, *, autocommit: bool = False) -> Iterator[psycopg.Connection]:
        try:
            with psycopg.connect(self._uri, connect_timeout=5, autocommit=autocommit) as conn:
                yield conn
        except psycopg.Error as error:
            raise ServiceError("chat_storage_error", "会话存储暂时不可用") from error

    def initialize(self) -> None:
        with self._connect() as conn:
            # 避免多个服务进程同时首次建表。
            conn.execute("SELECT pg_advisory_xact_lock(hashtext('store-guide/chat-schema'), 0)")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS chat_sessions (
                    session_id UUID PRIMARY KEY,
                    user_id UUID NOT NULL,
                    title TEXT,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS chat_sessions_by_user
                ON chat_sessions (user_id, updated_at DESC, session_id DESC)
                """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS chat_turns (
                    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                    session_id UUID NOT NULL REFERENCES chat_sessions (session_id),
                    task_id UUID NOT NULL,
                    question TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    answer_type TEXT NOT NULL DEFAULT 'text',
                    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE (session_id, task_id)
                )
                """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS chat_turns_by_session
                ON chat_turns (session_id, id DESC)
                """)

    def create_session(self, user_id: UUID, session_id: UUID) -> None:
        with self._connect() as conn:
            conn.execute("""
                INSERT INTO chat_sessions (session_id, user_id)
                VALUES (%s, %s)
                """, (session_id, user_id))

    def list_sessions(self, user_id: UUID, *, limit: int, offset: int) -> list[ChatSession]:
        with self._connect() as conn, conn.cursor(row_factory=class_row(ChatSession)) as cur:
            return cur.execute("""
                SELECT session_id, user_id, title, created_at, updated_at
                FROM chat_sessions WHERE user_id = %s
                ORDER BY updated_at DESC, session_id DESC
                LIMIT %s OFFSET %s
                """, (user_id, limit, offset)).fetchall()

    def owns_session(self, user_id: UUID, session_id: UUID) -> bool:
        with self._connect() as conn:
            return conn.execute("""
                SELECT 1 FROM chat_sessions WHERE user_id = %s AND session_id = %s
                """, (user_id, session_id)).fetchone() is not None

    def rename_session(self, user_id: UUID, session_id: UUID, title: str) -> None:
        with self._connect() as conn:
            updated = conn.execute("""
                UPDATE chat_sessions SET title = %s WHERE session_id = %s AND user_id = %s
                """, (title, session_id, user_id))
            if updated.rowcount == 0:
                raise ServiceError("chat_session_not_found", "会话不存在")

    def delete_session(self, user_id: UUID, session_id: UUID) -> None:
        with self._connect() as conn:
            conn.execute("""
                DELETE FROM chat_turns AS turn USING chat_sessions AS session
                WHERE turn.session_id = session.session_id
                    AND session.session_id = %s AND session.user_id = %s
                """, (session_id, user_id))
            deleted = conn.execute("""
                DELETE FROM chat_sessions WHERE session_id = %s AND user_id = %s
                """, (session_id, user_id))
            if deleted.rowcount == 0:
                raise ServiceError("chat_session_not_found", "会话不存在")

    def list_turns(
        self, session_id: UUID, *, user_id: UUID, limit: int, before_id: int | None = None,
    ) -> list[ChatTurn]:
        with self._connect() as conn, conn.cursor(row_factory=class_row(ChatTurn)) as cur:
            return cur.execute("""
                SELECT turn.id, turn.session_id, turn.task_id, turn.question, turn.answer, turn.answer_type, turn.created_at
                FROM chat_turns AS turn
                JOIN chat_sessions AS session ON session.session_id = turn.session_id
                WHERE turn.session_id = %s AND session.user_id = %s
                    AND (%s::bigint IS NULL OR turn.id < %s)
                ORDER BY turn.id DESC LIMIT %s
                """, (session_id, user_id, before_id, before_id, limit)).fetchall()

    def get_turn(self, session_id: UUID, task_id: UUID, *, user_id: UUID) -> ChatTurn | None:
        with self._connect() as conn, conn.cursor(row_factory=class_row(ChatTurn)) as cur:
            return cur.execute("""
                SELECT turn.id, turn.session_id, turn.task_id, turn.question, turn.answer, turn.answer_type, turn.created_at
                FROM chat_turns AS turn
                JOIN chat_sessions AS session ON session.session_id = turn.session_id
                WHERE turn.session_id = %s AND turn.task_id = %s AND session.user_id = %s
                """, (session_id, task_id, user_id)).fetchone()

    def save_turn(
        self, session_id: UUID, task_id: UUID, question: str, answer: str, *,
        user_id: UUID, answer_type: AnswerType = "text",
    ) -> None:
        with self._connect() as conn:
            session = conn.execute("""
                SELECT 1 FROM chat_sessions WHERE session_id = %s AND user_id = %s
                FOR NO KEY UPDATE
                """, (session_id, user_id)).fetchone()
            if session is None:
                raise ServiceError("chat_session_not_found", "会话不存在")

            conn.execute("""
                WITH saved AS (
                    INSERT INTO chat_turns (session_id, task_id, question, answer, answer_type)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (session_id, task_id) DO NOTHING
                    RETURNING session_id, created_at, question
                )
                UPDATE chat_sessions AS session
                SET title = COALESCE(session.title, LEFT(saved.question, 60)),
                    updated_at = GREATEST(session.updated_at, saved.created_at)
                FROM saved WHERE session.session_id = saved.session_id
                """, (session_id, task_id, question, answer, answer_type))

    @contextmanager
    def lock_session(self, session_id: UUID) -> Iterator[None]:
        with self._connect(autocommit=True) as conn:
            acquired, = conn.execute(
                "SELECT pg_try_advisory_lock(hashtextextended(%s, 0))", (str(session_id),),
            ).fetchone()
            if not acquired:
                raise ServiceError("query_in_progress", "该会话正在运行中，请稍后重试")
            yield


@lru_cache(maxsize=1)
def get_chat_history_store() -> PostgresChatStore:
    store = PostgresChatStore(config.POSTGRES_URI)
    store.initialize()
    return store
