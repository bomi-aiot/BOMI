"""BOMI Gazebo의 WSLg GPU 선택 설정을 검증한다."""

import ast
from pathlib import Path


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
SIMULATION_LAUNCH = PACKAGE_ROOT / "launch" / "bomi_sim.launch.py"
SIMULATION_WORLD = PACKAGE_ROOT / "worlds" / "bomi_test_world.sdf"


def test_simulation_launch_has_valid_python_syntax():
    """BOMI 시뮬레이션 launch 파일이 Python 문법에 맞는지 확인한다."""
    ast.parse(SIMULATION_LAUNCH.read_text(encoding="utf-8"))


def test_simulation_prefers_nvidia_wslg_adapter():
    """Gazebo 프로세스에서만 NVIDIA WSLg 어댑터를 선택하는지 확인한다."""
    launch_source = SIMULATION_LAUNCH.read_text(encoding="utf-8")

    assert 'LaunchConfiguration("gpu_adapter")' in launch_source
    assert 'default_value="NVIDIA"' in launch_source
    assert launch_source.count('"MESA_D3D12_DEFAULT_ADAPTER_NAME"') == 2
    assert launch_source.count("additional_env=") == 2
    assert "SetEnvironmentVariable" not in launch_source
    assert "LIBGL_ALWAYS_SOFTWARE" not in launch_source


def test_simulation_supports_headless_gpu_sensor_execution():
    """Gazebo GUI 없이 서버와 GPU 센서를 실행할 수 있는지 확인한다."""
    launch_source = SIMULATION_LAUNCH.read_text(encoding="utf-8")

    assert 'LaunchConfiguration("headless")' in launch_source
    assert 'condition=IfCondition(headless)' in launch_source
    assert 'condition=UnlessCondition(headless)' in launch_source
    assert '"-s"' in launch_source


def test_simulation_uses_wslg_compatible_ogre_renderer():
    """WSL의 D3D12와 호환되는 Ogre 렌더러를 일관되게 사용하는지 확인한다."""
    launch_source = SIMULATION_LAUNCH.read_text(encoding="utf-8")
    world_source = SIMULATION_WORLD.read_text(encoding="utf-8")

    assert launch_source.count('"--render-engine"') == 2
    assert launch_source.count('"ogre"') == 2
    assert "<render_engine>ogre</render_engine>" in world_source
    assert "<render_engine>ogre2</render_engine>" not in world_source
