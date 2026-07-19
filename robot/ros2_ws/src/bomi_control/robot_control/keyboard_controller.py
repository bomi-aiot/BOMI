import threading

import rclpy
from geometry_msgs.msg import Twist
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node


class KeyboardController(Node):

    def __init__(self):
        super().__init__("keyboard_controller")

        self.declare_parameter("cmd_vel_topic", "/turtle1/cmd_vel")
        self.declare_parameter("linear_speed", 2.0)
        self.declare_parameter("angular_speed", 2.0)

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
            "w: 전진, s: 후진, a: 좌회전, d: 우회전, x: 정지, q: 종료"
        )

    def publish_command(self):
        self.publisher.publish(self.current_command)

    def read_command(self):
        while self.running and rclpy.ok():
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
                command.angular.z = self.angular_speed
                message = "좌회전"

            elif key == "d":
                command.angular.z = -self.angular_speed
                message = "우회전"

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
                print("w, s, a, d, x, q 중 하나를 입력하세요.")
                continue

            self.current_command = command
            self.get_logger().info(message)


def main(args=None):
    rclpy.init(args=args)

    node = KeyboardController()

    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.running = False

        if rclpy.ok():
            stop_command = Twist()
            node.publisher.publish(stop_command)
            rclpy.shutdown()

        node.destroy_node()


if __name__ == "__main__":
    main()
