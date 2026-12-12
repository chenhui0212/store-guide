import logging
from uuid import UUID, uuid4

from fastapi import BackgroundTasks

from infrastructure.schema.chat_history import ChatSession, ChatTurn
from core.exceptions import ServiceError
from core.graphs.query.events import QueryAnswerDelta, QueryProgress
from core.graphs.query.graph import build_query_graph
from core.graphs.query.state import QueryState
from infrastructure.storage.postgres_chat_store import get_chat_history_store
from infrastructure.storage.query_task_store import query_task_store
from schema.query import QueryTaskAccepted

logger = logging.getLogger(__name__)


class QueryService:
    def __init__(self) -> None:
        self._graph = build_query_graph()
        self._store = get_chat_history_store()

    def list_sessions(self, user_id: UUID, *, limit: int, offset: int) -> list[ChatSession]:
        return self._store.list_sessions(user_id, limit=limit, offset=offset)

    def rename_session(self, user_id: UUID, session_id: UUID, title: str) -> None:
        self._store.rename_session(user_id, session_id, title)

    def delete_session(self, user_id: UUID, session_id: UUID) -> None:
        self._require_session(user_id, session_id)
        with self._store.lock_session(session_id):
            self._store.delete_session(user_id, session_id)
            query_task_store.remove_session(user_id, session_id)

    def list_turns(
            self, user_id: UUID, session_id: UUID, *, limit: int, before_id: int | None,
    ) -> list[ChatTurn]:
        self._require_session(user_id, session_id)
        return self._store.list_turns(session_id, user_id=user_id, limit=limit, before_id=before_id)

    def ask(
            self, user_id: UUID, session_id: UUID | None, question: str, background_tasks: BackgroundTasks,
    ) -> QueryTaskAccepted:
        task_id = uuid4()
        is_first_turn = session_id is None
        if session_id is None:
            session_id = uuid4()
        else:
            self._require_session(user_id, session_id)

        state = QueryState(user_id=user_id, session_id=session_id, task_id=task_id, question=question)
        query_task_store.register((user_id, task_id), session_id)
        background_tasks.add_task(self._run_query, state, is_first_turn)
        return QueryTaskAccepted(task_id=task_id, session_id=session_id)

    def _run_query(self, state: QueryState, is_first_turn: bool) -> None:
        user_id, session_id, task_id = state["user_id"], state["session_id"], state["task_id"]
        key = (user_id, task_id)
        completion = None
        try:
            with self._store.lock_session(session_id):
                if is_first_turn:
                    self._store.create_session(user_id, session_id)
                else:
                    # 追问排队期间，会话可能已被删除
                    self._require_session(user_id, session_id)

                for event in self._graph.stream(state, stream_mode="custom"):
                    if isinstance(event, QueryAnswerDelta):
                        query_task_store.append_answer(key, event.text)
                    else:
                        query_task_store.update(key, event)

                completion = QueryProgress("succeeded", "执行完成")
        except ServiceError as error:
            completion = QueryProgress("failed", error.message, error.code)
        except Exception:
            logger.exception("查询任务执行失败，task_id=%s", task_id)
            completion = QueryProgress("failed", "回复生成失败，请重试", "query_failed")

        query_task_store.update(key, completion)

    def _require_session(self, user_id: UUID, session_id: UUID) -> None:
        if not self._store.owns_session(user_id, session_id):
            raise ServiceError("chat_session_not_found", "会话不存在")
