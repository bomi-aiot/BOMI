"""ai_chat 진입점 (4마이크 배열 입력 + 노트북 스피커 출력, 스피커 도착 전 임시 구성)."""

from dotenv import load_dotenv

load_dotenv()

from src.pipeline import ConversationPipeline
from src.audio_io.mic_array import MicArrayInput
from src.audio_io.laptop import LaptopSpeakerOutput


def main():
    pipeline = ConversationPipeline(
        audio_in=MicArrayInput(),
        audio_out=LaptopSpeakerOutput(),
    )
    pipeline.run_once()


if __name__ == "__main__":
    main()