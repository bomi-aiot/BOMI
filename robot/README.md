# BOMI Robot

Ubuntu 22.04, ROS 2 Humble, Python 3.10을 기준으로 하는 로봇 워크스페이스입니다.

현재 `robot/ros2_ws/src` 아래에는 이동 명령과 기본 상태 처리를 담당하는 `core` 패키지가 있습니다. `core`는 Mock 단계이며 실제 모터나 조향 서보를 제어하지 않습니다.

| 실행 명령 | 현재 동작 |
| --- | --- |
| `ros2 run core status_publisher` | `/bomi/status`에 `bomi is ready`를 1초마다 발행 |
| `ros2 run core keyboard_teleop` | 키보드 입력을 `/cmd_vel`의 `geometry_msgs/Twist`로 발행 |
| `ros2 run core mock_motor_driver` | `/cmd_vel`을 구독해 값을 로그로 출력 |
| `ros2 run core nav2_waypoint_patrol` | YAML 순찰 지점을 Nav2 `NavigateToPose` 목표로 순서대로 전송 |

현재 차량은 GA25-370 모터 1개와 MG996R 조향 서보 1개를 사용하는 자동차형 구조입니다. 4개 엔코더 모터, MDD10A와 Pico H를 사용하는 차동구동 장비는 개조를 위한 목표 구성으로, 아직 장착 및 검증이 완료되지 않았습니다. 자세한 하드웨어 구성과 안전한 검증 순서는 [`docs/hardware-control.md`](docs/hardware-control.md)를 참고하세요.

## SLAM 지도 기반 waypoint 순찰

`nav2_waypoint_patrol`은 SLAM으로 생성한 지도 위의 고정 지점들을 Nav2 목표로 순서대로 보내는 노드입니다. 이 노드는 모터를 직접 제어하지 않고, Nav2의 `navigate_to_pose` 액션 서버에 목표 pose만 전달합니다. 실제 `/cmd_vel` 생성, 경로 계획과 장애물 회피는 Nav2가 담당합니다.

기본 waypoint 예시는 `ros2_ws/src/core/config/room_waypoints.yaml`에 있습니다.

```yaml
waypoints:
  - name: sofa
    x: 0.0
    y: 0.0
    yaw: 0.0
loop: true
max_goal_retries: 3
goal_retry_delay_sec: 5.0
```

Nav2 목표가 실패하거나 거부되면 같은 waypoint를 5초 간격으로
최대 3회 재시도하며, 모두 실패하면 안전을 위해 해당 지점에서
순찰을 정지합니다.

실행 전에는 팀원이 SLAM으로 만든 `map.yaml`, `map.pgm`을 Nav2에 로드하고, 로봇의 위치 추정과 `navigate_to_pose` 액션 서버가 준비되어 있어야 합니다.

```bash
ros2 run core nav2_waypoint_patrol
```

다른 waypoint 파일을 사용하려면 다음처럼 파라미터를 넘깁니다.

```bash
ros2 run core nav2_waypoint_patrol --ros-args \
  -p waypoint_file:=/path/to/room_waypoints.yaml
```

### TurtleBot3 Nav2 통합 시뮬레이션 실행

`nav2_patrol_sim.launch.py`는 Gazebo Classic의 TurtleBot3 Waffle,
저장 지도, AMCL, Nav2, RViz와 waypoint 순찰 노드를 한 번에
실행합니다. 기본 지도와 월드는 `nav2_bringup`이 제공하는
TurtleBot3 샘플이며 BOMI 전용 지도나 시뮬레이션은 아닙니다.

처음 실행할 때 의존성을 설치하고 `core`를 빌드합니다.

```bash
cd /mnt/c/ssafy/kh/S15P11E102/robot/ros2_ws
source /opt/ros/humble/setup.bash
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install --packages-select core
source install/setup.bash
```

#### WSL에서 안전하게 실행

