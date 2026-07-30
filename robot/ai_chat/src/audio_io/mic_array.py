# robot/ai_chat/src/audio_io/mic_array.py
"""ReSpeaker XVF3800 4마이크 배열을 이용한 AudioInput 구현체."""

import io
import queue
import wave

import numpy as np
import sounddevice as sd

from .base import AudioInput

OUTPUT_SAMPLE_RATE = 16000  # STT 등 파이프라인 나머지 부분이 기대하는 샘플레이트
CHANNELS = 2  # 장치는 2채널로만 노출됨 (왼쪽=처리된 빔포밍/자동선택 출력, 오른쪽=원본 마이크0)
CHUNK_SECONDS = 0.5
SILENCE_THRESHOLD = 300  # 환경에 따라 조정 필요
SILENCE_LIMIT_SECONDS = 3.0
MAX_SECONDS = 15

DEVICE_NAME_HINT = "reSpeaker"
HOST_API_HINT = "Windows DirectSound"


def _find_device_index() -> int:
    """이름에 'reSpeaker'가 들어가고 HOST_API_HINT를 쓰는 입력 장치를 찾는다."""
    for idx, dev in enumerate(sd.query_devices()):
        if (
            DEVICE_NAME_HINT.lower() in dev["name"].lower()
            and dev["max_input_channels"] > 0
        ):
            hostapi_name = sd.query_hostapis(dev["hostapi"])["name"]
            if HOST_API_HINT.lower() in hostapi_name.lower():
                return idx
    raise RuntimeError(
        f"'{DEVICE_NAME_HINT}' 장치를 {HOST_API_HINT}에서 찾을 수 없습니다. "
        "tests/list_audio_devices.py로 장치 목록을 다시 확인하세요."
    )


def _resample_int16(recording: np.ndarray, orig_sr: int, target_sr: int) -> np.ndarray:
    """
    선형 보간으로 샘플레이트를 변환한다. scipy 등 추가 의존성 없이,
    녹음이 끝난 뒤 한 번에 처리한다(스트리밍 도중 실시간 리샘플링은
    타이밍 왜곡을 일으킬 수 있어 피한다).
    """
    if orig_sr == target_sr:
        return recording
    duration = len(recording) / orig_sr
    target_length = int(duration * target_sr)
    orig_indices = np.arange(len(recording))
    target_indices = np.linspace(0, len(recording) - 1, num=target_length)
    resampled = np.interp(target_indices, orig_indices, recording.astype(np.float64))
    return resampled.astype(np.int16)


class MicArrayInput(AudioInput):
    """
    ReSpeaker XVF3800 4마이크 배열 입력.

    장치는 USB 오디오 클래스 표준으로는 2채널만 노출한다
    (왼쪽=하드웨어에서 이미 처리된 빔포밍/자동선택 출력, 오른쪽=원본 마이크0).
    왼쪽 채널만 사용하며, 이미 하드웨어 레벨에서 노이즈 억제·AEC가
    적용된 신호이므로 laptop.py처럼 소프트웨어 잡음 제거(_reduce_noise)를
    추가로 적용하지 않는다.

    장치의 네이티브 샘플레이트(보통 44100Hz)로 녹음하고, 끝난 뒤 한 번에
    16000Hz로 변환한다 (스트리밍 도중 실시간 리샘플링은 타이밍 왜곡을
    일으켜서 피함).

    캡처는 콜백 기반 스트리밍을 사용한다. 이전에 시도했던 두 방식의 문제:
    - sd.InputStream을 열어두고 반복 .read()하는 블로킹 방식: 이 장치/
      드라이버(DirectSound) 조합에서 계속 0(무음)만 반환하는 문제가 확인됨
    - sd.rec()을 0.5초 단위로 매번 새로 호출하는 방식: 정상적으로 소리는
      잡히지만, 매 청크마다 스트림을 새로 열고 닫는 틈에 오디오가 끊겨서
      단어 일부가 잘리는 문제가 확인됨(예: "부산"->"산")
    콜백 방식은 스트림을 한 번만 열어 끝까지 유지하고, 콜백이 청크 단위로
    큐에 데이터를 채워주면 메인 로직은 그걸 꺼내 쓰기만 해서 끊김이 없다.

    방향 고정(빔 락) 등 고급 제어는 별도의 USB 제어 채널(pyusb 등)로
    다뤄야 하며, 이 클래스는 우선 "오디오 캡처"만 담당한다.
    """

    def __init__(self):
        self.device_index = _find_device_index()
        dev_info = sd.query_devices(self.device_index)
        hostapi_name = sd.query_hostapis(dev_info["hostapi"])["name"]
        self.capture_sample_rate = int(dev_info["default_samplerate"])
        print(f"[MicArrayInput] 선택된 장치: [{self.device_index}] {dev_info['name']} ({hostapi_name})")
        print(f"[MicArrayInput] 녹음 샘플레이트(네이티브): {self.capture_sample_rate}Hz")

    def capture(self) -> bytes:
        print("[녹음 시작] 말씀해주세요...")

        chunk_frame_count = int(CHUNK_SECONDS * self.capture_sample_rate)
        silence_chunk_limit = int(SILENCE_LIMIT_SECONDS / CHUNK_SECONDS)
        max_chunks = int(MAX_SECONDS / CHUNK_SECONDS)

        chunk_queue: queue.Queue = queue.Queue()

        def _callback(indata, frames, time_info, status):
            if status:
                print(f"[MicArrayInput] 스트림 상태: {status}")
            chunk_queue.put(indata.copy())

        frames = []
        silence_chunks = 0

        # 스트림을 한 번만 열어 끝까지 유지한다(콜백 방식). blocksize를
        # chunk_frame_count로 지정해서, 콜백이 CHUNK_SECONDS 주기로 계속
        # 호출되며 큐에 데이터를 쌓아준다.
        with sd.InputStream(
            device=self.device_index,
            samplerate=self.capture_sample_rate,
            channels=CHANNELS,
            dtype="int16",
            blocksize=chunk_frame_count,
            callback=_callback,
        ):
            for _ in range(max_chunks):
                chunk = chunk_queue.get()  # 콜백이 채울 때까지 대기(스트림은 끊기지 않음)
                frames.append(chunk)

                left_channel = chunk[:, 0]
                volume = np.abs(left_channel).mean()
                print(f"volume: {volume:.1f} (threshold: {SILENCE_THRESHOLD})")

                if volume < SILENCE_THRESHOLD:
                    silence_chunks += 1
                else:
                    silence_chunks = 0

                if silence_chunks >= silence_chunk_limit:
                    break

        print("[녹음 종료]")
        recording = np.concatenate(frames)
        left_only = recording[:, 0]  # 왼쪽 채널(처리된 신호)만 사용
        resampled = _resample_int16(left_only, self.capture_sample_rate, OUTPUT_SAMPLE_RATE)
        return self._to_wav_bytes(resampled)

    def _to_wav_bytes(self, recording: np.ndarray) -> bytes:
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav_file:
            wav_file.setnchannels(1)  # 왼쪽 채널만 저장하므로 모노
            wav_file.setsampwidth(2)
            wav_file.setframerate(OUTPUT_SAMPLE_RATE)
            wav_file.writeframes(recording.tobytes())
        return buffer.getvalue()