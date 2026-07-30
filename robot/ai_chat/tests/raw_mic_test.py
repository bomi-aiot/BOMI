# robot/ai_chat/tests/raw_mic_test.py
"""
무음 감지/리샘플링 등 로직 없이, 딱 3초간 고정으로 녹음해서
왼쪽/오른쪽 채널 각각에 실제로 신호가 들어오는지 순수하게 확인하는 스크립트.
말씀하시는 동안 실행해주세요.
"""
import numpy as np
import sounddevice as sd

DEVICE_NAME_HINT = "reSpeaker"


def find_all_matching_devices():
    """이름에 'reSpeaker'가 들어간 입력 장치를 전부 찾아서 반환 (호스트 API 무관)."""
    matches = []
    for idx, dev in enumerate(sd.query_devices()):
        if DEVICE_NAME_HINT.lower() in dev["name"].lower() and dev["max_input_channels"] > 0:
            hostapi_name = sd.query_hostapis(dev["hostapi"])["name"]
            matches.append((idx, dev["name"], hostapi_name, dev["default_samplerate"]))
    return matches


if __name__ == "__main__":
    devices = find_all_matching_devices()
    print("발견된 reSpeaker 입력 장치들:")
    for idx, name, hostapi, sr in devices:
        print(f"  [{idx}] {name} ({hostapi}), 기본 샘플레이트: {sr}")

    for idx, name, hostapi, sr in devices:
        print(f"\n=== 장치 [{idx}] ({hostapi})로 3초간 녹음 (지금 말씀해주세요!) ===")
        sr = int(sr)
        recording = sd.rec(int(3 * sr), samplerate=sr, channels=2, device=idx, dtype="int16")
        sd.wait()

        left = recording[:, 0]
        right = recording[:, 1]
        print(f"  왼쪽 채널  - 최대: {np.abs(left).max()}, 평균: {np.abs(left).mean():.2f}")
        print(f"  오른쪽 채널 - 최대: {np.abs(right).max()}, 평균: {np.abs(right).mean():.2f}")