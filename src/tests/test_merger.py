"""
时间线合并引擎测试
"""

import pytest
import sys
import os
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.models import DeviceEvent, DeviceType, EventSeverity, MergedTimeline
from src.timeline.merger import TimelineMerger, create_merger


class TestTimelineMerger:
    """测试时间线合并器"""

    def test_normalize_timestamp_datetime(self):
        """测试datetime时间戳转换"""
        dt = datetime(2024, 1, 15, 10, 30, 0)
        result = TimelineMerger.normalize_timestamp(dt)
        expected = int(dt.timestamp() * 1000)
        assert result == expected

    def test_normalize_timestamp_milliseconds(self):
        """测试毫秒级epoch转换"""
        ms = 1705315800000  # 2024-01-15 10:30:00 UTC
        result = TimelineMerger.normalize_timestamp(ms)
        assert result == ms

    def test_normalize_timestamp_seconds(self):
        """测试秒级epoch转换"""
        sec = 1705315800  # 2024-01-15 10:30:00 UTC
        result = TimelineMerger.normalize_timestamp(sec)
        expected = int(sec * 1000)
        assert result == expected

    def test_normalize_timestamp_iso8601(self):
        """测试ISO8601字符串转换"""
        iso_str = "2024-01-15T10:30:00Z"
        result = TimelineMerger.normalize_timestamp(iso_str)
        expected = int(datetime.fromisoformat(iso_str.replace('Z', '+00:00')).timestamp() * 1000)
        assert result == expected

    def test_normalize_timestamp_invalid(self):
        """测试无效时间戳格式"""
        with pytest.raises(ValueError):
            TimelineMerger.normalize_timestamp([1, 2, 3])

    def test_deduplicate_events(self):
        """测试事件去重"""
        merger = TimelineMerger()
        base_time = 1705315800000

        event1 = DeviceEvent(
            device_id="monitor_01",
            device_type=DeviceType.MONITOR,
            timestamp=base_time,
            event_type="heart_rate",
            description="心率: 75"
        )
        event2 = DeviceEvent(
            device_id="monitor_01",
            device_type=DeviceType.MONITOR,
            timestamp=base_time,
            event_type="heart_rate",
            description="心率: 75"  # 完全相同
        )
        event3 = DeviceEvent(
            device_id="monitor_01",
            device_type=DeviceType.MONITOR,
            timestamp=base_time + 1000,
            event_type="heart_rate",
            description="心率: 76"  # 不同时间
        )

        result = merger.deduplicate_events([event1, event2, event3])
        assert len(result) == 2

    def test_merge_events_empty(self):
        """测试空事件列表合并"""
        merger = TimelineMerger()
        result = merger.merge_events([])
        assert result.surgery_id == "unknown"
        assert len(result.events) == 0
        assert result.start_time is None
        assert result.end_time is None

    def test_merge_events_normal(self):
        """测试正常事件合并"""
        merger = TimelineMerger()
        base_time = 1705315800000

        events = [
            DeviceEvent(
                device_id="monitor_01",
                device_type=DeviceType.MONITOR,
                timestamp=base_time + 3000,
                event_type="heart_rate",
                description="心率: 75"
            ),
            DeviceEvent(
                device_id="anesthesia_01",
                device_type=DeviceType.ANESTHESIA,
                timestamp=base_time,
                event_type="induction",
                description="麻醉诱导开始"
            ),
            DeviceEvent(
                device_id="monitor_01",
                device_type=DeviceType.MONITOR,
                timestamp=base_time + 1000,
                event_type="blood_pressure",
                description="血压: 120/80"
            ),
        ]

        result = merger.merge_events(events)

        assert len(result.events) == 3
        assert result.start_time == base_time
        assert result.end_time == base_time + 3000
        assert result.events[0].event_type == "induction"
        assert result.events[1].event_type == "blood_pressure"
        assert result.events[2].event_type == "heart_rate"

    def test_merge_events_updates_device_count(self):
        """测试合并后设备数量统计"""
        merger = TimelineMerger()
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
                device_id="anesthesia_01",
                device_type=DeviceType.ANESTHESIA,
                timestamp=base_time + 1000,
                event_type="induction",
                description="麻醉诱导"
            ),
            DeviceEvent(
                device_id="monitor_01",  # 重复设备ID
                device_type=DeviceType.MONITOR,
                timestamp=base_time + 2000,
                event_type="spo2",
                description="血氧: 98"
            ),
        ]

        result = merger.merge_events(events)
        assert result.device_count == 2  # 2个不同设备

    def test_sort_timeline(self):
        """测试时间线排序"""
        merger = TimelineMerger()
        base_time = 1705315800000

        events = [
            DeviceEvent(
                device_id="monitor_01",
                device_type=DeviceType.MONITOR,
                timestamp=base_time + 5000,
                event_type="heart_rate",
                description="心率: 80"
            ),
            DeviceEvent(
                device_id="anesthesia_01",
                device_type=DeviceType.ANESTHESIA,
                timestamp=base_time,
                event_type="induction",
                description="麻醉诱导"
            ),
        ]

        timeline = MergedTimeline(
            surgery_id="test_surgery",
            events=events,
            start_time=base_time,
            end_time=base_time + 5000
        )

        result = merger.sort_timeline(timeline)
        assert result.events[0].event_type == "induction"
        assert result.events[1].event_type == "heart_rate"

    def test_infer_surgery_id_from_payload(self):
        """测试从事件payload推断手术ID"""
        merger = TimelineMerger()
        base_time = 1705315800000

        events = [
            DeviceEvent(
                device_id="monitor_01",
                device_type=DeviceType.MONITOR,
                timestamp=base_time,
                event_type="heart_rate",
                description="心率: 75",
                raw_payload={"surgery_id": "SURGERY_2024_001"}
            )
        ]

        result = merger.merge_events(events)
        assert result.surgery_id == "SURGERY_2024_001"

    def test_infer_surgery_id_from_timestamp(self):
        """测试从时间戳推断手术ID"""
        merger = TimelineMerger()
        base_time = 1705315800000

        events = [
            DeviceEvent(
                device_id="monitor_01",
                device_type=DeviceType.MONITOR,
                timestamp=base_time,
                event_type="heart_rate",
                description="心率: 75"
                # 无raw_payload
            )
        ]

        result = merger.merge_events(events)
        assert result.surgery_id == f"surgery_{base_time}"

    def test_merge_multiple_sources(self):
        """测试合并多个数据源"""
        merger = TimelineMerger()
        base_time = 1705315800000

        source1 = [
            DeviceEvent(
                device_id="monitor_01",
                device_type=DeviceType.MONITOR,
                timestamp=base_time,
                event_type="heart_rate",
                description="心率: 75"
            )
        ]
        source2 = [
            DeviceEvent(
                device_id="anesthesia_01",
                device_type=DeviceType.ANESTHESIA,
                timestamp=base_time + 1000,
                event_type="induction",
                description="麻醉诱导"
            )
        ]

        sources = {
            "monitor": source1,
            "anesthesia": source2
        }

        result = merger.merge_multiple_sources(sources)
        assert len(result.events) == 2
        assert result.device_count == 2


class TestCreateMerger:
    """测试合并器工厂函数"""

    def test_create_merger(self):
        """测试创建合并器"""
        merger = create_merger()
        assert isinstance(merger, TimelineMerger)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])