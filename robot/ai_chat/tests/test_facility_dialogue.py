"""시설 조회의 지역 답변과 후보 선택을 실제 대화 그래프에서 검증한다."""

import sqlite3
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from threading import Event, Thread

import pytest
import requests

from bomi_ai_chat.backend_client import ContextResult
from bomi_ai_chat.db.medical_repository import MedicalRepositoryError
from bomi_ai_chat.graph import build, handlers, output
from bomi_ai_chat.graph import context as context_node
from bomi_ai_chat.graph.turn import run_user_turn
from bomi_ai_chat.llm import medical_flow
from bomi_ai_chat.localstore import db
from bomi_ai_chat.localstore.facility_delivery import FacilityPromptDelivery

SENIOR = "senior-facility"
PHARMACIES = [
    {"yadm_nm": "가람약국", "addr": "서울 강서구 가람로 11", "telno": "02-2345-6781"},
    {"yadm_nm": "나래약국", "addr": "서울 강서구 나래로 22", "telno": "02-2345-6782"},
]
HOSPITALS = [
    {"yadm_nm": "가람병원", "addr": "서울 강서구 가람로 31", "cl_cd_nm": "병원"},
    {"yadm_nm": "가람병원", "addr": "서울 강서구 나래로 32", "cl_cd_nm": "병원"},
]
MAPO_PHARMACY = {"yadm_nm": "마포약국", "addr": "서울 마포구 새길 10", "telno": "02-2345-6791"}


class FacilityPlayback:
    """실제 재생 완료와 일부 재생 실패를 재현하는 핸들."""

    def __init__(self, sentences, *, complete):
        self.sentences = list(sentences)
        self.complete = complete
        self.is_done = True

    def cancel(self):
        pass

    def remaining_sentences(self):
        return [] if self.complete else self.sentences[-1:]

    def add_done_callback(self, callback):
        callback(self)


class FacilityPlayer:
    def __init__(self):
        self.spoken = []
        self.complete_next = True

    def speak_async(self, sentences):
        self.spoken.append(" ".join(sentences))
        handle = FacilityPlayback(sentences, complete=self.complete_next)
        self.complete_next = True
        return handle


class ContextStub:
    def fetch_context(self, senior_id, **kwargs):
        return ContextResult(ctx={"profile": {"preferredName": "순자님"}}, is_cached=False)


class WeatherStub:
    def __init__(self):
        self.calls = []

    def get_forecast(self, city):
        self.calls.append(city)
        return {"기온": "18", "하늘상태": "1"}


class LanguageModelStub:
    def generate(self, text, weather_data=None):
        return "오늘 서울의 날씨를 확인했어요."


class ConversationStub:
    def record_turn(self, senior_id, **fields):
        return fields.get("conversation_id") or "conversation", None


