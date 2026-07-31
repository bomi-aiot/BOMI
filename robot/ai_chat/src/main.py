"""ai_chat 진입점 (4마이크 배열 입력 + 노트북 스피커 출력).

빔 고정은 대화가 시작될 때(파이프라인 run_once 시작)에만 걸리고, 대화가
끝나면 자동으로 풀린다. 관련 설정은 .env의 BEAM_* 값으로 조절한다.
"""

from dotenv import load_dotenv

load_dotenv()

from src.pipeline import ConversationPipeline
from src.audio_io.mic_array import MicArrayInput
from src.audio_io.laptop import LaptopSpeakerOutput
from src.audio_io.beam_control import BeamController


def main():
    pipeline = ConversationPipeline(
        audio_in=MicArrayInput(),
        audio_out=LaptopSpeakerOutput(),
        beam=BeamController(),  # 대화 시작 시 앞쪽 빔 고정, 종료 시 해제
    )
    pipeline.run_once()


if __name__ == "__main__":
    main()
