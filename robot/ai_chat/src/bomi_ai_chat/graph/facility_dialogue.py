"""시설 검색에서 지역 답변과 후보 선택을 요청 단위로 기다린다."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from threading import Lock
from typing import Any, Literal, TypedDict
from uuid import uuid4

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from bomi_ai_chat.clock import clock
from bomi_ai_chat.llm import medical_flow

FACILITY_REQUEST_TTL_SEC = 10 * 60
_FACILITY_TOOL = "find_medical_facility"
_ORDINALS = ("첫 번째", "두 번째", "세 번째")
_NUMBERS = {"첫": 1, "한": 1, "두": 2, "둘": 2, "세": 3, "셋": 3, "네": 4, "넷": 4, "다섯": 5}
_NUMBER = re.compile(r"(?P<number>\d{1,2}|첫|한|두|둘|세|셋|네|넷|다섯)\s*(?:번째|번)")
_REFERENCE = re.compile(r"(?:아까\s*말한|전에\s*말한|아까|방금|이전(?:에)?)\s*")
_TOPIC_PARTICLE = r"[은는이가을를](?=[ ,]|$)"
_LOOKUP_WORDS = ("찾아", "어디", "알려", "주소", "전화번호", "위치", "가까", "근처", "주변")
_OTHER_TOPICS = ("날씨", "우산", "일기예보", "예약", "영업시간", "문 여")
_DRUG_TOPICS = (
    "복용", "부작용", "먹어도", "같이 먹", "성분", "효능", "용량", "이 약", "그 약",
    "재고", "파는", "살 수",
)
_AMENDMENT = re.compile(r"(?:말고|아니고|아니라|^아니[ ,]+)\s*")
_RELATIVE_PREFIXES = frozenset({
    "", "근처", "주변", "가까운", "가까이", "집근처", "동네",
    "여기근처", "우리동네", "우리동네근처", "이근처", "여기",
})
_CITY_WORDS = (
    "서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종", "제주", "수원",
    "성남", "고양", "용인", "창원", "청주", "천안", "전주", "포항", "춘천", "원주",
    "경기", "강원", "충청북", "충청남", "전라북", "전라남", "경상북", "경상남",
    "충북", "충남", "전북", "전남", "경북", "경남",
)
_CITY = re.compile(rf"({'|'.join(_CITY_WORDS)})(?:특별자치[시도]|특별시|광역시|[시도])?$")
_ADMIN_AREA = re.compile(r"[가-힣]{1,10}(?:시|구|군|읍|면|동)$")
_UNQUALIFIED_DISTRICTS = frozenset({"강서구", "중구", "동구", "서구", "남구", "북구", "고성군"})
_NON_LOCATIONS = frozenset({"친구", "식구", "누구", "연구", "축구", "야구", "우리동", "아무동"})


class _Candidate(TypedDict):
    name: str
    address: str | None
    detail: str | None


class _State(TypedDict, total=False):
    kind: str
    region: str | None
    facility_name: str | None
    stage: Literal["region", "selection", "search", "done"]
    response: str
    candidates: list[_Candidate]
    prompt_id: str | None
    expires_at: float


@dataclass(frozen=True)
class FacilityTurn:
    """대화 그래프가 읽을 응답과 재생 완료를 연결하는 질문 ID."""

    response: str
    prompt_id: str | None = None


def _compact(text: str) -> str:
    return re.sub(r"[\s,?.!]+", "", text).casefold()


def _clean_region(text: str, previous_region: str | None = None) -> str | None:
    """발화에서 시·도와 구·군을 유지하고 해석이 어려운 지역은 보류한다."""
    text = text.strip(" ,.!?")
    text = re.sub(r"\s*(?:에서|에)\s*있는$", "", text)
    text = re.sub(r"\s*(?:찾아(?:봐|줘|주세요)?|검색해(?:줘|주세요)?|바꿔(?:줘|주세요)?)\s*$", "", text)
    text = re.sub(r"(?:이요|이에요|예요|입니다|요)$", "", text.strip())
    direction = text.rstrip().endswith(("쪽으로", "쪽", "근처", "주변"))
    text = re.sub(r"(?:에서|쪽으로|쪽|근처|주변|으로|에)$", "", text.strip())
    words = text.split()
    if not words or len(words) > 4 or any(word in _NON_LOCATIONS for word in words):
        return None

    first = _CITY.fullmatch(words[0])
    if first:
        if not all(_ADMIN_AREA.fullmatch(word) for word in words[1:]):
            return None
        return " ".join([first.group(1), *words[1:]])
    if len(words) > 1 and all(_ADMIN_AREA.fullmatch(word) for word in words):
        if words[0].endswith("시"):
            return " ".join(words)
    if len(words) == 1 and _ADMIN_AREA.fullmatch(words[0]):
        word = words[0]
        previous_city = _CITY.fullmatch(previous_region.split()[0]) if previous_region else None
        if word in _UNQUALIFIED_DISTRICTS:
            return f"{previous_city.group(1)} {word}" if previous_city else None
        return word
    if previous_region and direction and len(words) == 1 and re.fullmatch(r"[가-힣]{2,6}", words[0]):
        if words[0] not in {"그쪽", "저쪽", "이쪽", "거기", "우리", "여기"}:
            return f"{previous_region.split()[0]} {words[0]}"
    return None


def _region_prompt(kind: str) -> str:
    return f"어느 지역의 {kind}을 찾으세요? 시나 도부터 말씀해 주세요."


def _pending(stage: Literal["region", "selection"], response: str) -> _State:
    return {
        "stage": stage,
        "response": response,
        "prompt_id": uuid4().hex,
        "expires_at": clock.now() + FACILITY_REQUEST_TTL_SEC,
    }


def _finish(response: str) -> _State:
    return {"stage": "done", "response": response, "prompt_id": None, "candidates": []}


def _text_field(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    return " ".join(value.split()) or None


def _candidates(kind: str, rows: list[dict]) -> list[_Candidate]:
    candidates: list[_Candidate] = []
    identities: set[tuple[str, str | None]] = set()
    for row in rows:
        name = _text_field(row.get("yadm_nm"))
        address = _text_field(row.get("addr"))
        if not name or (name, address) in identities:
            continue
        identities.add((name, address))
        detail = _text_field(row.get("telno" if kind == "약국" else "cl_cd_nm"))
        candidates.append({"name": name, "address": address, "detail": detail})
        if len(candidates) == len(_ORDINALS):
            break
    return candidates


def _selection_prompt(candidates: list[_Candidate], *, matched_name: bool) -> str | None:
    name_counts = Counter(_compact(candidate["name"]) for candidate in candidates)
    labels: list[str] = []
    for candidate in candidates:
        name = candidate["name"]
        if name_counts[_compact(name)] == 1:
            labels.append(name)
            continue
        address = candidate["address"] or ""
        # 부분 일치 결과의 번지·전화번호는 시설을 고른 뒤에만 안내한다.
        location = address if matched_name else " ".join(address.split()[:2])
        labels.append(f"{location} {name}".strip())
    if len(set(labels)) != len(labels):
        return None
    choices = ", ".join(f"{ordinal} {label}" for ordinal, label in zip(_ORDINALS, labels, strict=False))
    return f"{choices}입니다. 어느 곳을 자세히 알려드릴까요?"


def _details(kind: str, candidate: _Candidate) -> str:
    name = candidate["name"]
    address = candidate["address"]
    detail = candidate["detail"]
    location = f"{name} 주소는 {address}입니다." if address else f"{name}의 주소는 확인하기 어렵습니다."
    if detail:
        label = "전화번호" if kind == "약국" else "기관 구분"
        return f"{location} {label}는 {detail}입니다."
    return location


def _search(state: _State) -> _State:
    kind = state["kind"]
    result = medical_flow.execute_tool(_FACILITY_TOOL, {
        "facility_type": kind, "region": state.get("region"), "facility_name": state.get("facility_name"),
    })
    status = result["status"]
    if status == "needs_location":
        return _pending("region", _region_prompt(kind))
    if status == "database_error":
        return _finish(medical_flow.DATABASE_ERROR_MESSAGE)
    if status == "invalid":
        return _finish(medical_flow.INVALID_TOOL_MESSAGE)
    if status == "not_found":
        return _pending("region", medical_flow.FACILITY_NOT_FOUND_MESSAGE)

    candidates = _candidates(kind, result["results"])
    if not candidates:
        return _finish(medical_flow.FACILITY_NOT_FOUND_MESSAGE)
    match_type = result.get("match_type")
    if status == "ok" and match_type == "exact" and len(candidates) == 1:
        return _finish(_details(kind, candidates[0]))
    message = _selection_prompt(candidates, matched_name=match_type != "partial")
    if message is None:
        return _pending("region", medical_flow.FACILITY_SELECTION_REQUIRED_MESSAGE)
    return {**_pending("selection", message), "candidates": candidates}


def _ask_region(state: _State) -> _State:
    return _pending("region", _region_prompt(state["kind"]))


def _wait_for_reply(state: _State) -> _State:
    reply = interrupt({"stage": state["stage"], "prompt_id": state["prompt_id"]})
    if "region" in reply:
        return {"stage": "search", "region": reply["region"], "prompt_id": None}
    return _finish(_details(state["kind"], state["candidates"][reply["index"]]))


def _first_step(state: _State) -> Literal["ask_region", "search"]:
    return "search" if state.get("region") or state.get("facility_name") else "ask_region"


def _search_step(state: _State) -> Literal["wait_region", "wait_selection", "__end__"]:
    if state["stage"] == "selection":
        return "wait_selection"
    if state["stage"] == "region":
        return "wait_region"
    return END


def _reply_step(state: _State) -> Literal["search", "__end__"]:
    return "search" if state["stage"] == "search" else END


def _facility_kind(text: str) -> str | None:
    if "약국" in text and not any(word in text for word in ("병원", "의원")):
        return "약국"
    if "약국" not in text and any(word in text for word in ("병원", "의원")):
        return "병원"
    return None


def _new_request(text: str, kind: str) -> _State | None:
    if text.strip(" .!?") != kind and not any(word in text for word in _LOOKUP_WORDS):
        return None
    prefix, _, suffix = text.partition(kind)
    relative = _compact(prefix) in _RELATIVE_PREFIXES
    area = re.sub(rf"^{_TOPIC_PARTICLE}\s*", "", suffix) if relative else prefix
    region = _clean_region(area)
    if region or relative or _compact(prefix) in _UNQUALIFIED_DISTRICTS:
        return {"kind": kind, "region": region, "facility_name": None}

    parsed = medical_flow.parse_medical_request(text)
    if isinstance(parsed, str):
        return {"kind": kind, "response": parsed, "stage": "done"}
    tool, args = parsed
    if tool != _FACILITY_TOOL:
        return None
    if not isinstance(args, Mapping):
        return {"kind": kind, "response": medical_flow.INVALID_TOOL_MESSAGE, "stage": "done"}
    parsed_region = _text_field(args.get("region"))
    if parsed_region in medical_flow.RELATIVE_LOCATION_TERMS or parsed_region in _UNQUALIFIED_DISTRICTS:
        parsed_region = None
    return {"kind": kind, "region": parsed_region, "facility_name": _text_field(args.get("facility_name"))}


def _choice(text: str, candidates: list[_Candidate], kind: str) -> int | None:
    number = _NUMBER.match(text)
    if number:
        remainder = _compact(text[number.end():])
        if not remainder or re.fullmatch(
            rf"(?:{kind})?(?:이요|요|으로|로|거|곳)?(?:주소|전화번호)?(?:알려줘|알려주세요|로해줘)?", remainder,
        ):
            value = number.group("number")
            return (int(value) if value.isdecimal() else _NUMBERS[value]) - 1

    candidate_name = re.sub(r"(?:주소|전화번호)?\s*(?:알려(?:줘|주세요)?|이요|요|예요|입니다)$", "", text.strip(" .!?"))
    names = [i for i, candidate in enumerate(candidates) if _compact(candidate["name"]) == _compact(candidate_name)]
    if len(names) == 1:
        return names[0]
    if names:
        # 번호로 구별할 수 있게 같은 목록을 다시 들려준다.
        return -1
    if len(candidates) == 1 and _compact(text) in {"네", "예", "맞아요", "네맞아요", "거기요", "그곳"}:
        return 0
    return None


class FacilityDialogue:
    """어르신별 의료 대화 스레드에서 질문을 멈추고 연결된 발화로 재개한다."""

    def __init__(self, checkpointer: BaseCheckpointSaver):
        workflow = StateGraph(_State)
        workflow.add_node("ask_region", _ask_region)
        workflow.add_node("search", _search)
        workflow.add_node("wait_region", _wait_for_reply)
        workflow.add_node("wait_selection", _wait_for_reply)
        workflow.add_conditional_edges(START, _first_step)
        workflow.add_edge("ask_region", "wait_region")
        workflow.add_conditional_edges("search", _search_step)
        workflow.add_conditional_edges("wait_region", _reply_step)
        workflow.add_conditional_edges("wait_selection", _reply_step)
        self._graph = workflow.compile(checkpointer=checkpointer)
        self._checkpointer = checkpointer
        self._lock = Lock()

    def turn(
        self, senior_id: str, text: str, *, last_prompt_id: str | None, delivered_prompt_id: str | None,
    ) -> FacilityTurn | None:
        """시설 요청을 시작하거나 알맞은 대기 질문만 재개한다."""
        text = text.strip()
        if not text or any(word in text for word in (*_OTHER_TOPICS, *_DRUG_TOPICS)):
            return None
        kind = _facility_kind(text)
        if not kind and not last_prompt_id:
            return None
        thread_id = f"facility:{senior_id}"
        config = {"configurable": {"thread_id": thread_id}}
        with self._lock:
            snapshot = self._graph.get_state(config)
            if snapshot.interrupts:
                result = self._follow_up(snapshot.values, text, kind, last_prompt_id, delivered_prompt_id, config)
                if result:
                    return result
            if not kind:
                return None
            if _REFERENCE.match(text):
                return FacilityTurn("이어갈 시설 조회가 없어요. 찾으시는 지역과 함께 다시 말씀해 주세요.")

            request = _new_request(text, kind)
            if not request:
                return None
            if request.get("stage") == "done":
                return FacilityTurn(request["response"])
            if snapshot.values:
                self._checkpointer.delete_thread(thread_id)
            return self._invoke(request, config)

    def _follow_up(
        self, state: _State, text: str, kind: str | None, last_prompt_id: str | None,
        delivered_prompt_id: str | None, config: RunnableConfig,
    ) -> FacilityTurn | None:
        prompt_id = state["prompt_id"]
        immediate = prompt_id == last_prompt_id
        reference = _REFERENCE.match(text)
        explicit = reference and kind == state["kind"]
        if (kind and kind != state["kind"]) or not (immediate or explicit):
            return None

        replay = FacilityTurn(state["response"], prompt_id)
        if clock.now() >= state["expires_at"]:
            if explicit or not kind:
                return FacilityTurn("이전 조회의 시간이 지났어요. 지역과 함께 다시 찾아 달라고 말씀해 주세요.")
            return None

        reply = text[reference.end():] if reference else text
        amendment = _AMENDMENT.search(reply)
        if amendment:
            reply = reply[amendment.end():]
        reply = re.sub(rf"^{state['kind']}(?:{_TOPIC_PARTICLE})?\s*[, ]*", "", reply)
        region_text = re.sub(rf"\s+{state['kind']}(?:으로|로)?(?=[ ,]|$)", "", reply)
        region = _clean_region(region_text, state.get("region") if amendment else None)
        if region and (state["stage"] == "region" or amendment):
            return self._invoke(Command(resume={"region": region}), config) if delivered_prompt_id == prompt_id else replay

        if state["stage"] == "selection":
            index = _choice(reply, state["candidates"], state["kind"])
            if index is not None:
                if not 0 <= index < len(state["candidates"]) or delivered_prompt_id != prompt_id:
                    return replay
                return self._invoke(Command(resume={"index": index}), config)
        if explicit or amendment or _compact(reply).removesuffix("요") in _UNQUALIFIED_DISTRICTS:
            return replay
        return None

    def _invoke(self, value: _State | Command, config: RunnableConfig) -> FacilityTurn:
        result = self._graph.invoke(value, config, durability="sync")
        return FacilityTurn(result["response"], result.get("prompt_id"))