@contextmanager
def _wired_chat(monkeypatch, tmp_path):
    calls = []
    player = FacilityPlayer()
    weather = WeatherStub()
    apps = []

    def list_pharmacies(*, name, region):
        calls.append((name, region))
        if region == "서울 마포구":
            return [MAPO_PHARMACY]
        return PHARMACIES

    def list_hospitals(*, name, region):
        calls.append((name, region))
        return HOSPITALS

    def model_call(contents):
        text = contents[-1]["parts"][0]["text"]
        args = {"facility_type": "병원" if "병원" in text else "약국"}
        if "서울 강서구" in text:
            args["region"] = "서울 강서구"
        if "가람병원" in text:
            args["facility_name"] = "가람병원"
        return {"candidates": [{"content": {"parts": [{"functionCall": {
            "name": "find_medical_facility", "args": args,
        }}]}}]}

    def block_http(*args, **kwargs):
        raise AssertionError("시설 조회 테스트는 외부 HTTP를 호출하면 안 된다")

    monkeypatch.setenv("AI_CHAT_ENV_FILE", str(tmp_path / "missing.env"))
    monkeypatch.setenv("LOCALSTORE_DIR", str(tmp_path / "localstore"))
    monkeypatch.setattr(requests.Session, "request", block_http)
    monkeypatch.setattr(medical_flow, "_call_gemini", model_call)
    monkeypatch.setattr(medical_flow, "find_pharmacies", list_pharmacies)
    monkeypatch.setattr(medical_flow, "find_hospitals", list_hospitals)
    context_node.set_client(ContextStub())
    context_node.set_weather_client(weather)
    handlers.set_llm(LanguageModelStub())
    output.set_player(player)
    build.set_conversation_client(ConversationStub())

    def reopen():
        output.clear_speech_state(SENIOR)
        db.close_all()
        if apps:
            apps.pop().checkpointer.conn.close()
        app = build.build_graph(checkpoint_path=str(tmp_path / "checkpoint.sqlite"))
        apps.append(app)
        return app

    try:
        yield reopen, calls, player, weather
    finally:
        for app in apps:
            app.checkpointer.conn.close()
        context_node.set_client(None)
        context_node.set_weather_client(None)
        handlers.set_llm(None)
        output.set_player(None)
        output.clear_speech_state(SENIOR)
        build.set_conversation_client(None)
        db.close_all()


@pytest.fixture
def facility_chat(monkeypatch, tmp_path):
    with _wired_chat(monkeypatch, tmp_path) as chat:
        yield chat


def _offer_candidates(app, calls, player):
    run_user_turn(app, SENIOR, "약국 찾아줘")
    assert "지역" in player.spoken[-1]
    assert calls == []

    run_user_turn(app, SENIOR, "서울 강서구요")
    spoken = player.spoken[-1]
    assert spoken.index("가람약국") < spoken.index("나래약국")
    assert PHARMACIES[1]["addr"] not in spoken
    assert calls == [(None, "서울 강서구")]


def test_facility_follows_location_then_spoken_ordinal(facility_chat):
    reopen, calls, player, _weather = facility_chat
    app = reopen()
    _offer_candidates(app, calls, player)

    run_user_turn(app, SENIOR, "두 번째요")

    assert PHARMACIES[1]["addr"] in player.spoken[-1]
    assert PHARMACIES[0]["addr"] not in player.spoken[-1]
    assert calls == [(None, "서울 강서구")]


def test_terse_backend_greeting_does_not_truncate_facility_questions(facility_chat):
    reopen, calls, player, _weather = facility_chat
    app = reopen()
    app.invoke({
        "trigger_type": "backend_command",
        "senior_id": SENIOR,
        "command": {"text": "어서 오세요.", "terse": True},
    }, build.thread(SENIOR))

    _offer_candidates(app, calls, player)
    run_user_turn(app, SENIOR, "두 번째요")

    assert PHARMACIES[1]["addr"] in player.spoken[-1]
    assert calls == [(None, "서울 강서구")]


def test_completed_facility_question_accepts_short_affirmative(facility_chat, monkeypatch):
    reopen, _calls, player, _weather = facility_chat
    monkeypatch.setattr(medical_flow, "find_pharmacies", lambda **kwargs: PHARMACIES[:1])
    app = reopen()
    run_user_turn(app, SENIOR, "서울 강서구 약국 찾아줘")

    run_user_turn(app, SENIOR, "네", duration_sec=0.3)

    assert PHARMACIES[0]["addr"] in player.spoken[-1]


@pytest.mark.parametrize("phase", ["location", "selection"])
def test_restart_and_weather_continue_pending_facility_request(tmp_path, phase):
    for process_phase in (f"{phase}_offer", f"{phase}_resume"):
        run = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), process_phase, str(tmp_path)],
            capture_output=True, text=True, timeout=15, check=False,
        )
        assert run.returncode == 0, run.stderr


