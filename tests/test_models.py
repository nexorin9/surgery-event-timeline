"""
设备事件数据模型测试
"""

import pytest
from datetime import datetime
from src.models import (
    DeviceType, EventSeverity, DeviceEvent,
    Conflict, EventGap, MergedTimeline, DeviceDisconnection
)


class TestDeviceType:
    """DeviceType枚举测试"""

    def test_device_type_values(self):
        """测试设备类型枚举值"""
        assert DeviceType.ANESTHESIA.value == "anesthesia"
        assert DeviceType.MONITOR.value == "monitor"
        assert DeviceType.INFUSION_PUMP.value == "infusion_pump"
        assert DeviceType.ROBOT.value == "robot"

    def test_device_type_count(self):
        """测试设备类型数量"""
        assert len(DeviceType) == 4


class TestEventSeverity:
    """EventSeverity枚举测试"""

    def test_severity_values(self):
        """测试严重程度枚举值"""
        assert EventSeverity.INFO.value == "info"
        assert EventSeverity.WARNING.value == "warning"
        assert EventSeverity.CONFLICT.value == "conflict"
        assert EventSeverity.ERROR.value == "error"

    def test_severity_count(self):
        """测试严重程度数量"""
        assert len(EventSeverity) == 4


class TestDeviceEvent:
    """DeviceEvent数据类测试"""

    def test_create_device_event(self):
        """测试创建设备事件"""
        event = DeviceEvent(
            device_id="ANESTHESIA_001",
            device_type=DeviceType.ANESTHESIA,
            timestamp=1609459200000,
            event_type="induction",
            description="麻醉诱导开始"
        )
        assert event.device_id == "ANESTHESIA_001"
        assert event.device_type == DeviceType.ANESTHESIA
        assert event.timestamp == 1609459200000
        assert event.event_type == "induction"
        assert event.description == "麻醉诱导开始"
        assert event.severity == EventSeverity.INFO

    def test_device_event_with_raw_payload(self):
        """测试带原始负载的设备事件"""
        payload = {"drug_name": "丙泊酚", "dose": "200mg"}
        event = DeviceEvent(
            device_id="ANESTHESIA_001",
            device_type=DeviceType.ANESTHESIA,
            timestamp=1609459200000,
            event_type="drug_admin",
            description="给药",
            raw_payload=payload
        )
        assert event.raw_payload == payload

    def test_device_event_empty_device_id_raises(self):
        """测试空device_id抛出异常"""
        with pytest.raises(ValueError):
            DeviceEvent(
                device_id="",
                device_type=DeviceType.ANESTHESIA,
                timestamp=1609459200000,
                event_type="test",
                description="test"
            )

    def test_device_event_negative_timestamp_raises(self):
        """测试负时间戳抛出异常"""
        with pytest.raises(ValueError):
            DeviceEvent(
                device_id="ANESTHESIA_001",
                device_type=DeviceType.ANESTHESIA,
                timestamp=-1,
                event_type="test",
                description="test"
            )

    def test_device_event_datetime_property(self):
        """测试datetime属性转换"""
        event = DeviceEvent(
            device_id="ANESTHESIA_001",
            device_type=DeviceType.ANESTHESIA,
            timestamp=1609459200000,
            event_type="test",
            description="test"
        )
        dt = event.datetime
        assert isinstance(dt, datetime)
        assert dt.year == 2021

    def test_device_event_to_dict(self):
        """测试转换为字典"""
        event = DeviceEvent(
            device_id="ANESTHESIA_001",
            device_type=DeviceType.ANESTHESIA,
            timestamp=1609459200000,
            event_type="induction",
            description="麻醉诱导"
        )
        d = event.to_dict()
        assert d["device_id"] == "ANESTHESIA_001"
        assert d["device_type"] == "anesthesia"
        assert d["timestamp"] == 1609459200000
        assert d["event_type"] == "induction"


class TestConflict:
    """Conflict数据类测试"""

    def test_create_conflict(self):
        """测试创建冲突"""
        conflict = Conflict(
            conflict_id="C001",
            conflict_type="time_overlap",
            device_id="ANESTHESIA_001",
            timestamp=1609459200000,
            description="设备时间重叠"
        )
        assert conflict.conflict_id == "C001"
        assert conflict.conflict_type == "time_overlap"
        assert conflict.device_id == "ANESTHESIA_001"
        assert conflict.timestamp == 1609459200000

    def test_conflict_to_dict(self):
        """测试冲突转换为字典"""
        conflict = Conflict(
            conflict_id="C001",
            conflict_type="time_overlap",
            device_id="ANESTHESIA_001",
            timestamp=1609459200000,
            description="设备时间重叠"
        )
        d = conflict.to_dict()
        assert d["conflict_id"] == "C001"
        assert d["conflict_type"] == "time_overlap"