첫 번째 WSL 터미널에서는 Gazebo와 RViz GUI를 모두 끄고,
Gazebo 서버에 소프트웨어 렌더링을 적용해 시뮬레이션을
실행합니다. 이 구성은 WSL의 D3D12 장치 초기화 실패를 피하면서
GUI 렌더링 부하는 만들지 않습니다.

```bash
ros2 launch core nav2_patrol_sim.launch.py \
  headless:=True \
  use_rviz:=False \
  force_software_rendering:=True
```

첫 번째 터미널에서 다음 로그가 순서대로 나올 때까지 기다립니다.

```text
Nav2 bt_navigator 활성화 대기 중
Nav2 bt_navigator 활성화 완료
목표 전송: sofa
```

그다음 두 번째 WSL 터미널을 열고 RViz만 별도로 실행합니다.
RViz에도 Gazebo와 같은 시뮬레이션 시간을 적용해야 지도와 TF가
표시됩니다. `LP_NUM_THREADS`와 `nice`는 소프트웨어 렌더링이
컴퓨터 전체를 느리게 만들지 않도록 부하를 제한합니다.

```bash
source /opt/ros/humble/setup.bash
source /mnt/c/ssafy/kh/S15P11E102/robot/ros2_ws/install/setup.bash

LIBGL_ALWAYS_SOFTWARE=1 \
GALLIUM_DRIVER=llvmpipe \
LP_NUM_THREADS=2 \
QT_XCB_GL_INTEGRATION=none \
nice -n 10 \
rviz2 -d /opt/ros/humble/share/nav2_bringup/rviz/nav2_default_view.rviz \
  --ros-args -p use_sim_time:=True
```

RViz가 열리면 `Global Options`의 `Frame Rate`를 `10`으로
낮춥니다. 종료할 때는 RViz 터미널을 먼저 `Ctrl+C`로 종료하고,
그다음 시뮬레이션 터미널을 `Ctrl+C`로 종료합니다.

그래픽 가속이 안정적인 네이티브 Linux 환경에서는 RViz를
통합 실행할 수 있습니다.

```bash
ros2 launch core nav2_patrol_sim.launch.py \
  headless:=True \
  use_rviz:=True
```

Gazebo GUI와 RViz를 모두 표시하려면 `headless:=False`를
사용합니다. WSL에서는 그래픽 부하가 매우 커질 수 있으므로
권장하지 않습니다.

기본값은 시스템 그래픽 드라이버를 사용합니다. 검은 화면,
OpenGL 초기화 오류 또는 `D3D12: Removing Device`가 발생하는
환경에서만 `force_software_rendering:=True`를 사용합니다. 이
옵션을 Gazebo GUI나 RViz와 함께 사용하면 CPU 사용량이 크게
높아질 수 있으므로 WSL의 최초 검증에서는 위의 GUI 없는 명령만
사용합니다.

Gazebo가 `/spawn_entity` 서비스를 준비한 뒤 TurtleBot3와 Nav2가
순서대로 실행됩니다. TurtleBot3 생성이 끝난 뒤에만 Nav2를
시작하여 `odom`과 TF 준비 전 lifecycle 전환을 방지합니다. 순찰
노드는 `/bt_navigator`가 `active` 상태인지 ROS 2 서비스로 직접
확인합니다. AMCL 초기 위치는 시뮬레이션 시간으로 5회 발행하며,
Nav2가 활성화된 뒤에만 첫 목표를 전송하므로 첫 목표 전송까지
시간이 걸릴 수 있습니다. 새 터미널에서 실행할 때마다 ROS 2와
워크스페이스 환경을 다시 적용해야 합니다.

```bash
source /opt/ros/humble/setup.bash
source /mnt/c/ssafy/kh/S15P11E102/robot/ros2_ws/install/setup.bash
```

사용자 지도, Gazebo 월드와 waypoint를 검증하려면 서로 같은
좌표계를 사용하는 파일의 절대 경로를 전달합니다.