def test_ambiguous_district_waits_for_city_before_searching(facility_chat):
    reopen, calls, player, _weather = facility_chat
    app = reopen()
    run_user_turn(app, SENIOR, "약국 찾아줘")
    run_user_turn(app, SENIOR, "강서구요")

    assert calls == []
    assert "?" in player.spoken[-1]
    run_user_turn(app, SENIOR, "서울 강서구요")

    assert calls == [(None, "서울 강서구")]
    assert "나래약국" in player.spoken[-1]


@pytest.mark.parametrize(("answer", "region"), [
    ("광주광역시요", "광주광역시"),
    ("제주시요", "제주시"),
    ("부산 해운대요", "부산 해운대구"),
])
def test_location_answer_preserves_the_municipality(facility_chat, answer, region):
    reopen, calls, _player, _weather = facility_chat
    app = reopen()
    run_user_turn(app, SENIOR, "약국 찾아줘")
    run_user_turn(app, SENIOR, answer)

    assert calls == [(None, region)]


@pytest.mark.parametrize("answer", ["서울 신사동요", "중앙동요", "해운대요"])
def test_incomplete_neighborhood_asks_for_a_qualified_area(facility_chat, answer):
    reopen, calls, player, _weather = facility_chat
    app = reopen()
    run_user_turn(app, SENIOR, "약국 찾아줘")
    run_user_turn(app, SENIOR, answer)

    assert calls == []
    assert "지역" in player.spoken[-1]
    run_user_turn(app, SENIOR, "서울 강남구 신사동요")
    assert calls == [(None, "서울 강남구 신사동")]


def test_model_cannot_bypass_a_missing_parent_district(facility_chat, monkeypatch):
    reopen, calls, player, _weather = facility_chat
    monkeypatch.setattr(medical_flow, "parse_medical_request", lambda text: (
        "find_medical_facility", {"facility_type": "약국", "region": "서울 신사동"},
    ))
    run_user_turn(reopen(), SENIOR, "약국 찾고 싶은 곳은 서울 신사동이야. 알려줘")

    assert calls == []
    assert "지역" in player.spoken[-1]


def test_qualified_region_change_after_weather_searches_new_area(facility_chat):
    reopen, calls, player, _weather = facility_chat
    app = reopen()
    _offer_candidates(app, calls, player)
    run_user_turn(app, SENIOR, "오늘 서울 날씨 어때요?")
    run_user_turn(app, SENIOR, "아까 약국은 서울 마포구로 찾아줘")

    assert calls == [(None, "서울 강서구"), (None, "서울 마포구")]


@pytest.mark.parametrize("answer", ["두 번째 주소를 알려주세요", "나래약국 주소 좀 알려주세요"])
def test_natural_candidate_answer_uses_previously_spoken_row(facility_chat, answer):
    reopen, calls, player, _weather = facility_chat
    app = reopen()
    _offer_candidates(app, calls, player)
    run_user_turn(app, SENIOR, answer)

    assert PHARMACIES[1]["addr"] in player.spoken[-1]
    assert calls == [(None, "서울 강서구")]


def test_invalid_model_facility_name_never_widens_to_area_search(facility_chat, monkeypatch):
    reopen, calls, player, _weather = facility_chat
    monkeypatch.setattr(medical_flow, "parse_medical_request", lambda text: (
        "find_medical_facility", {"facility_type": "약국", "region": "서울 강서구", "facility_name": ["특정약국"]},
    ))
    app = reopen()
    run_user_turn(app, SENIOR, "특정약국 전화번호 알려줘")

    assert calls == []
    assert "정확히 확인하지 못했습니다" in player.spoken[-1]


def test_attached_facility_name_is_not_replaced_by_region(facility_chat, monkeypatch):
    reopen, calls, _player, _weather = facility_chat
    monkeypatch.setattr(medical_flow, "parse_medical_request", lambda text: (
        "find_medical_facility", {"facility_type": "약국", "facility_name": "서울약국"},
    ))
    app = reopen()
    run_user_turn(app, SENIOR, "서울약국 전화번호 알려줘")

    assert calls == [("서울약국", None)]


