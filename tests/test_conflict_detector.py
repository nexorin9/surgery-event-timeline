"""
设备冲突检测器测试
"""

import pytest
from src.models import (
    DeviceType, DeviceEvent, MergedTimeline, Conflict
)
from src.conflict.detector import (
    ConflictDetector, TimeOverlapRule, CausalityViolationRule,
    EventGapRule, TimeSequenceViolationRule, DeviceDisconnectedRule
)


class TestTimeOverlapRule:
    """时间重叠冲突规则测试"""

    def test_detect_overlap(self):
        """测试检测时间重叠"""
        rule = TimeOverlapRule(overlap_threshold_ms=1000)

        events = [
            DeviceEvent(
                device_id="ANESTHESIA_001",
                device_type=DeviceType.ANESTHESIA,
                timestamp=1609459200000,
                event_type="event1",
                description="事件1"
            ),
            DeviceEvent(
                device_id="ANESTHESIA_001",
                device_type=DeviceType.ANESTHESIA,
                timestamp=1609459200500,  # 500ms后，又在阈值内
                event_type="event2",
                description="事件2"
            ),
        ]

        timeline = MergedTimeline(
            surgery_id="S001",
            events=events,
            start_time=1609459200000,
            end_time=1609459300000
        )

        conflicts = rule.detect(timeline)
        assert len(conflicts) == 1
        assert conflicts[0].conflict_type == "time_overlap"

    def test_no_overlap(self):
        """测试无重叠时"""
        rule = TimeOverlapRule(overlap_threshold_ms=1000)

        events = [
            DeviceEvent(
                device_id="ANESTHESIA_001",
                device_type=DeviceType.ANESTHESIA,
                timestamp=1609459200000,
                event_type="event1",
                description="事件1"
            ),
            DeviceEvent(
                device_id="ANESTHESIA_001",
                device_type=DeviceType.ANESTHESIA,
                timestamp=1609459202000,  # 2秒后，超过阈值
                event_type="event2",
                description="事件2"
            ),
        ]

        timeline = MergedTimeline(
            surgery_id="S001",
            events=events,
            start_time=1609459200000,
            end_time=1609459300000
        )

        conflicts = rule.detect(timeline)
        assert len(conflicts) == 0


class TestEventGapRule:
    """事件空白冲突规则测试"""

    def test_detect_gap(self):
        """测试检测事件空白"""
        rule = EventGapRule(gap_threshold_minutes=5)

        events = [
            DeviceEvent(
                device_id="MONITOR_001",
                device_type=DeviceType.MONITOR,
                timestamp=1609459200000,
                event_type="event1",
                description="事件1"
            ),
            DeviceEvent(
                device_id="MONITOR_001",
                device_type=DeviceType.MONITOR,
                timestamp=1609459200000 + 10 * 60 * 1000,  # 10分钟后，超过阈值
                event_type="event2",
                description="事件2"
            ),
        ]

        timeline = MergedTimeline(
            surgery_id="S001",
            events=events,
            start_time=1609459200000,
            end_time=1609459300000
        )

        conflicts = rule.detect(timeline)
        assert len(conflicts) == 1
        assert conflicts[0].conflict_type == "event_gap"

    def test_no_gap(self):
        """测试无空白时"""
        rule = EventGapRule(gap_threshold_minutes=5)

        events = [
            DeviceEvent(
                device_id="MONITOR_001",
                device_type=DeviceType.MONITOR,
                timestamp=1609459200000,
                event_type="event1",
                description="事件1"
            ),
            DeviceEvent(
                device_id="MONITOR_001",
                device_type=DeviceType.MONITOR,
                timestamp=1609459200000 + 2 * 60 * 1000,  # 2分钟后，在阈值内
                event_type="event2",
                description="事件2"
            ),
        ]

        timeline = MergedTimeline(
            surgery_id="S001",
            events=events,
            start_time=1609459200000,
            end_time=1609459300000
        )

        conflicts = rule.detect(timeline)
        assert len(conflicts) == 0


class TestTimeSequenceViolationRule:
    """时序跳步冲突规则测试"""

    def test_detect_sequence_violation(self):
        """测试检测时序跳步"""
        rule = TimeSequenceViolationRule()

        events = [
            DeviceEvent(
                device_id="ANESTHESIA_001",
                device_type=DeviceType.ANESTHESIA,
                timestamp=1609459100000,  # 先麻醉诱导（正确顺序）
                event_type="anesthesia_induction",
                description="麻醉诱导"
            ),
            DeviceEvent(
                device_id="ANESTHESIA_001",
                device_type=DeviceType.ANESTHESIA,
                timestamp=1609459200000,  # 后手术开始
                event_type="surgery_start",
                description="手术开始"
            ),
            DeviceEvent(
                device_id="ANESTHESIA_001",
                device_type=DeviceType.ANESTHESIA,
                timestamp=1609459000000,  # 手术结束发生在手术开始之前（错误！）
                event_type="surgery_end",
                description="手术结束"
            ),
        ]

        timeline = MergedTimeline(
            surgery_id="S001",
            events=events,
            start_time=1609459000000,
            end_time=1609459300000
        )

        conflicts = rule.detect(timeline)
        assert len(conflicts) == 1
        assert conflicts[0].conflict_type == "time_sequence_violation"

    def test_no_sequence_violation(self):
        """测试无时序跳步时"""
        rule = TimeSequenceViolationRule()

        events = [
            DeviceEvent(
                device_id="ANESTHESIA_001",
                device_type=DeviceType.ANESTHESIA,
                timestamp=1609459100000,
                event_type="anesthesia_induction",  # 先麻醉诱导
                description="麻醉诱导"
            ),
            DeviceEvent(
                device_id="ANESTHESIA_001",
                device_type=DeviceType.ANESTHESIA,
                timestamp=1609459200000,  # 后手术开始
                event_type="surgery_start",
                description="手术开始"
            ),
        ]

        timeline = MergedTimeline(
            surgery_id="S001",
            events=events,
            start_time=1609459100000,
            end_time=1609459300000
        )

        conflicts = rule.detect(timeline)
        assert len(conflicts) == 0


