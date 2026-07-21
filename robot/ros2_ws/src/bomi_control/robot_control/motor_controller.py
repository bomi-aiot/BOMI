"""Waveshare 구동모터와 PCA9685 조향 서보를 I2C로 제어한다."""

import math

import rclpy
from geometry_msgs.msg import Twist
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node

from robot_control.car_like_drive import drive_and_steering
from robot_control.car_like_drive import speed_to_throttle
from robot_control.car_like_drive import steering_to_servo_angle

try:
    import board
    from adafruit_motor import servo as adafruit_servo
    from adafruit_pca9685 import PCA9685
except ImportError:
    board = None
    adafruit_servo = None
    PCA9685 = None


class DriveMotor:
    """Waveshare Motor Driver HAT의 DC모터 채널 한 개를 제어한다."""

    # Waveshare Motor Driver HAT의 PCA9685 채널 배치입니다.
    # 채널 1 = MA1/MA2, 채널 2 = MB1/MB2
    CHANNELS = {
        1: (0, 1, 2),  # PWMA, AIN1, AIN2
        2: (5, 3, 4),  # PWMB, BIN1, BIN2
    }

    def __init__(self, i2c, address, channel, frequency_hz, inverted=False):
        """Motor HAT의 PCA9685와 선택된 모터 채널을 초기화한다."""
        self.inverted = inverted
        self.pca = PCA9685(i2c, address=address)
        self.pca.frequency = frequency_hz
        pwm, input1, input2 = self.CHANNELS[channel]
        self.pwm = self.pca.channels[pwm]
        self.input1 = self.pca.channels[input1]
        self.input2 = self.pca.channels[input2]
        self.stop()

    def set_throttle(self, throttle):
        """-1~1 범위의 부호로 방향과 속도를 함께 지정한다."""
        throttle = max(-1.0, min(float(throttle), 1.0))
        if self.inverted:
            throttle = -throttle
        if throttle == 0.0:
            self.stop()
            return

        # 회전 방향을 바꾸기 전에 PWM을 끄면 순간적인 역전 충격을 줄일 수 있습니다.
        self.pwm.duty_cycle = 0
        if throttle > 0.0:
            self.input1.duty_cycle = 0
            self.input2.duty_cycle = 0xFFFF
        else:
            self.input1.duty_cycle = 0xFFFF
            self.input2.duty_cycle = 0
        self.pwm.duty_cycle = int(round(abs(throttle) * 0xFFFF))

    def stop(self):
        """PWM과 두 방향 신호를 모두 0으로 만들어 모터를 정지한다."""
        self.pwm.duty_cycle = 0
        self.input1.duty_cycle = 0
        self.input2.duty_cycle = 0

    def close(self):
        """종료 전 DC모터를 정지하고 PCA9685 자원을 해제한다."""
        self.stop()
        self.pca.deinit()


class SteeringServo:
    """별도 PCA9685에 연결된 MG996R 조향 서보를 제어한다."""

    def __init__(
        self,
        i2c,
        address,
        channel,
        frequency_hz,
        min_pulse_us,
        max_pulse_us,
        center_angle,
    ):
        """PCA9685 서보 채널을 50Hz로 초기화하고 조향을 중앙에 둔다."""
        self.pca = PCA9685(i2c, address=address)
        self.pca.frequency = frequency_hz
        self.servo = adafruit_servo.Servo(
            self.pca.channels[channel],
            min_pulse=min_pulse_us,
            max_pulse=max_pulse_us,
            actuation_range=180,
        )
        self.center_angle = center_angle
        self.center()

    def set_angle(self, angle):
        """보정된 0~180도 범위의 서보 각도를 출력한다."""
        self.servo.angle = angle

    def center(self):
        """앞바퀴 조향을 설정된 중앙 위치로 복귀한다."""
        self.set_angle(self.center_angle)

    def close(self):
        """조향을 중앙으로 복귀하고 PCA9685 자원을 해제한다."""
        self.center()
        self.pca.deinit()