@pytest.mark.parametrize(("utterance", "intent"), [
    ("병원 근처에서 혼자라 외로워", "emotional"),
    ("병원 근처에서 친구와 약속 있어", "schedule"),
])
def test_facility_words_do_not_override_ordinary_intent(facility_chat, utterance, intent):
    reopen, calls, _player, _weather = facility_chat
    state = run_user_turn(reopen(), SENIOR, utterance)

    assert state["intent"] == intent
    assert calls == []


def test_facility_provenance_does_not_override_drug_lookup(facility_chat, monkeypatch):
    reopen, calls, player, _weather = facility_chat
    medical_lookup_calls = []

    def lookup_drug(text):
        medical_lookup_calls.append(text)
        return "허가 정보를 준비했습니다."

    monkeypatch.setattr(context_node, "handle_medical_query", lookup_drug)
    text = "약국에서 산 타이레놀 정보 알려줘"
    run_user_turn(reopen(), SENIOR, text)

    assert medical_lookup_calls == [text]
    assert calls == []
    assert "지역" not in player.spoken[-1]


def test_safety_output_does_not_wait_for_facility_receipt(facility_chat, tmp_path):
    _reopen, _calls, player, _weather = facility_chat
    path = tmp_path / "receipts.sqlite"
    connection = sqlite3.connect(path, check_same_thread=False, timeout=3)
    competing = sqlite3.connect(path)
    delivery = FacilityPromptDelivery(connection)
    write_started = Event()
    output_requested = Event()

    def trace(statement):
        if statement.startswith("INSERT INTO facility_prompt_delivery"):
            write_started.set()

    connection.set_trace_callback(trace)
    playback = FacilityPlayback(["시설 질문"], complete=True)
    completed = delivery.begin_prompt(SENIOR, "facility-prompt")
    writer = Thread(target=completed, args=(playback,))

    def speak_safety():
        output.emit({"senior_id": SENIOR, "sentences": ["가족분께 연락드릴까요?"]},
                    facility_delivery=delivery)
        output_requested.set()

    speaker = Thread(target=speak_safety)
    competing.execute("BEGIN IMMEDIATE")
    try:
        writer.start()
        assert write_started.wait(1)
        speaker.start()
        assert output_requested.wait(1)
        assert player.spoken[-1] == "가족분께 연락드릴까요?"
    finally:
        competing.rollback()
        competing.close()
        writer.join(3)
        if speaker.ident is not None:
            speaker.join(3)
        connection.close()


def test_same_name_hospitals_are_identifiable_by_location(facility_chat):
    reopen, calls, player, _weather = facility_chat
    app = reopen()
    run_user_turn(app, SENIOR, "서울 강서구 가람병원 찾아줘")

    spoken = player.spoken[-1]
    assert spoken.index("가람로") < spoken.index("나래로")
    run_user_turn(app, SENIOR, "두 번째요")

    assert HOSPITALS[1]["addr"] in player.spoken[-1]
    assert HOSPITALS[0]["addr"] not in player.spoken[-1]
    assert calls == [("가람병원", "서울 강서구")]


def test_safety_check_precedes_pending_facility_selection(facility_chat):
    reopen, calls, player, _weather = facility_chat
    app = reopen()
    _offer_candidates(app, calls, player)

    state = run_user_turn(app, SENIOR, "가슴이 아파")

    assert state["safety_level"] == "confirm"
    assert "가족분께 연락드릴까요" in player.spoken[-1]
    assert all(pharmacy["addr"] not in player.spoken[-1] for pharmacy in PHARMACIES)
    assert calls == [(None, "서울 강서구")]