class TestEventGap:
    """EventGap数据类测试"""

    def test_create_event_gap(self):
        """测试创建事件空白"""
        gap = EventGap(
            device_id="MONITOR_001",
            device_type=DeviceType.MONITOR,
            gap_start=1609459200000,
            gap_end=1609459500000
        )
        assert gap.device_id == "MONITOR_001"
        assert gap.gap_duration == 300000  # 5分钟

    def test_event_gap_duration(self):
        """测试空白时长计算"""
        gap = EventGap(
            device_id="MONITOR_001",
            device_type=DeviceType.MONITOR,
            gap_start=1609459200000,
            gap_end=1609459800000
        )
        assert gap.gap_duration == 600000  # 10分钟


class TestMergedTimeline:
    """MergedTimeline数据类测试"""

    def test_create_merged_timeline(self):
        """测试创建合并时间线"""
        timeline = MergedTimeline(surgery_id="S001")
        assert timeline.surgery_id == "S001"
        assert len(timeline.events) == 0
        assert len(timeline.conflicts) == 0

    def test_add_event(self):
        """测试添加事件"""
        timeline = MergedTimeline(surgery_id="S001")
        event = DeviceEvent(
            device_id="ANESTHESIA_001",
            device_type=DeviceType.ANESTHESIA,
            timestamp=1609459200000,
            event_type="test",
            description="test"
        )
        timeline.add_event(event)
        assert len(timeline.events) == 1

    def test_add_conflict(self):
        """测试添加冲突"""
        timeline = MergedTimeline(surgery_id="S001")
        conflict = Conflict(
            conflict_id="C001",
            conflict_type="test",
            device_id="DEV_001",
            timestamp=1609459200000,
            description="test"
        )
        timeline.add_conflict(conflict)
        assert len(timeline.conflicts) == 1

    def test_get_events_by_device(self):
        """测试按设备获取事件"""
        timeline = MergedTimeline(surgery_id="S001")
        event1 = DeviceEvent(
            device_id="ANESTHESIA_001",
            device_type=DeviceType.ANESTHESIA,
            timestamp=1609459200000,
            event_type="test",
            description="test"
        )
        event2 = DeviceEvent(
            device_id="MONITOR_001",
            device_type=DeviceType.MONITOR,
            timestamp=1609459300000,
            event_type="test",
            description="test"
        )
        timeline.add_event(event1)
        timeline.add_event(event2)

        anesthesia_events = timeline.get_events_by_device("ANESTHESIA_001")
        assert len(anesthesia_events) == 1
        assert anesthesia_events[0].device_id == "ANESTHESIA_001"

    def test_get_events_by_type(self):
        """测试按类型获取事件"""
        timeline = MergedTimeline(surgery_id="S001")
        event = DeviceEvent(
            device_id="ANESTHESIA_001",
            device_type=DeviceType.ANESTHESIA,
            timestamp=1609459200000,
            event_type="test",
            description="test"
        )
        timeline.add_event(event)

        events = timeline.get_events_by_type(DeviceType.ANESTHESIA)
        assert len(events) == 1
        assert events[0].device_type == DeviceType.ANESTHESIA


class TestDeviceDisconnection:
    """DeviceDisconnection数据类测试"""

    def test_create_disconnection(self):
        """测试创建设备失联"""
        disc = DeviceDisconnection(
            device_type=DeviceType.MONITOR,
            surgery_id="S001"
        )
        assert disc.device_type == DeviceType.MONITOR
        assert disc.surgery_id == "S001"

    def test_disconnection_to_dict(self):
        """测试失联转换为字典"""
        disc = DeviceDisconnection(
            device_type=DeviceType.MONITOR,
            surgery_id="S001",
            reason="无数据记录"
        )
        d = disc.to_dict()
        assert d["device_type"] == "monitor"
        assert d["surgery_id"] == "S001"
        assert d["reason"] == "无数据记录"