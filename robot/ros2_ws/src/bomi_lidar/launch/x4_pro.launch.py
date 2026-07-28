"""BOMI의 YDLIDAR X4-PRO 드라이버와 임시 정적 TF를 함께 실행한다."""

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    """X4-PRO 드라이버와 base_link 기준 LiDAR 좌표계를 실행한다."""

    package_share = Path(get_package_share_directory("bomi_lidar"))
    parameter_file = package_share / "config" / "x4_pro.yaml"

    lidar_driver = Node(
        package="ydlidar_ros2_driver",
        executable="ydlidar_ros2_driver_node",
        name="ydlidar_ros2_driver_node",
        output="screen",
        parameters=[str(parameter_file)],
    )

    # 실제 로봇에 장착하기 전이므로 LiDAR와 로봇 중심을 같은 위치로 가정한다.
    lidar_static_transform = Node(
        package="tf2_ros",
        executable="static_transform_publisher",
        name="laser_static_transform",
        output="screen",
        arguments=[
            "--x",
            "0",
            "--y",
            "0",
            "--z",
            "0",
            "--roll",
            "0",
            "--pitch",
            "0",
            "--yaw",
            "0",
            "--frame-id",
            "base_link",
            "--child-frame-id",
            "laser_frame",
        ],
    )

    return LaunchDescription(
        [
            lidar_driver,
            lidar_static_transform,
        ]
    )
