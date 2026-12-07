from functools import lru_cache
from uuid import UUID, uuid4, uuid5

from core.chat_history import ChatSession, ChatTurn
from core.exceptions import ServiceError
from core.graphs.query.graph import build_query_graph
from infrastructure.storage.postgres_chat_store import PostgresChatStore, get_chat_history_store


class QueryService:
    def __init__(self, store: PostgresChatStore) -> None:
        self._store = store
        self._graph = build_query_graph()

    def list_sessions(self, user_id: UUID, *, limit: int, offset: int) -> list[ChatSession]:
        return self._store.list_sessions(user_id, limit=limit, offset=offset)

    def list_turns(
        self, user_id: UUID, session_id: UUID, *, limit: int, before_id: int | None,
    ) -> list[ChatTurn]:
        self._require_session(user_id, session_id)
        return self._store.list_turns(session_id, user_id=user_id, limit=limit, before_id=before_id)

    def ask(
        self, user_id: UUID, session_id: UUID | None, question: str, task_id: UUID | None,
    ) -> ChatTurn:
        task_id = task_id or uuid4()
        if session_id is None:
            # 首次回复丢失时，相同任务编号的重试仍能找到原会话。
            session_id = uuid5(user_id, str(task_id))
            self._store.ensure_session(user_id, session_id)

        self._require_session(user_id, session_id)
        with self._store.lock_session(session_id):
            existing = self._store.get_turn(session_id, task_id, user_id=user_id)
            if existing is not None:
                if existing.question != question:
                    raise ServiceError("query_task_conflict", "该任务编号已用于其他问题")
                return existing

            self._graph.invoke({
                "user_id": user_id,
                "session_id": session_id,
                "task_id": task_id,
                "question": question,
            })
            saved = self._store.get_turn(session_id, task_id, user_id=user_id)
            if saved is None:
                raise ServiceError("chat_storage_error", "会话记录保存失败")
            return saved

    def _require_session(self, user_id: UUID, session_id: UUID) -> None:
        if not self._store.owns_session(user_id, session_id):
            raise ServiceError("chat_session_not_found", "会话不存在")


@lru_cache(maxsize=1)
def get_query_service() -> QueryService:
    return QueryService(get_chat_history_store())
