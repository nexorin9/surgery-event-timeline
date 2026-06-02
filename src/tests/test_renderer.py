"""
渲染器测试
验证时间线渲染输出
"""

import pytest
import sys
import os
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.models import DeviceEvent, DeviceType, MergedTimeline, Conflict, EventGap, EventSeverity
from src.render.renderer import TimelineRenderer, create_renderer


class TestTimelineRenderer:
    """测试时间线渲染器"""

    def test_renderer_initialization(self):
        """测试渲染器初始化"""
        renderer = TimelineRenderer()
        assert renderer.show_raw is False

        renderer_with_raw = TimelineRenderer(show_raw=True)
        assert renderer_with_raw.show_raw is True

    def test_render_timeline_as_text(self):
        """测试文本渲染输出"""
        # 创建测试事件
        events = [
            DeviceEvent(
                device_id="ANES_001",
                device_type=DeviceType.ANESTHESIA,
                timestamp=1609459200000,  # 2021-01-01 00:00:00
                event_type="anesthesia_induction",
                description="麻醉诱导开始",
                severity=EventSeverity.INFO
            ),
            DeviceEvent(
                device_id="MON_001",
                device_type=DeviceType.MONITOR,
                timestamp=1609459260000,  # 2021-01-01 00:01:00
                event_type="heart_rate",
                description="心率: 75 bpm",
                severity=EventSeverity.INFO
            ),
        ]

        timeline = MergedTimeline(
            surgery_id="TEST_SURGERY_001",
            events=events,
            start_time=1609459200000,
            end_time=1609459260000,
            device_count=2
        )

        renderer = TimelineRenderer()
        text_output = renderer.render_timeline_as_text(timeline, [])

        assert "TEST_SURGERY_001" in text_output
        assert "ANES_001" in text_output
        assert "MON_001" in text_output
        assert "麻醉诱导开始" in text_output

    def test_render_timeline_with_conflicts(self):
        """测试带冲突的时间线渲染"""
        events = [
            DeviceEvent(
                device_id="ANES_001",
                device_type=DeviceType.ANESTHESIA,
                timestamp=1609459200000,
                event_type="anesthesia_induction",
                description="麻醉诱导",
                severity=EventSeverity.INFO
            ),
        ]

        conflicts = [
            Conflict(
                conflict_id="TO_ANES_001_0",
                conflict_type="time_overlap",
                device_id="ANES_001",
                timestamp=1609459200000,
                description="时间重叠冲突",
                details={}
            )
        ]

        timeline = MergedTimeline(
            surgery_id="TEST_SURGERY_002",
            events=events,
            start_time=1609459200000,
            end_time=1609459200000,
            device_count=1
        )

        renderer = TimelineRenderer()
        text_output = renderer.render_timeline_as_text(timeline, conflicts)

        assert "TEST_SURGERY_002" in text_output
        assert "TO_ANES_001_0" in text_output
        assert "时间重叠" in text_output

    def test_render_timeline_with_gaps(self):
        """测试带空白的时间线渲染"""
        events = [
            DeviceEvent(
                device_id="MON_001",
                device_type=DeviceType.MONITOR,
                timestamp=1609459200000,
                event_type="heart_rate",
                description="心率: 70 bpm",
                severity=EventSeverity.INFO
            ),
            DeviceEvent(
                device_id="MON_001",
                device_type=DeviceType.MONITOR,
                timestamp=1609459320000,  # 02:00 - within gap
                event_type="heart_rate",
                description="心率: 72 bpm",
                severity=EventSeverity.INFO
            ),
            DeviceEvent(
                device_id="MON_001",
                device_type=DeviceType.MONITOR,
                timestamp=1609459500000,  # 5分钟后 - after gap
                event_type="heart_rate",
                description="心率: 74 bpm",
                severity=EventSeverity.INFO
            ),
        ]

        gaps = [
            EventGap(
                device_id="MON_001",
                device_type=DeviceType.MONITOR,
                gap_start=1609459260000,
                gap_end=1609459440000,
                expected_duration=5
            )
        ]

        timeline = MergedTimeline(
            surgery_id="TEST_SURGERY_003",
            events=events,
            start_time=1609459200000,
            end_time=1609459500000,
            device_count=1
        )

        renderer = TimelineRenderer()
        text_output = renderer.render_timeline_as_text(timeline, [], gaps)

        assert "TEST_SURGERY_003" in text_output
        # Event at 02:00 (1609459320000) is within gap (01:00-04:00)
        assert "[GAP]" in text_output

    def test_build_conflict_map(self):
        """测试冲突映射构建"""
        renderer = TimelineRenderer()

        conflicts = [
            Conflict(
                conflict_id="TO_001",
                conflict_type="time_overlap",
                device_id="ANES_001",
                timestamp=1000,
                description="冲突1",
                details={}
            ),
            Conflict(
                conflict_id="TO_002",
                conflict_type="time_overlap",
                device_id="ANES_001",
                timestamp=2000,
                description="冲突2",
                details={}
            ),
            Conflict(
                conflict_id="EG_001",
                conflict_type="event_gap",
                device_id="MON_001",
                timestamp=1500,
                description="冲突3",
                details={}
            ),
        ]

        conflict_map = renderer._build_conflict_map(conflicts)

        assert "ANES_001" in conflict_map
        assert "MON_001" in conflict_map
        assert len(conflict_map["ANES_001"]) == 2
        assert len(conflict_map["MON_001"]) == 1

    def test_build_gap_map(self):
        """测试空白映射构建"""
        renderer = TimelineRenderer()

        gaps = [
            EventGap(
                device_id="ANES_001",
                device_type=DeviceType.ANESTHESIA,
                gap_start=1000,
                gap_end=2000
            ),
            EventGap(
                device_id="MON_001",
                device_type=DeviceType.MONITOR,
                gap_start=3000,
                gap_end=4000
            ),
        ]

        gap_map = renderer._build_gap_map(gaps)

        assert "ANES_001" in gap_map
        assert "MON_001" in gap_map
        assert len(gap_map["ANES_001"]) == 1
        assert len(gap_map["MON_001"]) == 1

    def test_group_events_by_device(self):
        """测试按设备分组"""
        renderer = TimelineRenderer()

        events = [
            DeviceEvent(
                device_id="ANES_001",
                device_type=DeviceType.ANESTHESIA,
                timestamp=1000,
                event_type="event1",
                description="事件1"
            ),
            DeviceEvent(
                device_id="MON_001",
                device_type=DeviceType.MONITOR,
                timestamp=2000,
                event_type="event2",
                description="事件2"
            ),
            DeviceEvent(
                device_id="ANES_001",
                device_type=DeviceType.ANESTHESIA,
                timestamp=3000,
                event_type="event3",
                description="事件3"
            ),
        ]

        grouped = renderer._group_events_by_device(events)

        assert "ANES_001" in grouped
        assert "MON_001" in grouped
        assert len(grouped["ANES_001"]) == 2
        assert len(grouped["MON_001"]) == 1

    def test_is_event_in_gap(self):
        """测试事件是否在空白时间段内"""
        renderer = TimelineRenderer()

        gap = EventGap(
            device_id="ANES_001",
            device_type=DeviceType.ANESTHESIA,
            gap_start=1000,
            gap_end=2000
        )

        event_in_gap = DeviceEvent(
            device_id="ANES_001",
            device_type=DeviceType.ANESTHESIA,
            timestamp=1500,
            event_type="event",
            description="在空白内的事件"
        )

        event_not_in_gap = DeviceEvent(
            device_id="ANES_001",
            device_type=DeviceType.ANESTHESIA,
            timestamp=2500,
            event_type="event",
            description="不在空白内的事件"
        )

        assert renderer._is_event_in_gap(event_in_gap, [gap]) is True
        assert renderer._is_event_in_gap(event_not_in_gap, [gap]) is False

    def test_create_renderer_factory(self):
        """测试工厂函数"""
        renderer = create_renderer()
        assert isinstance(renderer, TimelineRenderer)

        renderer_with_raw = create_renderer(show_raw=True)
        assert isinstance(renderer_with_raw, TimelineRenderer)
        assert renderer_with_raw.show_raw is True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])