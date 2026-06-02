"""
报告导出功能测试
"""

import pytest
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.models import (
    MergedTimeline, DeviceEvent, DeviceType, Conflict,
    EventGap, EventSeverity
)
from src.export.json_exporter import JsonExporter
from src.export.text_exporter import TextExporter


def create_sample_timeline():
    """创建测试用时间线"""
    timeline = MergedTimeline(
        surgery_id="test_surgery_001",
        device_count=2
    )

    # 添加事件
    events = [
        DeviceEvent(
            device_id="monitor_01",
            device_type=DeviceType.MONITOR,
            timestamp=1000000000000,
            event_type="heart_rate",
            description="心率: 75 bpm",
            severity=EventSeverity.INFO
        ),
        DeviceEvent(
            device_id="monitor_01",
            device_type=DeviceType.MONITOR,
            timestamp=1000000005000,
            event_type="blood_pressure",
            description="血压: 120/80 mmHg",
            severity=EventSeverity.INFO
        ),
        DeviceEvent(
            device_id="anesthesia_01",
            device_type=DeviceType.ANESTHESIA,
            timestamp=1000000010000,
            event_type="anesthesia_induction",
            description="麻醉诱导开始",
            severity=EventSeverity.INFO
        ),
    ]

    for event in events:
        timeline.add_event(event)

    timeline.start_time = 1000000000000
    timeline.end_time = 1000000010000

    return timeline


def create_sample_conflicts():
    """创建测试用冲突列表"""
    return [
        Conflict(
            conflict_id="TO_monitor_01_0",
            conflict_type="time_overlap",
            device_id="monitor_01",
            timestamp=1000000001000,
            description="时间重叠冲突",
            details={"gap_ms": 500}
        ),
        Conflict(
            conflict_id="TS_0",
            conflict_type="time_sequence_violation",
            device_id="anesthesia_01",
            timestamp=1000000005000,
            description="时序跳步: surgery_start 发生在 anesthesia_induction 之前",
            details={
                "prerequisite_event": "anesthesia_induction",
                "subsequent_event": "surgery_start"
            }
        )
    ]


def create_sample_gaps():
    """创建测试用空白列表"""
    return [
        EventGap(
            device_id="monitor_01",
            device_type=DeviceType.MONITOR,
            gap_start=1000000001000,
            gap_end=1000000010000,
            expected_duration=5
        )
    ]


class TestJsonExporter:
    """JSON导出器测试"""

    def test_export_creates_file(self):
        """测试导出文件创建"""
        timeline = create_sample_timeline()
        conflicts = create_sample_conflicts()
        gaps = create_sample_gaps()

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            output_path = f.name

        try:
            exporter = JsonExporter()
            exporter.export(timeline, conflicts, gaps, output_path)

            assert os.path.exists(output_path)
            assert os.path.getsize(output_path) > 0
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_export_content_structure(self):
        """测试导出内容结构"""
        timeline = create_sample_timeline()
        conflicts = create_sample_conflicts()
        gaps = create_sample_gaps()

        exporter = JsonExporter()
        content = exporter.to_string(timeline, conflicts, gaps)

        data = json.loads(content)

        assert "export_info" in data
        assert "surgery_summary" in data
        assert "time_range" in data
        assert "events_by_device" in data
        assert "conflicts" in data
        assert "gaps" in data
        assert "raw_events" in data

    def test_surgery_summary_fields(self):
        """测试手术摘要字段"""
        timeline = create_sample_timeline()
        conflicts = create_sample_conflicts()
        gaps = create_sample_gaps()

        exporter = JsonExporter()
        content = exporter.to_string(timeline, conflicts, gaps)

        data = json.loads(content)
        summary = data["surgery_summary"]

        assert summary["surgery_id"] == "test_surgery_001"
        assert summary["device_count"] == 2
        assert summary["total_events"] == 3
        assert summary["conflict_count"] == 2
        assert summary["gap_count"] == 1

    def test_conflicts_have_display_type(self):
        """测试冲突包含显示类型"""
        timeline = create_sample_timeline()
        conflicts = create_sample_conflicts()
        gaps = []

        exporter = JsonExporter()
        content = exporter.to_string(timeline, conflicts, gaps)

        data = json.loads(content)

        for conflict in data["conflicts"]:
            assert "conflict_type_display" in conflict
            assert conflict["conflict_type_display"] in ["时间重叠", "因果矛盾", "事件空白", "时序跳步", "设备失联"]

    def test_timestamp_display_format(self):
        """测试时间戳显示格式"""
        timeline = create_sample_timeline()
        conflicts = []
        gaps = []

        exporter = JsonExporter()
        content = exporter.to_string(timeline, conflicts, gaps)

        data = json.loads(content)

        # 检查第一个事件的时间戳显示格式
        monitor_events = data["events_by_device"]["monitor_01"]
        assert len(monitor_events) > 0
        assert "timestamp_display" in monitor_events[0]
        # 格式应为 YYYY-MM-DD HH:MM:SS.mmm
        assert "." in monitor_events[0]["timestamp_display"]


class TestTextExporter:
    """文本导出器测试"""

    def test_export_creates_file(self):
        """测试导出文件创建"""
        timeline = create_sample_timeline()
        conflicts = create_sample_conflicts()
        gaps = create_sample_gaps()

        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            output_path = f.name

        try:
            exporter = TextExporter()
            exporter.export(timeline, conflicts, gaps, output_path)

            assert os.path.exists(output_path)
            assert os.path.getsize(output_path) > 0
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_generate_contains_sections(self):
        """测试生成内容包含各部分"""
        timeline = create_sample_timeline()
        conflicts = create_sample_conflicts()
        gaps = create_sample_gaps()

        exporter = TextExporter()
        content = exporter.generate(timeline, conflicts, gaps)

        assert "手术室多设备日志时间线报告" in content
        assert "【基本信息】" in content
        assert "【冲突详情】" in content
        assert "【空白时段详情】" in content
        assert "【事件时间线】" in content

    def test_generate_contains_surgery_info(self):
        """测试生成内容包含手术信息"""
        timeline = create_sample_timeline()
        conflicts = []
        gaps = []

        exporter = TextExporter()
        content = exporter.generate(timeline, conflicts, gaps)

        assert "test_surgery_001" in content
        assert "事件总数: 3" in content
        assert "涉及设备数: 2" in content

    def test_generate_contains_conflict_details(self):
        """测试生成内容包含冲突详情"""
        timeline = create_sample_timeline()
        conflicts = create_sample_conflicts()
        gaps = []

        exporter = TextExporter()
        content = exporter.generate(timeline, conflicts, gaps)

        assert "时间重叠" in content
        assert "时序跳步" in content
        assert "TO_monitor_01_0" in content

    def test_generate_no_conflicts_message(self):
        """测试无冲突时显示正确消息"""
        timeline = create_sample_timeline()
        conflicts = []
        gaps = []

        exporter = TextExporter()
        content = exporter.generate(timeline, conflicts, gaps)

        assert "未检测到冲突" in content

    def test_line_width(self):
        """测试行宽"""
        exporter = TextExporter()
        assert exporter.line_width == 80


if __name__ == "__main__":
    pytest.main([__file__, "-v"])