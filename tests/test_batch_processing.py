"""
批量处理测试
测试目录批量处理和汇总统计功能
"""

import pytest
import os
import sys
import json
import tempfile
import shutil
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.models import DeviceEvent, DeviceType, MergedTimeline, Conflict, EventGap, AggregateStats
from src.main import aggregate_stats, process_directory


class TestAggregateStats:
    """汇总统计测试"""

    def test_empty_results(self):
        """测试空结果"""
        stats = aggregate_stats([])
        assert stats.total_surgeries == 0
        assert stats.total_conflicts == 0
        assert stats.total_gaps == 0
        assert stats.device_disconnect_count == 0

    def test_single_surgery(self):
        """测试单个手术统计"""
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
            start_time=1609459200000,
            end_time=1609459800000  # 10分钟后
        )

        conflicts = []
        gaps = []

        results = [{
            "filename": "surgery1.json",
            "timeline": timeline,
            "conflicts": conflicts,
            "gaps": gaps
        }]

        stats = aggregate_stats(results)
        assert stats.total_surgeries == 1
        assert stats.total_conflicts == 0
        assert stats.duration_stats["count"] == 1
        assert stats.duration_stats["min"] == 10.0  # 10分钟
        assert stats.duration_stats["max"] == 10.0
        assert stats.duration_stats["avg"] == 10.0

    def test_multiple_surgeries(self):
        """测试多个手术统计"""
        # 手术1：60分钟
        events1 = [
            DeviceEvent(
                device_id="ANESTHESIA_001",
                device_type=DeviceType.ANESTHESIA,
                timestamp=1609459200000,
                event_type="induction",
                description="麻醉诱导"
            ),
        ]
        timeline1 = MergedTimeline(
            surgery_id="S001",
            events=events1,
            start_time=1609459200000,
            end_time=1609462800000  # 60分钟
        )
        conflicts1 = [
            Conflict(
                conflict_id="TO_001",
                conflict_type="time_overlap",
                device_id="ANESTHESIA_001",
                timestamp=1609459200000,
                description="时间重叠"
            )
        ]

        # 手术2：30分钟，有设备失联
        events2 = [
            DeviceEvent(
                device_id="MONITOR_001",
                device_type=DeviceType.MONITOR,
                timestamp=1609462800000,
                event_type="vital_sign",
                description="生命体征"
            ),
        ]
        timeline2 = MergedTimeline(
            surgery_id="S002",
            events=events2,
            start_time=1609462800000,
            end_time=1609464600000  # 30分钟
        )
        conflicts2 = [
            Conflict(
                conflict_id="DD_anesthesia",
                conflict_type="device_disconnected",
                device_id="anesthesia",
                timestamp=1609462800000,
                description="设备失联"
            )
        ]

        results = [
            {"filename": "surgery1.json", "timeline": timeline1, "conflicts": conflicts1, "gaps": []},
            {"filename": "surgery2.json", "timeline": timeline2, "conflicts": conflicts2, "gaps": []},
        ]

        stats = aggregate_stats(results)

        assert stats.total_surgeries == 2
        assert stats.total_conflicts == 2
        assert stats.total_gaps == 0
        assert stats.device_disconnect_count == 1  # 只有1个设备失联（surgery2中的anesthesia）

        # 时长统计：30分钟和60分钟
        assert stats.duration_stats["count"] == 2
        assert stats.duration_stats["min"] == 30.0
        assert stats.duration_stats["max"] == 60.0
        assert stats.duration_stats["avg"] == 45.0

        # 文件统计
        assert len(stats.file_stats) == 2
        assert stats.file_stats[0]["filename"] == "surgery1.json"
        assert stats.file_stats[0]["conflict_count"] == 1
        assert stats.file_stats[0]["device_disconnect_count"] == 0
        assert stats.file_stats[1]["filename"] == "surgery2.json"
        assert stats.file_stats[1]["device_disconnect_count"] == 1

    def test_aggregate_stats_to_dict(self):
        """测试 AggregateStats 序列化"""
        stats = AggregateStats(
            total_surgeries=2,
            total_conflicts=3,
            total_gaps=1,
            device_disconnect_count=1,
            duration_stats={"min": 30.0, "max": 60.0, "avg": 45.0, "count": 2},
            file_stats=[
                {"filename": "s1.json", "event_count": 10, "conflict_count": 2, "gap_count": 0, "device_disconnect_count": 0, "device_count": 2},
                {"filename": "s2.json", "event_count": 8, "conflict_count": 1, "gap_count": 1, "device_disconnect_count": 1, "device_count": 2}
            ]
        )

        d = stats.to_dict()
        assert d["total_surgeries"] == 2
        assert d["total_conflicts"] == 3
        assert d["device_disconnect_count"] == 1
        assert len(d["file_stats"]) == 2


class TestBatchProcessing:
    """批量处理功能测试"""

    def test_aggregate_stats_with_gaps(self):
        """测试含空白的批量统计"""
        events = [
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
            start_time=1609459200000,
            end_time=1609459800000
        )

        gaps = [
            EventGap(
                device_id="MONITOR_001",
                device_type=DeviceType.MONITOR,
                gap_start=1609459300000,
                gap_end=1609459500000,
                expected_duration=10
            )
        ]

        results = [{
            "filename": "surgery1.json",
            "timeline": timeline,
            "conflicts": [],
            "gaps": gaps
        }]

        stats = aggregate_stats(results)
        assert stats.total_gaps == 1
        assert stats.file_stats[0]["gap_count"] == 1