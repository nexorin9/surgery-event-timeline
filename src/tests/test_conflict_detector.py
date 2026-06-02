"""
设备冲突检测测试
"""

import pytest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.models import DeviceEvent, DeviceType, MergedTimeline, Conflict
from src.conflict.detector import (
    ConflictDetector,
    TimeOverlapRule,
    CausalityViolationRule,
    EventGapRule,
    TimeSequenceViolationRule,
    DeviceDisconnectedRule,
    create_detector
)


class TestTimeOverlapRule:
    """测试时间重叠冲突规则"""

    def test_no_overlap(self):
        """测试无重叠情况"""
        rule = TimeOverlapRule(overlap_threshold_ms=1000)
        base_time = 1705315800000

        events = [
            DeviceEvent(
                device_id="monitor_01",
                device_type=DeviceType.MONITOR,
                timestamp=base_time,
                event_type="heart_rate",
                description="心率: 75"
            ),
            DeviceEvent(
                device_id="monitor_01",
                device_type=DeviceType.MONITOR,
                timestamp=base_time + 2000,  # 间隔2秒，无重叠
                event_type="blood_pressure",
                description="血压: 120/80"
            ),
        ]

        timeline = MergedTimeline(
            surgery_id="test",
            events=events,
            start_time=base_time,
            end_time=base_time + 2000
        )

        conflicts = rule.detect(timeline)
        assert len(conflicts) == 0

    def test_with_overlap(self):
        """测试有重叠情况"""
        rule = TimeOverlapRule(overlap_threshold_ms=1000)
        base_time = 1705315800000

        events = [
            DeviceEvent(
                device_id="monitor_01",
                device_type=DeviceType.MONITOR,
                timestamp=base_time,
                event_type="heart_rate",
                description="心率: 75"
            ),
            DeviceEvent(
                device_id="monitor_01",
                device_type=DeviceType.MONITOR,
                timestamp=base_time + 500,  # 间隔500ms，小于1秒阈值
                event_type="blood_pressure",
                description="血压: 120/80"
            ),
        ]

        timeline = MergedTimeline(
            surgery_id="test",
            events=events,
            start_time=base_time,
            end_time=base_time + 500
        )

        conflicts = rule.detect(timeline)
        assert len(conflicts) == 1
        assert conflicts[0].conflict_type == "time_overlap"


class TestEventGapRule:
    """测试事件空白规则"""

    def test_no_gap(self):
        """测试无空白情况"""
        rule = EventGapRule(gap_threshold_minutes=5)
        base_time = 1705315800000

        events = [
            DeviceEvent(
                device_id="monitor_01",
                device_type=DeviceType.MONITOR,
                timestamp=base_time,
                event_type="heart_rate",
                description="心率: 75"
            ),
            DeviceEvent(
                device_id="monitor_01",
                device_type=DeviceType.MONITOR,
                timestamp=base_time + 60000,  # 间隔1分钟
                event_type="heart_rate",
                description="心率: 76"
            ),
        ]

        timeline = MergedTimeline(
            surgery_id="test",
            events=events,
            start_time=base_time,
            end_time=base_time + 60000
        )

        conflicts = rule.detect(timeline)
        assert len(conflicts) == 0

    def test_with_gap(self):
        """测试有空白情况"""
        rule = EventGapRule(gap_threshold_minutes=5)
        base_time = 1705315800000

        events = [
            DeviceEvent(
                device_id="monitor_01",
                device_type=DeviceType.MONITOR,
                timestamp=base_time,
                event_type="heart_rate",
                description="心率: 75"
            ),
            DeviceEvent(
                device_id="monitor_01",
                device_type=DeviceType.MONITOR,
                timestamp=base_time + 600000,  # 间隔10分钟，超过5分钟阈值
                event_type="heart_rate",
                description="心率: 80"
            ),
        ]

        timeline = MergedTimeline(
            surgery_id="test",
            events=events,
            start_time=base_time,
            end_time=base_time + 600000
        )

        conflicts = rule.detect(timeline)
        assert len(conflicts) == 1
        assert conflicts[0].conflict_type == "event_gap"


class TestTimeSequenceViolationRule:
    """测试时序跳步规则"""

    def test_correct_sequence(self):
        """测试正确时序"""
        rule = TimeSequenceViolationRule()
        base_time = 1705315800000

        events = [
            DeviceEvent(
                device_id="anesthesia_01",
                device_type=DeviceType.ANESTHESIA,
                timestamp=base_time,
                event_type="anesthesia_induction",
                description="麻醉诱导"
            ),
            DeviceEvent(
                device_id="robot_01",
                device_type=DeviceType.ROBOT,
                timestamp=base_time + 300000,
                event_type="surgery_start",
                description="手术开始"
            ),
            DeviceEvent(
                device_id="robot_01",
                device_type=DeviceType.ROBOT,
                timestamp=base_time + 600000,
                event_type="surgery_end",
                description="手术结束"
            ),
        ]

        timeline = MergedTimeline(
            surgery_id="test",
            events=events,
            start_time=base_time,
            end_time=base_time + 600000
        )

        conflicts = rule.detect(timeline)
        assert len(conflicts) == 0

    def test_sequence_violation(self):
        """测试时序跳步"""
        rule = TimeSequenceViolationRule()
        base_time = 1705315800000

        events = [
            DeviceEvent(
                device_id="robot_01",
                device_type=DeviceType.ROBOT,
                timestamp=base_time,
                event_type="surgery_start",  # 手术开始先于麻醉诱导
                description="手术开始"
            ),
            DeviceEvent(
                device_id="anesthesia_01",
                device_type=DeviceType.ANESTHESIA,
                timestamp=base_time + 60000,
                event_type="anesthesia_induction",
                description="麻醉诱导"
            ),
        ]

        timeline = MergedTimeline(
            surgery_id="test",
            events=events,
            start_time=base_time,
            end_time=base_time + 60000
        )

        conflicts = rule.detect(timeline)
        assert len(conflicts) == 1
        assert conflicts[0].conflict_type == "time_sequence_violation"