class TestDeviceDisconnectedRule:
    """设备失联检测规则测试"""

    def test_detect_disconnected_device(self):
        """测试检测设备失联"""
        rule = DeviceDisconnectedRule(expected_devices=["anesthesia", "monitor", "infusion_pump", "robot"])

        # 只有麻醉机有记录，其他设备都失联
        events = [
            DeviceEvent(
                device_id="ANESTHESIA_001",
                device_type=DeviceType.ANESTHESIA,
                timestamp=1609459200000,
                event_type="induction",
                description="麻醉诱导"
            ),
        ]

        timeline = MergedTimeline(
            surgery_id="S001",
            events=events,
            start_time=1609459100000,
            end_time=1609459300000
        )

        conflicts = rule.detect(timeline)
        assert len(conflicts) == 3  # monitor, infusion_pump, robot 失联
        assert any(c.conflict_type == "device_disconnected" and c.device_id == "monitor" for c in conflicts)
        assert any(c.conflict_type == "device_disconnected" and c.device_id == "infusion_pump" for c in conflicts)
        assert any(c.conflict_type == "device_disconnected" and c.device_id == "robot" for c in conflicts)

    def test_no_disconnection(self):
        """测试所有设备都在线时"""
        rule = DeviceDisconnectedRule(expected_devices=["anesthesia", "monitor", "infusion_pump", "robot"])

        # 所有设备都有记录
        events = [
            DeviceEvent(
                device_id="ANESTHESIA_001",
                device_type=DeviceType.ANESTHESIA,
                timestamp=1609459200000,
                event_type="induction",
                description="麻醉诱导"
            ),
            DeviceEvent(
                device_id="MONITOR_001",
                device_type=DeviceType.MONITOR,
                timestamp=1609459200000,
                event_type="vital_sign",
                description="生命体征"
            ),
            DeviceEvent(
                device_id="INFUSION_001",
                device_type=DeviceType.INFUSION_PUMP,
                timestamp=1609459200000,
                event_type="infusion_start",
                description="输液开始"
            ),
            DeviceEvent(
                device_id="ROBOT_001",
                device_type=DeviceType.ROBOT,
                timestamp=1609459200000,
                event_type="robot_start",
                description="机器人启动"
            ),
        ]

        timeline = MergedTimeline(
            surgery_id="S001",
            events=events,
            start_time=1609459100000,
            end_time=1609459300000
        )

        conflicts = rule.detect(timeline)
        assert len(conflicts) == 0

    def test_partial_disconnection(self):
        """测试部分设备失联"""
        rule = DeviceDisconnectedRule(expected_devices=["anesthesia", "monitor", "infusion_pump", "robot"])

        # 只有麻醉机和监护仪有记录
        events = [
            DeviceEvent(
                device_id="ANESTHESIA_001",
                device_type=DeviceType.ANESTHESIA,
                timestamp=1609459200000,
                event_type="induction",
                description="麻醉诱导"
            ),
            DeviceEvent(
                device_id="MONITOR_001",
                device_type=DeviceType.MONITOR,
                timestamp=1609459200000,
                event_type="vital_sign",
                description="生命体征"
            ),
        ]

        timeline = MergedTimeline(
            surgery_id="S001",
            events=events,
            start_time=1609459100000,
            end_time=1609459300000
        )

        conflicts = rule.detect(timeline)
        assert len(conflicts) == 2  # infusion_pump, robot 失联


class TestConflictDetector:
    """冲突检测器测试"""

    def test_detector_with_disconnected_rule(self):
        """测试冲突检测器包含设备失联规则"""
        config = {
            "time_overlap_threshold_ms": 1000,
            "causality_window_ms": 120000,
            "event_gap_threshold_minutes": 5,
            "expected_devices": ["anesthesia", "monitor", "infusion_pump", "robot"]
        }

        detector = ConflictDetector(config=config)

        # 检查规则列表包含设备失联规则
        rule_names = [rule.rule_name for rule in detector.rules]
        assert "device_disconnected" in rule_names

    def test_detect_all_with_disconnection(self):
        """测试完整检测包含设备失联检测"""
        config = {
            "expected_devices": ["anesthesia", "monitor", "infusion_pump", "robot"]
        }

        detector = ConflictDetector(config=config)

        # 只有麻醉机有记录
        events = [
            DeviceEvent(
                device_id="ANESTHESIA_001",
                device_type=DeviceType.ANESTHESIA,
                timestamp=1609459200000,
                event_type="induction",
                description="麻醉诱导"
            ),
        ]

        timeline = MergedTimeline(
            surgery_id="S001",
            events=events,
            start_time=1609459100000,
            end_time=1609459300000
        )

        conflicts = detector.detect_all(timeline)
        disconnected_conflicts = [c for c in conflicts if c.conflict_type == "device_disconnected"]
        assert len(disconnected_conflicts) == 3