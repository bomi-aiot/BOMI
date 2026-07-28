"""브릿지 코어를 실제 MQTT 브로커에 연결하는 paho-mqtt 어댑터다.

이 모듈은 "전송 계층"만 담당한다. 브로커 연결, 명령 토픽 구독, 수신 메시지를
브릿지 코어(:class:`MqttBridge`)로 전달, 코어가 만든 결과를 브로커로 발행하는
배선만 한다. 명령 해석과 결과 생성 같은 규칙은 코어에 있으므로 이 어댑터는 얇다.

계약상 인바운드/아웃바운드 모두 QoS 1, retain=false를 사용한다(백엔드가 이를
요구한다). 주행 실행은 기본적으로 :class:`MockRobotDriver` 를 주입하며, 실물
전환 시 이 기본값 한 곳만 바꾸면 된다.
"""

from __future__ import annotations

import logging
import os

import paho.mqtt.client as mqtt

from bridge.mqtt_bridge import MqttBridge
from bridge.robot_driver import MockRobotDriver, RobotDriver

logger = logging.getLogger(__name__)

DEFAULT_QOS = 1


class MqttBridgeRunner:
    """paho-mqtt 클라이언트와 브릿지 코어를 연결해 구동하는 러너다."""

    def __init__(
        self,
        robot_id: str,
        host: str,
        port: int,
        *,
        driver: RobotDriver | None = None,
        username: str | None = None,
        password: str | None = None,
        client_id: str | None = None,
    ) -> None:
        self._robot_id = robot_id
        self._host = host
        self._port = port

        self._client = mqtt.Client(
            client_id=client_id or f"bomi-robot-bridge-{robot_id}",
            protocol=mqtt.MQTTv311,
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        )
        if username:
            self._client.username_pw_set(username, password)

        self._bridge = MqttBridge(robot_id, driver or MockRobotDriver(), self._publish)
        self._client.on_connect = self._on_connect
        self._client.on_message = self._on_message

    def _publish(self, topic: str, payload: str) -> None:
        self._client.publish(topic, payload, qos=DEFAULT_QOS, retain=False)

    def _on_connect(self, client, userdata, flags, reason_code, properties=None) -> None:
        topic = self._bridge.commands_topic
        client.subscribe(topic, qos=DEFAULT_QOS)
        logger.info("브로커 연결됨, 명령 구독: %s", topic)

    def _on_message(self, client, userdata, message) -> None:
        self._bridge.on_command(message.payload)

    def start(self) -> None:
        """브로커에 연결하고 메시지 루프를 블로킹으로 실행한다."""
        self._client.connect(self._host, self._port)
        self._client.loop_forever()

    def connect_and_loop_start(self) -> None:
        """브로커에 연결하고 백그라운드 루프를 시작한다(테스트/비블로킹용)."""
        self._client.connect(self._host, self._port)
        self._client.loop_start()

    def stop(self) -> None:
        """백그라운드 루프를 멈추고 브로커 연결을 종료한다."""
        self._client.loop_stop()
        self._client.disconnect()


def main() -> None:
    """환경변수로 설정을 읽어 브릿지 러너를 블로킹 실행한다.

    사용 환경변수: ``ROBOT_ID``, ``MQTT_BROKER_HOST``, ``MQTT_BROKER_PORT``,
    ``MQTT_USERNAME``, ``MQTT_PASSWORD``.
    """
    logging.basicConfig(level=logging.INFO)
    runner = MqttBridgeRunner(
        robot_id=os.environ.get("ROBOT_ID", "robot-01"),
        host=os.environ.get("MQTT_BROKER_HOST", "localhost"),
        port=int(os.environ.get("MQTT_BROKER_PORT", "1883")),
        username=os.environ.get("MQTT_USERNAME") or None,
        password=os.environ.get("MQTT_PASSWORD") or None,
    )
    try:
        runner.start()
    except KeyboardInterrupt:
        runner.stop()


if __name__ == "__main__":
    main()