class TestConflictDetector:
    """测试冲突检测器"""

    def test_detect_all(self):
        """测试检测所有冲突"""
        detector = create_detector()
        base_time = 1705315800000

        events = [
            DeviceEvent(
                device_id="monitor_01",
                device_type=DeviceType.MONITOR,
                timestamp=base_time,
                event_type="heart_rate",
                description="心率: 75"
            ),
            DeviceEvent(
                device_id="monitor_01",
                device_type=DeviceType.MONITOR,
                timestamp=base_time + 500,  # 重叠
                event_type="blood_pressure",
                description="血压: 120/80"
            ),
        ]

        timeline = MergedTimeline(
            surgery_id="test",
            events=events,
            start_time=base_time,
            end_time=base_time + 500
        )

        conflicts = detector.detect_all(timeline)
        assert len(conflicts) >= 1  # 至少有时间重叠

    def test_detect_by_rule(self):
        """测试按规则检测"""
        detector = create_detector()
        base_time = 1705315800000

        events = [
            DeviceEvent(
                device_id="monitor_01",
                device_type=DeviceType.MONITOR,
                timestamp=base_time,
                event_type="heart_rate",
                description="心率: 75"
            ),
            DeviceEvent(
                device_id="monitor_01",
                device_type=DeviceType.MONITOR,
                timestamp=base_time + 500,
                event_type="blood_pressure",
                description="血压: 120/80"
            ),
        ]

        timeline = MergedTimeline(
            surgery_id="test",
            events=events,
            start_time=base_time,
            end_time=base_time + 500
        )

        conflicts = detector.detect_by_rule(timeline, "time_overlap")
        assert len(conflicts) == 1

    def test_custom_config(self):
        """测试自定义配置"""
        config = {
            "time_overlap_threshold_ms": 2000,  # 2秒阈值
            "causality_window_ms": 180000,  # 3分钟
            "event_gap_threshold_minutes": 10  # 10分钟
        }
        detector = ConflictDetector(config=config)
        assert detector.rules[0].overlap_threshold_ms == 2000


class TestDeviceDisconnectedRule:
    """测试设备失联检测规则"""

    def test_no_disconnection(self):
        """测试无设备失联情况"""
        rule = DeviceDisconnectedRule(expected_devices=["anesthesia", "monitor"])
        base_time = 1705315800000

        events = [
            DeviceEvent(
                device_id="anesthesia_01",
                device_type=DeviceType.ANESTHESIA,
                timestamp=base_time,
                event_type="anesthesia_induction",
                description="麻醉诱导"
            ),
            DeviceEvent(
                device_id="monitor_01",
                device_type=DeviceType.MONITOR,
                timestamp=base_time,
                event_type="heart_rate",
                description="心率: 75"
            ),
        ]

        timeline = MergedTimeline(
            surgery_id="test",
            events=events,
            start_time=base_time,
            end_time=base_time + 600000
        )

        conflicts = rule.detect(timeline)
        assert len(conflicts) == 0

    def test_with_disconnection(self):
        """测试有设备失联情况"""
        rule = DeviceDisconnectedRule(expected_devices=["anesthesia", "monitor", "infusion_pump", "robot"])
        base_time = 1705315800000

        # 只记录了 monitor 的事件
        events = [
            DeviceEvent(
                device_id="monitor_01",
                device_type=DeviceType.MONITOR,
                timestamp=base_time,
                event_type="heart_rate",
                description="心率: 75"
            ),
        ]

        timeline = MergedTimeline(
            surgery_id="test_surgery",
            events=events,
            start_time=base_time,
            end_time=base_time + 600000
        )

        conflicts = rule.detect(timeline)
        assert len(conflicts) == 3  # anesthesia, infusion_pump, robot 失联
        device_ids = [c.device_id for c in conflicts]
        assert "anesthesia" in device_ids
        assert "infusion_pump" in device_ids
        assert "robot" in device_ids

    def test_disconnection_rule_in_detector(self):
        """测试设备失联规则在冲突检测器中正常工作"""
        config = {
            "expected_devices": ["anesthesia", "monitor", "infusion_pump"]
        }
        detector = ConflictDetector(config=config)
        base_time = 1705315800000

        events = [
            DeviceEvent(
                device_id="monitor_01",
                device_type=DeviceType.MONITOR,
                timestamp=base_time,
                event_type="heart_rate",
                description="心率: 75"
            ),
        ]

        timeline = MergedTimeline(
            surgery_id="test",
            events=events,
            start_time=base_time,
            end_time=base_time + 600000
        )

        conflicts = detector.detect_all(timeline)
        # 应该有 monitor 的冲突和 anesthesia、infusion_pump 的失联
        assert len(conflicts) >= 2
        disconnected_conflicts = [c for c in conflicts if c.conflict_type == "device_disconnected"]
        assert len(disconnected_conflicts) == 2


class TestCreateDetector:
    """测试工厂函数"""

    def test_create_detector(self):
        """测试创建检测器"""
        detector = create_detector()
        assert isinstance(detector, ConflictDetector)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])