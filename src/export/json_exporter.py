"""
JSON 格式导出器
将时间线与冲突报告导出为机器可读的 JSON 格式
"""

import json
from datetime import datetime
from typing import List, Dict, Any
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.models import MergedTimeline, Conflict, EventGap, DeviceEvent


class JsonExporter:
    """JSON 格式导出器"""

    def __init__(self):
        """初始化导出器"""
        self.indent = 2
        self.ensure_ascii = False

    def export(
        self,
        timeline: MergedTimeline,
        conflicts: List[Conflict],
        gaps: List[EventGap],
        output_path: str
    ) -> None:
        """导出时间线为 JSON 文件

        Args:
            timeline: 合并后的时间线
            conflicts: 冲突列表
            gaps: 空白列表
            output_path: 输出文件路径
        """
        result = self._build_export_data(timeline, conflicts, gaps)

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=self.ensure_ascii, indent=self.indent)

    def _build_export_data(
        self,
        timeline: MergedTimeline,
        conflicts: List[Conflict],
        gaps: List[EventGap]
    ) -> Dict[str, Any]:
        """构建导出数据结构

        Args:
            timeline: 合并后的时间线
            conflicts: 冲突列表
            gaps: 空白列表

        Returns:
            导出数据字典
        """
        # 时间范围信息
        time_range = {}
        if timeline.start_time:
            time_range["start"] = self._format_timestamp(timeline.start_time)
            time_range["start_ms"] = timeline.start_time
        if timeline.end_time:
            time_range["end"] = self._format_timestamp(timeline.end_time)
            time_range["end_ms"] = timeline.end_time
        if timeline.start_time and timeline.end_time:
            duration_ms = timeline.end_time - timeline.start_time
            time_range["duration_minutes"] = round(duration_ms / 60000, 2)
            time_range["duration_ms"] = duration_ms

        # 按设备分组事件
        events_by_device: Dict[str, List[Dict]] = {}
        for event in timeline.events:
            device_id = event.device_id
            if device_id not in events_by_device:
                events_by_device[device_id] = []
            events_by_device[device_id].append(self._event_to_dict(event))

        # 冲突类型显示映射
        conflict_type_map = {
            "time_overlap": "时间重叠",
            "causality_violation": "因果矛盾",
            "event_gap": "事件空白",
            "time_sequence_violation": "时序跳步",
            "device_disconnected": "设备失联"
        }

        result = {
            "export_info": {
                "tool": "surgery-event-timeline",
                "version": "1.0.0",
                "export_time": datetime.now().isoformat(),
                "format": "json"
            },
            "surgery_summary": {
                "surgery_id": timeline.surgery_id,
                "device_count": timeline.device_count,
                "total_events": len(timeline.events),
                "conflict_count": len(conflicts),
                "gap_count": len(gaps)
            },
            "time_range": time_range,
            "events_by_device": events_by_device,
            "conflicts": [
                {
                    "conflict_id": c.conflict_id,
                    "conflict_type": c.conflict_type,
                    "conflict_type_display": conflict_type_map.get(c.conflict_type, c.conflict_type),
                    "device_id": c.device_id,
                    "timestamp": c.timestamp,
                    "timestamp_display": self._format_timestamp(c.timestamp) if c.timestamp else None,
                    "description": c.description,
                    "details": c.details
                }
                for c in conflicts
            ],
            "gaps": [
                {
                    "device_id": g.device_id,
                    "device_type": g.device_type.value,
                    "gap_start": g.gap_start,
                    "gap_start_display": self._format_timestamp(g.gap_start),
                    "gap_end": g.gap_end,
                    "gap_end_display": self._format_timestamp(g.gap_end),
                    "gap_duration_minutes": round(g.gap_duration / 60000, 2) if g.gap_duration else 0,
                    "gap_duration_ms": g.gap_duration,
                    "expected_duration_minutes": g.expected_duration
                }
                for g in gaps
            ],
            "raw_events": [e.to_dict() for e in timeline.events]
        }

        return result

    def _format_timestamp(self, timestamp_ms: int) -> str:
        """格式化时间戳为可读字符串

        Args:
            timestamp_ms: 毫秒级时间戳

        Returns:
            格式化的时间字符串
        """
        if not timestamp_ms:
            return ""
        dt = datetime.fromtimestamp(timestamp_ms / 1000.0)
        return dt.strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]

    def _event_to_dict(self, event: DeviceEvent) -> Dict[str, Any]:
        """将事件转换为字典

        Args:
            event: 设备事件

        Returns:
            事件字典
        """
        return {
            "device_id": event.device_id,
            "device_type": event.device_type.value,
            "timestamp": event.timestamp,
            "timestamp_display": self._format_timestamp(event.timestamp),
            "event_type": event.event_type,
            "description": event.description,
            "severity": event.severity.value if event.severity else "info"
        }

    def to_string(
        self,
        timeline: MergedTimeline,
        conflicts: List[Conflict],
        gaps: List[EventGap]
    ) -> str:
        """导出为字符串

        Args:
            timeline: 合并后的时间线
            conflicts: 冲突列表
            gaps: 空白列表

        Returns:
            JSON 字符串
        """
        result = self._build_export_data(timeline, conflicts, gaps)
        return json.dumps(result, ensure_ascii=self.ensure_ascii, indent=self.indent)