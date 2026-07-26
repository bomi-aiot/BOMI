from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import ExecuteProcess


def generate_launch_description() -> LaunchDescription:
    simulation_share = Path(get_package_share_directory("simulation"))
    world_path = simulation_share / "worlds" / "bomi_test_world.sdf"

    return LaunchDescription(
        [
            ExecuteProcess(
                cmd=[
                    "ign",
                    "gazebo",
                    "-r",
                    "-v",
                    "4",
                    str(world_path),
                ],
                output="screen",
            )
        ]
    )
