"""의료기관 질문이 실제로 모두 재생됐는지 기록한다."""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Callable
from threading import Lock

from bomi_ai_chat.localstore.schema import ensure_facility_delivery_schema

logger = logging.getLogger(__name__)


class FacilityPromptDelivery:
    """현재 화제의 질문과 완전히 재생된 질문을 어르신별로 확인한다."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection
        self._lock = Lock()
        self._storage_lock = Lock()
        self._last: dict[str, str] = {}
        self._latest_attempt: dict[str, object] = {}
        ensure_facility_delivery_schema(connection)

    def last_prompt_id(self, senior_id: str) -> str | None:
        """이 프로세스에서 직전에 재생을 요청한 의료기관 질문을 반환한다."""
        with self._lock:
            return self._last.get(senior_id)

    def delivered_prompt_id(self, senior_id: str) -> str | None:
        """마지막으로 재생이 확인된 질문을 재시작 후에도 읽는다."""
        try:
            with self._storage_lock:
                row = self._connection.execute(
                    "SELECT prompt_id FROM facility_prompt_delivery WHERE senior_id = ?",
                    (senior_id,),
                ).fetchone()
        except sqlite3.Error:
            logger.warning("could not read facility prompt delivery", exc_info=True)
            return None
        return row[0] if row else None

    def clear_last_prompt(self, senior_id: str) -> None:
        """다른 화제가 시작되면 짧은 답을 연결할 직전 질문을 지운다."""
        with self._lock:
            self._last.pop(senior_id, None)

    def begin_prompt(self, senior_id: str, prompt_id: str) -> Callable[[object], None]:
        """질문의 재생 시도를 등록하고 완료 콜백을 반환한다."""
        attempt = object()
        with self._lock:
            self._last[senior_id] = prompt_id
            self._latest_attempt[senior_id] = attempt

        def completed(handle: object) -> None:
            # 같은 질문을 다시 읽을 수도 있다. 이전 재생의 완료가 더 새 질문을
            # 덮어쓰지 않도록 이 재생 시도가 아직 최신인지 확인한다.
            if not _played_all(handle):
                return
            try:
                with self._storage_lock:
                    # 안전 응답의 음성 출력은 재생 확인 DB의 쓰기 잠금을 기다리지 않는다.
                    with self._lock:
                        if self._latest_attempt.get(senior_id) is not attempt:
                            return
                    with self._connection:
                        self._connection.execute(
                            "INSERT INTO facility_prompt_delivery (senior_id, prompt_id) "
                            "VALUES (?, ?) ON CONFLICT (senior_id) "
                            "DO UPDATE SET prompt_id = excluded.prompt_id",
                            (senior_id, prompt_id),
                        )
            except sqlite3.Error:
                logger.warning("could not save facility prompt delivery", exc_info=True)

        return completed


def _played_all(handle: object) -> bool:
    complete = getattr(handle, "completed_successfully", None)
    if complete is not None:
        return complete is True
    remaining = getattr(handle, "remaining_sentences", None)
    return (
        getattr(handle, "is_done", False) is True
        and not getattr(handle, "cancelled", False)
        and callable(remaining)
        and remaining() == []
    )
