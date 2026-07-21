"""키보드 조작기와 Jetson 모터 드라이버를 함께 실행한다."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import EmitEvent, RegisterEventHandler
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch_ros.actions import Node


def generate_launch_description():
    """수동 제어에 필요한 두 노드를 안전하게 함께 실행한다."""
    config_path = os.path.join(
        get_package_share_directory("robot_control"), "config", "motor.yaml"
    )
    motor_node = Node(
        package="robot_control",
        executable="motor_controller",
        name="motor_controller",
        parameters=[config_path],
        output="screen",
    )
    keyboard_node = Node(
        package="robot_control",
        executable="keyboard_controller",
        name="keyboard_controller",
        parameters=[config_path],
        output="screen",
        emulate_tty=True,
    )
    stop_all_nodes = [
        RegisterEventHandler(
            OnProcessExit(
                target_action=node,
                on_exit=[
                    EmitEvent(
                        event=Shutdown(reason=f"{name} 노드가 종료되었습니다.")
                    )
                ],
            )
        )
        for node, name in (
            (motor_node, "motor_controller"),
            (keyboard_node, "keyboard_controller"),
        )
    ]

    return LaunchDescription(
        [motor_node, keyboard_node, *stop_all_nodes]
    )