class MotorController(Node):
    """cmd_vel을 자동차형 구동모터와 조향 서보 출력으로 변환한다."""

    def __init__(self):
        """I2C 하드웨어와 안전 watchdog을 초기화한다."""
        super().__init__("motor_controller")
        if any(
            dependency is None
            for dependency in (board, adafruit_servo, PCA9685)
        ):
            raise RuntimeError(
                "Adafruit I2C 제어 라이브러리를 찾을 수 없습니다. "
                "robot/requirements.txt의 패키지를 설치하세요."
            )

        self._declare_parameters()
        self._load_parameters()
        self._validate_parameters()

        self.i2c = board.I2C()
        self.drive_motor = None
        self.steering_servo = None
        try:
            self.drive_motor = DriveMotor(
                i2c=self.i2c,
                address=self.motor_hat_i2c_address,
                channel=self.motor_channel,
                frequency_hz=self.motor_pwm_frequency_hz,
                inverted=self.motor_inverted,
            )
            self.steering_servo = SteeringServo(
                i2c=self.i2c,
                address=self.pca9685_i2c_address,
                channel=self.servo_channel,
                frequency_hz=self.servo_frequency_hz,
                min_pulse_us=self.servo_min_pulse_us,
                max_pulse_us=self.servo_max_pulse_us,
                center_angle=self.servo_center_angle,
            )
        except Exception:
            if self.drive_motor is not None:
                self.drive_motor.stop()
            raise

        self.last_command_time = None
        self.watchdog_stopped = True
        self.subscription = self.create_subscription(
            Twist, self.cmd_vel_topic, self.on_cmd_vel, 10
        )
        watchdog_period = min(0.1, self.command_timeout_sec / 2.0)
        self.watchdog_timer = self.create_timer(watchdog_period, self.check_watchdog)

        self.get_logger().info(
            f"Waveshare Motor HAT 0x{self.motor_hat_i2c_address:02X} "
            f"channel {self.motor_channel}, "
            f"PCA9685 0x{self.pca9685_i2c_address:02X} channel "
            f"{self.servo_channel} 제어를 시작합니다."
        )

    def _declare_parameters(self):
        self.declare_parameter("cmd_vel_topic", "/cmd_vel")
        self.declare_parameter("motor_hat_i2c_address", 64)
        self.declare_parameter("motor_channel", 2)
        self.declare_parameter("motor_pwm_frequency_hz", 50)
        self.declare_parameter("motor_inverted", False)
        self.declare_parameter("max_linear_speed", 0.50)
        self.declare_parameter("min_motor_throttle", 0.20)
        self.declare_parameter("max_motor_throttle", 0.40)
        self.declare_parameter("velocity_deadband", 0.01)
        self.declare_parameter("wheelbase", 0.30)
        self.declare_parameter("max_steering_angle_deg", 30.0)
        self.declare_parameter("pca9685_i2c_address", 96)
        self.declare_parameter("servo_channel", 0)
        self.declare_parameter("servo_frequency_hz", 50)
        self.declare_parameter("servo_min_pulse_us", 600)
        self.declare_parameter("servo_max_pulse_us", 2400)
        self.declare_parameter("servo_left_angle", 60.0)
        self.declare_parameter("servo_center_angle", 90.0)
        self.declare_parameter("servo_right_angle", 120.0)
        self.declare_parameter("command_timeout_sec", 0.5)

    def _load_parameters(self):
        self.cmd_vel_topic = str(self.get_parameter("cmd_vel_topic").value)
        for name in (
            "motor_hat_i2c_address",
            "motor_channel",
            "motor_pwm_frequency_hz",
            "pca9685_i2c_address",
            "servo_channel",
            "servo_frequency_hz",
            "servo_min_pulse_us",
            "servo_max_pulse_us",
        ):
            setattr(self, name, int(self.get_parameter(name).value))
        self.motor_inverted = bool(self.get_parameter("motor_inverted").value)
        for name in (
            "max_linear_speed",
            "min_motor_throttle",
            "max_motor_throttle",
            "velocity_deadband",
            "wheelbase",
            "max_steering_angle_deg",
            "servo_left_angle",
            "servo_center_angle",
            "servo_right_angle",
            "command_timeout_sec",
        ):
            setattr(self, name, float(self.get_parameter(name).value))

    def _validate_parameters(self):
        for name, address in (
            ("Motor HAT", self.motor_hat_i2c_address),
            ("PCA9685", self.pca9685_i2c_address),
        ):
            if not 0x03 <= address <= 0x77:
                raise ValueError(f"{name} I2C 주소가 유효하지 않습니다.")
        if self.motor_hat_i2c_address == self.pca9685_i2c_address:
            raise ValueError("Motor HAT과 서보 PCA9685의 I2C 주소가 같을 수 없습니다.")
        if self.motor_channel not in DriveMotor.CHANNELS:
            raise ValueError("Waveshare Motor HAT 채널은 1(MA) 또는 2(MB)여야 합니다.")
        if not 40 <= self.motor_pwm_frequency_hz <= 1000:
            raise ValueError("Motor HAT PWM 주파수는 40~1000Hz 범위여야 합니다.")
        if not 0 <= self.servo_channel <= 15:
            raise ValueError("PCA9685 서보 채널은 0~15 범위여야 합니다.")
        if self.servo_frequency_hz != 50:
            raise ValueError("MG996R 서보 주파수는 안전을 위해 50Hz로 설정하세요.")
        if not 0 < self.servo_min_pulse_us < self.servo_max_pulse_us:
            raise ValueError("서보 pulse 범위를 확인하세요.")
        if self.command_timeout_sec <= 0.0:
            raise ValueError("명령 timeout은 양수여야 합니다.")

        max_steering = math.radians(self.max_steering_angle_deg)
        drive_and_steering(
            0.0,
            0.0,
            self.max_linear_speed,
            self.wheelbase,
            max_steering,
            self.velocity_deadband,
        )
        speed_to_throttle(
            0.0,
            self.max_linear_speed,
            self.min_motor_throttle,
            self.max_motor_throttle,
        )
        steering_to_servo_angle(
            0.0,
            max_steering,
            self.servo_left_angle,
            self.servo_center_angle,
            self.servo_right_angle,
        )

    def on_cmd_vel(self, message):
        """Twist를 Waveshare 모터 출력과 PCA9685 서보 각도로 변환한다."""
        linear = float(message.linear.x)
        angular = float(message.angular.z)
        if not math.isfinite(linear) or not math.isfinite(angular):
            self.get_logger().error("유효하지 않은 cmd_vel을 무시하고 정지합니다.")
            self.stop_vehicle()
            return

        max_steering = math.radians(self.max_steering_angle_deg)
        drive_speed, steering = drive_and_steering(
            linear,
            angular,
            self.max_linear_speed,
            self.wheelbase,
            max_steering,
            self.velocity_deadband,
        )
        throttle = speed_to_throttle(
            drive_speed,
            self.max_linear_speed,
            self.min_motor_throttle,
            self.max_motor_throttle,
        )
        servo_angle = steering_to_servo_angle(
            steering,
            max_steering,
            self.servo_left_angle,
            self.servo_center_angle,
            self.servo_right_angle,
        )

        try:
            if throttle == 0.0:
                self.drive_motor.stop()
                self.steering_servo.set_angle(servo_angle)
            else:
                self.steering_servo.set_angle(servo_angle)
                self.drive_motor.set_throttle(throttle)
        except Exception as error:
            self.drive_motor.stop()
            self.get_logger().error(f"I2C 출력 실패로 정지합니다: {error}")
            return

        self.last_command_time = self.get_clock().now()
        self.watchdog_stopped = False

    def check_watchdog(self):
        """오래된 이동 명령이 남아 있으면 차량을 정지한다."""
        if self.last_command_time is None or self.watchdog_stopped:
            return
        elapsed = (self.get_clock().now() - self.last_command_time).nanoseconds / 1e9
        if elapsed > self.command_timeout_sec:
            self.stop_vehicle()
            self.watchdog_stopped = True
            self.get_logger().warning("cmd_vel timeout: 차량을 안전 정지했습니다.")

    def stop_vehicle(self):
        """구동모터를 정지하고 앞바퀴를 중앙으로 복귀한다."""
        self.drive_motor.stop()
        try:
            self.steering_servo.center()
        except Exception as error:
            self.get_logger().error(f"조향 중앙 복귀에 실패했습니다: {error}")

    def close(self):
        """차량을 정지하고 PCA9685 자원을 정리한다."""
        try:
            self.stop_vehicle()
            self.steering_servo.close()
        finally:
            self.drive_motor.close()


def main(args=None):
    """자동차형 I2C 모터 제어 노드를 실행하고 종료 시 안전 정지한다."""
    rclpy.init(args=args)
    node = None
    try:
        node = MotorController()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.close()
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