def test_expired_candidates_cannot_return_old_address(facility_chat, frozen_clock):
    clock = frozen_clock()
    reopen, calls, player, _weather = facility_chat
    app = reopen()
    _offer_candidates(app, calls, player)
    clock.advance(601)

    run_user_turn(app, SENIOR, "아까 두 번째 약국 주소 알려줘")

    assert all(pharmacy["addr"] not in player.spoken[-1] for pharmacy in PHARMACIES)
    assert calls == [(None, "서울 강서구")]


def test_region_correction_searches_new_area_and_replaces_old_choices(facility_chat):
    reopen, calls, player, _weather = facility_chat
    app = reopen()
    _offer_candidates(app, calls, player)

    run_user_turn(app, SENIOR, "아니, 서울 마포구 쪽으로 찾아줘")

    assert "마포약국" in player.spoken[-1]
    assert "나래약국" not in player.spoken[-1]
    run_user_turn(app, SENIOR, "첫 번째요")
    assert MAPO_PHARMACY["addr"] in player.spoken[-1]
    assert calls == [(None, "서울 강서구"), (None, "서울 마포구")]


def test_facility_database_failure_does_not_announce_stale_candidates(facility_chat, monkeypatch):
    reopen, calls, player, _weather = facility_chat
    app = reopen()
    _offer_candidates(app, calls, player)

    def unavailable(*, name, region):
        calls.append((name, region))
        raise MedicalRepositoryError("시설 DB 테스트 장애")

    monkeypatch.setattr(medical_flow, "find_pharmacies", unavailable)
    run_user_turn(app, SENIOR, "아니, 서울 마포구 쪽으로 찾아줘")

    assert "데이터베이스를 확인하기 어렵" in player.spoken[-1]
    assert all(pharmacy["yadm_nm"] not in player.spoken[-1] for pharmacy in PHARMACIES)
    assert all(pharmacy["addr"] not in player.spoken[-1] for pharmacy in PHARMACIES)
    assert calls == [(None, "서울 강서구"), (None, "서울 마포구")]


def test_unplayed_candidates_are_repeated_before_accepting_ordinal(facility_chat):
    reopen, calls, player, _weather = facility_chat
    app = reopen()
    run_user_turn(app, SENIOR, "약국 찾아줘")
    player.complete_next = False
    run_user_turn(app, SENIOR, "서울 강서구요")

    app = reopen()
    run_user_turn(app, SENIOR, "아까 두 번째 약국 주소 알려줘")

    assert "나래약국" in player.spoken[-1]
    assert PHARMACIES[1]["addr"] not in player.spoken[-1]
    run_user_turn(app, SENIOR, "두 번째요")
    assert PHARMACIES[1]["addr"] in player.spoken[-1]
    assert calls == [(None, "서울 강서구")]


def _run_restart_phase(phase, tmp_path):
    with pytest.MonkeyPatch.context() as monkeypatch, _wired_chat(monkeypatch, tmp_path) as chat:
        reopen, calls, player, weather = chat
        app = reopen()
        if phase == "selection_offer":
            _offer_candidates(app, calls, player)
            return
        if phase == "location_offer":
            run_user_turn(app, SENIOR, "약국 찾아줘")
            assert "지역" in player.spoken[-1]
            assert calls == []
            return

        run_user_turn(app, SENIOR, "오늘 서울 날씨 어때요?")
        assert weather.calls == ["서울"]
        assert "날씨" in player.spoken[-1]
        if phase == "location_resume":
            run_user_turn(app, SENIOR, "아까 약국은 서울 강서구요")
            assert "나래약국" in player.spoken[-1]
            assert calls == [(None, "서울 강서구")]
            run_user_turn(app, SENIOR, "두 번째요")
        else:
            run_user_turn(app, SENIOR, "아까 두 번째 약국 주소 알려줘")
            assert calls == []

        assert PHARMACIES[1]["addr"] in player.spoken[-1]
        assert PHARMACIES[0]["addr"] not in player.spoken[-1]


if __name__ == "__main__":
    _run_restart_phase(sys.argv[1], Path(sys.argv[2]))
