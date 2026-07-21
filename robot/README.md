# BOMI Robot

Ubuntu 22.04, ROS 2 Humble, Python 3.10을 기준으로 하는 로봇 워크스페이스입니다. 현재 `robot_control` 패키지는 자동차형 하드웨어를 제어합니다.

```text
Jetson Orin Nano I2C (/dev/i2c-7)
├─ Waveshare Motor Driver HAT (0x40, 50Hz)
│  └─ channel 2, MB1/MB2 → GA25-370 DC모터
└─ 별도 PCA9685 (0x60, 50Hz)
   └─ channel 0 → MG996R 조향 서보
```

좌우 모터를 독립 제어하는 차동구동 차량이 아니므로 제자리 회전은 지원하지 않습니다.

## 중요한 서보 설정

PCA9685의 `1000Hz + 0~100% duty` 코드는 일반 PWM 출력 확인에는 사용할 수 있지만 MG996R 각도 제어에는 사용하지 않습니다. MG996R은 이 프로젝트에서 50Hz와 보정된 pulse 폭으로 제어합니다.

```yaml
servo_frequency_hz: 50
servo_min_pulse_us: 600
servo_max_pulse_us: 2400
servo_left_angle: 60.0
servo_center_angle: 90.0
servo_right_angle: 120.0
```

처음에는 서보 링크를 분리하거나 충분한 가동 공간을 확보합니다. 링크가 끝에 닿아 서보에서 소리가 나거나 떨리면 즉시 전원을 끄고 좌·우 각도와 pulse 범위를 줄입니다. 좌우가 반대면 `servo_left_angle`과 `servo_right_angle` 값을 서로 바꿉니다.

MG996R은 순간 전류가 크므로 Jetson이나 PCA9685 로직 전원에서 직접 공급하지 않습니다. 충분한 용량의 별도 5~6V 전원을 사용하고 Jetson, Motor HAT, PCA9685, 모터/서보 전원의 GND를 공통으로 연결합니다.

## Jetson 준비

I2C 장치와 Python 라이브러리를 준비합니다.

```bash
sudo apt install python3-pip i2c-tools
python3 -m pip install -r robot/requirements.txt
sudo usermod -aG i2c "$USER"
sudo /opt/nvidia/jetson-io/jetson-io.py
```

Jetson-IO에서 40핀 헤더의 I2C 기능을 활성화한 뒤 재부팅합니다. 다시 로그인한 다음 실제 주소를 확인합니다.

```bash
sudo i2cdetect -r -y 7
```

현재 배선이 정상이라면 주소 표에 `40`, `60`, `70`이 보입니다. `70`은 PCA9685의 All Call 공용 주소이며 코드에서 장치 주소로 사용하지 않습니다. 다른 주소를 사용했다면 `ros2_ws/src/bomi_control/config/motor.yaml`의 주소를 수정합니다.

## 설정

기본값은 사진과 분리 스캔으로 확인한 실제 배선입니다.

| 장치 | 기본 설정 |
| --- | --- |
| DC Motor HAT | 주소 `0x40`, Waveshare B 채널(`MB1/MB2`) |
| 조향 PCA9685 | 주소 `0x60`, 채널 0, 50Hz |

DC모터 방향이 반대면 `motor_inverted: true`로 변경합니다. 현재 `max_motor_throttle`은 첫 시험을 위해 0.4로 제한되어 있으며, 정상 동작을 확인한 뒤 조금씩 높입니다.

## 빌드와 실행

```bash
cd robot/ros2_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash
ros2 launch robot_control manual_control.launch.py
```

Jetson 터미널에서는 키를 누르는 즉시 동작합니다. TTY가 아닌 환경에서는 키 입력 후 Enter 방식으로 자동 전환됩니다.

| 키 | 동작 |
| --- | --- |
| `w` | 전진 + 조향 중앙 |
| `s` | 후진 + 조향 중앙 |
| `a` | 전진 + 좌회전 |
| `d` | 전진 + 우회전 |
| `z` | 후진 + 좌회전 |
| `v` | 후진 + 우회전 |
| `x` | 모터 정지 + 조향 중앙 |
| `q` | 안전 정지 후 종료 |

`/cmd_vel` 명령이 0.5초 이상 끊기면 모터 PWM과 방향 신호를 모두 0으로 만들고 조향을 중앙으로 복귀합니다.

## 향후 패키지

- `bomi_navigation`: Nav2 목적지 이동과 경로 추종
- `bomi_mapping`: SLAM Toolbox 지도 생성·관리
- `bomi_sensors`: LiDAR, IMU, 카메라 데이터 처리
- `bomi_communication`: 백엔드 MQTT/REST 통신
- `bomi_scenario`: 귀가 환영 등 로봇 시나리오 조율