```bash
ros2 launch core nav2_patrol_sim.launch.py \
  headless:=True \
  use_rviz:=False \
  force_software_rendering:=True \
  map:=/absolute/path/to/map.yaml \
  world:=/absolute/path/to/world.model \
  waypoint_file:=/absolute/path/to/room_waypoints.yaml
```

`map.yaml`과 Gazebo 월드가 일치하지 않으면 RViz의 장애물 위치와
Gazebo의 실제 장애물 위치가 달라져 정상적인 경로 검증이
불가능합니다.

### 시뮬레이션 없이 테스트

시뮬레이션 없이 waypoint 파일 검증, 순찰 순서, 목표 재시도와
yaw 변환을 확인할 수 있습니다.

```bash
cd /mnt/c/ssafy/kh/S15P11E102/robot/ros2_ws
source /opt/ros/humble/setup.bash
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install --packages-select core
colcon test --packages-select core
colcon test-result --verbose
```

## 처음 개발 환경 설정하기

이 절은 ROS 2가 설치되지 않은 새 개발 환경에서 최초 한 번만 진행합니다. 프로젝트는 다음 환경을 기준으로 합니다.

- Ubuntu 22.04 LTS
- ROS 2 Humble
- Python 3.10
- Windows 사용 시 WSL2 + Ubuntu 22.04

### 1. Ubuntu 22.04 확인

Ubuntu 터미널에서 다음 명령을 실행합니다.

```bash
lsb_release -rs
```

결과가 `22.04`여야 합니다. Windows에 Ubuntu 22.04 WSL이 없다면 관리자 권한 PowerShell에서 다음 명령으로 설치합니다.

```powershell
wsl --install -d Ubuntu-22.04
```

설치 후 재부팅하고 Ubuntu 22.04 터미널을 실행합니다. 아래 명령은 PowerShell이 아닌 Ubuntu 터미널에서 실행해야 합니다.

### 2. ROS 2 패키지 저장소 등록

기본 패키지와 UTF-8 환경을 준비합니다.

```bash
sudo apt update
sudo apt install -y locales software-properties-common curl
sudo locale-gen en_US en_US.UTF-8
sudo update-locale LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8
export LANG=en_US.UTF-8
sudo add-apt-repository universe
```

ROS 2 저장소 인증 키와 패키지 저장소를 등록합니다.

```bash
sudo curl -sSL \
  https://raw.githubusercontent.com/ros/rosdistro/master/ros.key \
  -o /usr/share/keyrings/ros-archive-keyring.gpg
```

```bash
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] http://packages.ros.org/ros2/ubuntu $(. /etc/os-release && echo $UBUNTU_CODENAME) main" \
  | sudo tee /etc/apt/sources.list.d/ros2.list > /dev/null
```

### 3. ROS 2 Humble과 개발 도구 설치

```bash
sudo apt update
sudo apt upgrade -y
sudo apt install -y ros-humble-desktop ros-dev-tools python3-colcon-common-extensions python3-rosdep
```

설치된 ROS 2 환경을 현재 터미널과 이후에 여는 터미널에 적용합니다.

```bash
source /opt/ros/humble/setup.bash
echo "source /opt/ros/humble/setup.bash" >> ~/.bashrc
source ~/.bashrc
```

설치 결과를 확인합니다.

```bash
printenv ROS_DISTRO
ros2 --help
```

`printenv ROS_DISTRO`의 결과가 `humble`이면 설치가 완료된 것입니다.

### 4. 프로젝트 의존성 설치

`rosdep`을 처음 한 번만 초기화하고 데이터를 갱신합니다.

```bash
sudo rosdep init
rosdep update
```

`rosdep sources list file already exists` 메시지가 나오면 이미 초기화된 것이므로 `rosdep update`부터 진행합니다.

