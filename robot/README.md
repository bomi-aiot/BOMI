# BOMI Robot

Ubuntu 22.04, ROS 2 Humble, Python 3.10을 기준으로 하는 로봇 워크스페이스입니다. Nav2와 SLAM Toolbox를 이용할 예정이며 실제 자율주행 패키지는 아직 구현하지 않았습니다.

현재 `robot/ros2_ws/src` 아래에는 이동 명령과 기본 상태 처리를 담당하는 `core` 패키지가 있습니다. 향후 다음 패키지를 추가할 예정입니다.

- `navigation`: Nav2 목적지 이동과 경로 추종
- `mapping`: SLAM Toolbox 지도 생성·관리
- `sensors`: LiDAR, IMU, 카메라 데이터 처리
- `communication`: 백엔드 MQTT/REST 통신
- `scenario`: 귀가 환영 등 로봇 시나리오 조율

현재 `core`는 Mock 단계이며 기존 자동차형 차량을 실제로 제어하지 않습니다. 4개 엔코더 모터, MDD10A와 Pico H를 사용하는 차동구동 장비는 구매 후 배송·세팅 예정으로, 장착 및 검증 완료 상태가 아닙니다. 하드웨어 구성과 안전한 검증 순서는 [`docs/hardware-control.md`](docs/hardware-control.md)를 참고합니다.

```bash
cd robot/ros2_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install
ros2 run core status_publisher
```
