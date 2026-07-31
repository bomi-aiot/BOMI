"""STT -> LLM/API -> TTS 파이프라인 (단일 API LLM 체제)."""

from typing import Optional

from src.audio_io.base import AudioInput, AudioOutput
from src.audio_io.beam_control import BeamController
from src.stt.client import STTClient
from src.llm.client import LLMClient
from src.llm.router import is_medical_query, is_weather_query
from src.llm.medical_flow import handle_medical_query
from src.tts.client import TTSClient
from src.weather.client import WeatherClient, CITY_GRID


class ConversationPipeline:
    """마이크 입력을 받아 LLM 응답 음성을 재생하는 파이프라인."""

    def __init__(
        self,
        audio_in: AudioInput,
        audio_out: AudioOutput,
        beam: Optional[BeamController] = None,
    ):
        self.audio_in = audio_in
        self.audio_out = audio_out
        # 빔 컨트롤러. 대화가 진행되는 동안에만 마이크 빔을 앞쪽으로 고정한다.
        # None이면(또는 장치 없음/비활성화면) 빔 제어 없이 그냥 대화한다.
        self.beam = beam
        self.stt = STTClient()
        self.llm = LLMClient()
        self.tts = TTSClient()
        self.weather = WeatherClient()

    def _extract_city(self, text: str) -> str | None:
        """텍스트 안에서 지원하는 도시명을 찾는다."""
        for city in CITY_GRID:
            if city in text:
                return city
        return None

    def run_once(self):
        # 대화 시작: 이 시점에만 마이크 빔을 앞쪽으로 고정한다.
        # (빔이 없거나 장치가 없으면 apply_fixed_beam()이 알아서 건너뛴다.)
        if self.beam is not None:
            self.beam.apply_fixed_beam()

        try:
            audio = self.audio_in.capture()
            text = self.stt.transcribe(audio)
            print(f"[STT] 인식된 텍스트: {text}")

            if is_medical_query(text):
                response = handle_medical_query(text)
                print(f"[의료 API] 응답: {response}")
            elif is_weather_query(text):
                # 날씨 질문으로 판단됨. 도시명이 잡히면 기상청 데이터를 불러오고,
                # 도시명을 못 찾으면(예: STT가 지역명을 틀리게 인식) 데이터 없이
                # 넘긴다. 이 경우 LLM이 "어느 지역이요?"라고 되묻도록 돼 있다.
                city = self._extract_city(text)
                weather_data = None
                if city:
                    weather_data = self.weather.get_forecast(city)
                    print(f"[날씨] {city}: {weather_data}")
                else:
                    print("[날씨] 도시명을 못 찾음 -> LLM이 지역을 되물음")

                response = self.llm.generate(text, weather_data=weather_data)
                print(f"[LLM] 응답: {response}")
            else:
                response = self.llm.generate(text)
                print(f"[LLM] 응답: {response}")

            audio_out = self.tts.synthesize(response)
            self.audio_out.play(audio_out)
        finally:
            # 대화 종료: 빔 고정을 풀어 원래(자동 추적) 상태로 되돌린다.
            # 오류로 중간에 끝나더라도 반드시 풀리도록 finally에 둔다.
            if self.beam is not None:
                self.beam.reset()