"""Nav2 목표 실패 후 제한된 재시도 동작을 검증한다."""

from types import SimpleNamespace
from unittest.mock import Mock

from action_msgs.msg import GoalStatus

from core.nav2_waypoint_patrol import Nav2WaypointPatrol
from core.waypoint_route import PatrolRoute, Waypoint


def test_failed_goal_schedules_retry_for_current_waypoint():
    """실패한 목표를 설정된 지연 후 같은 지점에서 재시도한다."""
    route = PatrolRoute(
        waypoints=[Waypoint("sofa", 0.0, 0.0, 0.0)],
        loop=True,
        max_goal_retries=2,
        goal_retry_delay_sec=4.0,
    )
    logger = Mock()
    timer = Mock()
    retry_callback = Mock()
    patrol = SimpleNamespace(
        route=route,
        goal_in_progress=True,
        active_goal_handle=object(),
        goal_retry_timer=None,
        get_logger=Mock(return_value=logger),
        create_timer=Mock(return_value=timer),
        _retry_current_goal=retry_callback,
    )
    future = Mock()
    future.result.return_value = SimpleNamespace(
        status=GoalStatus.STATUS_ABORTED,
    )

    Nav2WaypointPatrol._handle_goal_result(patrol, future)

    assert patrol.goal_in_progress is False
    assert patrol.active_goal_handle is None
    assert route.current().name == "sofa"
    assert route.goal_failure_count == 1
    assert patrol.goal_retry_timer is timer
    patrol.create_timer.assert_called_once_with(4.0, retry_callback)
    logger.warning.assert_called_once()


def test_failed_goal_stops_after_retry_limit():
    """재시도를 모두 소진하면 추가 타이머 없이 안전 정지한다."""
    route = PatrolRoute(
        waypoints=[Waypoint("sofa", 0.0, 0.0, 0.0)],
        loop=True,
        max_goal_retries=0,
        goal_retry_delay_sec=0.0,
    )
    logger = Mock()
    patrol = SimpleNamespace(
        route=route,
        goal_in_progress=True,
        active_goal_handle=object(),
        goal_retry_timer=None,
        get_logger=Mock(return_value=logger),
        create_timer=Mock(),
        _retry_current_goal=Mock(),
    )
    future = Mock()
    future.result.return_value = SimpleNamespace(
        status=GoalStatus.STATUS_ABORTED,
    )

    Nav2WaypointPatrol._handle_goal_result(patrol, future)

    patrol.create_timer.assert_not_called()
    logger.error.assert_called_once()
    assert route.current().name == "sofa"


def test_retry_callback_releases_timer_before_resending_goal():
    """재시도 타이머를 해제한 뒤 현재 목표를 다시 보낸다."""
    timer = Mock()
    patrol = SimpleNamespace(
        goal_retry_timer=timer,
        destroy_timer=Mock(),
        _send_current_goal=Mock(),
    )

    Nav2WaypointPatrol._retry_current_goal(patrol)

    assert patrol.goal_retry_timer is None
    timer.cancel.assert_called_once()
    patrol.destroy_timer.assert_called_once_with(timer)
    patrol._send_current_goal.assert_called_once()
