"""자동차형 구동 명령과 조향 서보 각도를 계산한다."""

import math


def drive_and_steering(
    linear,
    angular,
    max_linear_speed,
    wheelbase,
    max_steering_angle,
    velocity_deadband,
):
    """Twist를 구동 속도와 앞바퀴 조향각으로 변환한다."""
    values = (
        linear,
        angular,
        max_linear_speed,
        wheelbase,
        max_steering_angle,
        velocity_deadband,
    )
    if not all(math.isfinite(value) for value in values):
        raise ValueError("주행 설정과 명령은 유한한 값이어야 합니다.")
    if max_linear_speed <= 0.0 or wheelbase <= 0.0:
        raise ValueError("최대 속도와 축간거리는 양수여야 합니다.")
    if not 0.0 < max_steering_angle < math.pi / 2.0:
        raise ValueError("최대 조향각은 0도 초과 90도 미만이어야 합니다.")
    if velocity_deadband < 0.0:
        raise ValueError("속도 deadband는 0 이상이어야 합니다.")

    drive_speed = max(-max_linear_speed, min(linear, max_linear_speed))
    if abs(drive_speed) <= velocity_deadband:
        drive_speed = 0.0
        if angular > 0.0:
            return drive_speed, max_steering_angle
        if angular < 0.0:
            return drive_speed, -max_steering_angle
        return drive_speed, 0.0

    steering = math.atan(wheelbase * angular / drive_speed)
    steering = max(-max_steering_angle, min(steering, max_steering_angle))
    return drive_speed, steering


def speed_to_throttle(speed, max_linear_speed, min_throttle, max_throttle):
    """구동 선속도를 -1~1 범위의 모터 throttle 값으로 변환한다."""
    values = (speed, max_linear_speed, min_throttle, max_throttle)
    if not all(math.isfinite(value) for value in values):
        raise ValueError("throttle 설정은 유한한 값이어야 합니다.")
    if max_linear_speed <= 0.0:
        raise ValueError("max_linear_speed는 양수여야 합니다.")
    if not 0.0 <= min_throttle <= max_throttle <= 1.0:
        raise ValueError("throttle은 0~1 범위여야 합니다.")
    if speed == 0.0:
        return 0.0

    ratio = min(abs(speed) / max_linear_speed, 1.0)
    throttle = min_throttle + ratio * (max_throttle - min_throttle)
    return math.copysign(throttle, speed)


def steering_to_servo_angle(
    steering,
    max_steering_angle,
    servo_left_angle,
    servo_center_angle,
    servo_right_angle,
):
    """부호가 있는 조향각을 보정된 서보 각도로 변환한다."""
    values = (
        steering,
        max_steering_angle,
        servo_left_angle,
        servo_center_angle,
        servo_right_angle,
    )
    if not all(math.isfinite(value) for value in values):
        raise ValueError("서보 설정은 유한한 값이어야 합니다.")
    if max_steering_angle <= 0.0:
        raise ValueError("max_steering_angle은 양수여야 합니다.")
    if not all(0.0 <= angle <= 180.0 for angle in values[2:]):
        raise ValueError("서보 각도는 0~180도 범위여야 합니다.")

    ratio = min(abs(steering) / max_steering_angle, 1.0)
    target = servo_left_angle if steering > 0.0 else servo_right_angle
    if steering == 0.0:
        return servo_center_angle
    return servo_center_angle + ratio * (target - servo_center_angle)
