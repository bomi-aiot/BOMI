"""백엔드 MQTT와 로봇 내부 ROS 2 토픽을 잇는 통역 브릿지 노드다.

이 노드는 백엔드가 발행하는 로봇 명령(MQTT)을 구독해 로봇 내부 동작으로
전달하고, 그 결과와 상태를 다시 MQTT로 백엔드에 발행하는 통역 역할만 담당한다.

현재 파일은 스캐폴드 단계로, 노드가 정상적으로 기동하는지만 확인한다.
다음 단계에서 아래 책임을 순차적으로 구현한다.

* ``bomi/v1/robot/{id}/commands`` 구독과 메시지 계약 검증
* NAVIGATE / SPEAK / CANCEL 명령을 주행 실행 경계로 전달
* 결과를 ``.../results`` 로, 상태를 ``.../status`` 로 발행 (scenarioId echo-back 포함)

주행 실행은 별도의 ``RobotDriver`` 경계 뒤로 격리한다. 지금은 Mock 구현을
주입하고, 로봇 하드웨어와 Nav2가 준비되면 실물 구현으로 교체한다.
"""

import rclpy
from rclpy.node import Node


class MqttBridgeNode(Node):
    """백엔드 MQTT와 로봇 ROS 2 토픽 사이의 통역을 담당하는 노드다."""

    def __init__(self) -> None:
        super().__init__("mqtt_bridge")
        self.get_logger().info("MQTT bridge node started (scaffold).")


def main(args=None) -> None:
    """브릿지 노드를 초기화하고 종료 시 자원을 정리한다."""
    rclpy.init(args=args)
    node = MqttBridgeNode()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
