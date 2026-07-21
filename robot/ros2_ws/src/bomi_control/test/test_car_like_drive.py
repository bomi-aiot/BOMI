"""자동차형 구동 계산 테스트."""

import math

import pytest

from robot_control.car_like_drive import drive_and_steering
from robot_control.car_like_drive import speed_to_throttle
from robot_control.car_like_drive import steering_to_servo_angle


def test_forward_straight_keeps_steering_centered():
    speed, steering = drive_and_steering(0.2, 0.0, 0.5, 0.3, 0.5, 0.01)
    assert speed == pytest.approx(0.2)
    assert steering == 0.0


def test_forward_left_has_positive_steering():
    _, steering = drive_and_steering(0.2, 0.3, 0.5, 0.3, 0.5, 0.01)
    assert steering > 0.0


def test_reverse_left_uses_negative_yaw_command():
    _, steering = drive_and_steering(-0.2, -0.3, 0.5, 0.3, 0.5, 0.01)
    assert steering > 0.0


def test_zero_speed_does_not_drive_motor():
    speed, steering = drive_and_steering(0.0, 0.3, 0.5, 0.3, 0.5, 0.01)
    assert speed == 0.0
    assert steering == pytest.approx(0.5)


def test_reverse_speed_returns_negative_throttle():
    assert speed_to_throttle(-0.25, 0.5, 0.2, 0.8) == pytest.approx(-0.5)


def test_servo_uses_calibrated_left_center_right_angles():
    assert steering_to_servo_angle(0.5, 0.5, 60.0, 90.0, 120.0) == 60.0
    assert steering_to_servo_angle(0.0, 0.5, 60.0, 90.0, 120.0) == 90.0
    assert steering_to_servo_angle(-0.5, 0.5, 60.0, 90.0, 120.0) == 120.0


def test_non_finite_command_is_rejected():
    with pytest.raises(ValueError):
        drive_and_steering(math.nan, 0.0, 0.5, 0.3, 0.5, 0.01)