저장소 위치가 다르면 아래 경로를 실제 경로로 변경한 뒤 프로젝트 의존성을 설치합니다.

```bash
cd /mnt/c/ssafy/kh/S15P11E102/robot/ros2_ws
rosdep install --from-paths src --ignore-src -r -y
```

## turtlesim으로 키보드 제어 확인하기

아래 경로는 저장소가 `C:\ssafy\kh\S15P11E102`에 있는 경우를 기준으로 합니다. 저장소 위치가 다르면 `/mnt/c/ssafy/kh/S15P11E102` 부분을 실제 경로에 맞게 바꾸세요.

`turtlesim` 실행은 키 입력과 `/cmd_vel` 발행을 화면에서 확인하기 위한 개발용 테스트입니다. 실제 자동차형 차량의 조향 동작을 재현하거나 하드웨어를 제어하지는 않습니다.

### 1. WSL 실행

Windows 터미널이나 PowerShell에서 Ubuntu 22.04를 실행합니다.

```bash
wsl -d Ubuntu-22.04
```

`robot/` 아래 텍스트 파일의 줄바꿈은 `robot/.gitattributes`에서 LF로 통일하므로 별도의 Git 설정이 필요하지 않습니다.

### 2. 필요한 ROS 2 패키지 설치

처음 한 번만 실행합니다.

```bash
sudo apt update
sudo apt install ros-humble-desktop ros-humble-ros2run ros-humble-turtlesim python3-colcon-common-extensions python3-rosdep -y
```

### 3. `core` 패키지 빌드

최초 실행 또는 패키지 구성 변경 후 빌드합니다.

```bash
cd /mnt/c/ssafy/kh/S15P11E102/robot/ros2_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install --packages-select core
```

### 4. 두 터미널의 환경 준비

Ubuntu 터미널을 두 개 열고, 각 터미널에서 다음 명령을 실행합니다.

```bash
source /opt/ros/humble/setup.bash
source /mnt/c/ssafy/kh/S15P11E102/robot/ros2_ws/install/setup.bash
```

### 5. 첫 번째 터미널에서 turtlesim 실행

```bash
ros2 run turtlesim turtlesim_node
```

### 6. 두 번째 터미널에서 키보드 제어 실행

```bash
ros2 run core keyboard_teleop --ros-args -r /cmd_vel:=/turtle1/cmd_vel
```

`keyboard_teleop`은 기본적으로 `/cmd_vel`에 명령을 발행하지만, turtlesim은 `/turtle1/cmd_vel`을 구독합니다. 따라서 위 명령의 토픽 remap이 필요합니다.

### 조작키

| 키 | 동작 |
| --- | --- |
| `w` | 전진 |
| `s` | 후진 |
| `a` | 왼쪽 회전 |
| `d` | 오른쪽 회전 |
| `q` / `e` | 전진하면서 왼쪽 / 오른쪽 회전 |
| `z` / `c` | 후진하면서 왼쪽 / 오른쪽 회전 |
| `Space` | 정지 |
| `x` | 키보드 제어 종료 |

종료할 때는 두 번째 터미널에서 `x`를 눌러 키보드 제어를 종료하고, 첫 번째 터미널에서 `Ctrl+C`를 눌러 turtlesim을 종료합니다.

## 다른 Mock 노드 실행

새 터미널에서 ROS 2와 워크스페이스 환경을 준비한 뒤 실행하세요.

```bash
source /opt/ros/humble/setup.bash
source /mnt/c/ssafy/kh/S15P11E102/robot/ros2_ws/install/setup.bash
```

상태 메시지를 발행하려면 다음 명령을 사용합니다.

```bash
ros2 run core status_publisher
```

키보드 명령을 로그로 확인하려면 터미널 두 개에서 `mock_motor_driver`와 `keyboard_teleop`을 각각 실행합니다.

```bash
ros2 run core mock_motor_driver
```

```bash
ros2 run core keyboard_teleop
```
