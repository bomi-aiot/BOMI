"""키보드 입력을 ROS 2 이동 명령으로 발행한다."""

import select
import sys
import threading

import rclpy
from geometry_msgs.msg import Twist
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node

try:
    import termios
    import tty
except ImportError:
    termios = None
    tty = None


class KeyboardController(Node):
    """문자 명령으로 로봇의 이동과 정지를 제어한다."""

    def __init__(self):
        """파라미터와 발행기, 입력 스레드를 초기화한다."""
        super().__init__("keyboard_controller")

        self.declare_parameter("cmd_vel_topic", "/cmd_vel")
        self.declare_parameter("linear_speed", 0.2)
        self.declare_parameter("angular_speed", 0.8)

        self.cmd_vel_topic = (
            self.get_parameter("cmd_vel_topic").get_parameter_value().string_value
        )
        self.linear_speed = (
            self.get_parameter("linear_speed").get_parameter_value().double_value
        )
        self.angular_speed = (
            self.get_parameter("angular_speed").get_parameter_value().double_value
        )

        self.publisher = self.create_publisher(
            Twist,
            self.cmd_vel_topic,
            10
        )

        self.current_command = Twist()
        self.running = True

        # 0.1초마다 현재 이동 명령 전송
        self.timer = self.create_timer(
            0.1,
            self.publish_command
        )

        # input()이 ROS 실행을 막지 않도록 별도 스레드 사용
        self.input_thread = threading.Thread(
            target=self.read_command,
            daemon=True
        )
        self.input_thread.start()

        self.get_logger().info(
            f"Publishing Twist commands to {self.cmd_vel_topic}"
        )
        self.get_logger().info(
            "w: 전진, s: 후진, a/d: 전진 좌/우회전, "
            "z/v: 후진 좌/우회전, x: 정지, q: 종료"
        )

    def publish_command(self):
        """watchdog이 만료되지 않도록 현재 이동 명령을 반복 발행한다."""
        self.publisher.publish(self.current_command)

    def read_command(self):
        """표준 입력에서 이동 명령을 읽는다."""
        terminal_settings = None
        raw_mode = sys.stdin.isatty() and termios is not None and tty is not None
        if raw_mode:
            try:
                terminal_settings = termios.tcgetattr(sys.stdin)
                tty.setcbreak(sys.stdin.fileno())
                print("키를 누르면 즉시 동작합니다. 종료: q")
            except (OSError, ValueError):
                raw_mode = False

        try:
            while self.running and rclpy.ok():
                if raw_mode:
                    readable, _, _ = select.select([sys.stdin], [], [], 0.1)
                    if not readable:
                        continue
                    key = sys.stdin.read(1).strip().lower()
                else:
                    try:
                        key = input("명령 입력 > ").strip().lower()
                    except EOFError:
                        key = "q"

                command = Twist()

                if key == "w":
                    command.linear.x = self.linear_speed
                    message = "전진"

                elif key == "s":
                    command.linear.x = -self.linear_speed
                    message = "후진"

                elif key == "a":
                    command.linear.x = self.linear_speed
                    command.angular.z = self.angular_speed
                    message = "전진 좌회전"

                elif key == "d":
                    command.linear.x = self.linear_speed
                    command.angular.z = -self.angular_speed
                    message = "전진 우회전"

                elif key == "z":
                    command.linear.x = -self.linear_speed
                    command.angular.z = -self.angular_speed
                    message = "후진 좌회전"

                elif key == "v":
                    command.linear.x = -self.linear_speed
                    command.angular.z = self.angular_speed
                    message = "후진 우회전"

                elif key == "x":
                    message = "정지"

                elif key == "q":
                    self.current_command = Twist()
                    self.publisher.publish(self.current_command)

                    self.running = False
                    self.get_logger().info("제어 노드를 종료합니다.")
                    rclpy.shutdown()
                    return

                else:
                    print("w, s, a, d, z, v, x, q 중 하나를 입력하세요.")
                    continue

                self.current_command = command
                self.get_logger().info(message)
        finally:
            if terminal_settings is not None:
                termios.tcsetattr(sys.stdin, termios.TCSADRAIN, terminal_settings)


def main(args=None):
    """키보드 제어 노드를 실행하고 종료 시 정지 명령을 보낸다."""
    rclpy.init(args=args)

    node = KeyboardController()

    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.running = False
        if node.input_thread.is_alive():
            node.input_thread.join(timeout=0.3)

        if rclpy.ok():
            stop_command = Twist()
            node.publisher.publish(stop_command)
            rclpy.shutdown()

        node.destroy_node()


if __name__ == "__main__":
    main()
