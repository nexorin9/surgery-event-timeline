"""
文本格式导出器
将时间线与冲突报告导出为人工可读的格式化文本
"""

from datetime import datetime
from typing import List, Dict, Any, Tuple
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.models import MergedTimeline, Conflict, EventGap, DeviceEvent


class TextExporter:
    """文本格式导出器"""

    # 冲突类型中文显示
    CONFLICT_TYPE_DISPLAY = {
        "time_overlap": "时间重叠",
        "causality_violation": "因果矛盾",
        "event_gap": "事件空白",
        "time_sequence_violation": "时序跳步",
        "device_disconnected": "设备失联"
    }

    # 设备类型中文显示
    DEVICE_TYPE_DISPLAY = {
        "anesthesia": "麻醉机",
        "monitor": "监护仪",
        "infusion_pump": "输液泵",
        "robot": "手术机器人"
    }

    def __init__(self):
        """初始化导出器"""
        self.line_width = 80
        self.separator = "=" * self.line_width

    def export(
        self,
        timeline: MergedTimeline,
        conflicts: List[Conflict],
        gaps: List[EventGap],
        output_path: str
    ) -> None:
        """导出时间线为文本文件

        Args:
            timeline: 合并后的时间线
            conflicts: 冲突列表
            gaps: 空白列表
            output_path: 输出文件路径
        """
        content = self.generate(timeline, conflicts, gaps)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(content)

    def generate(
        self,
        timeline: MergedTimeline,
        conflicts: List[Conflict],
        gaps: List[EventGap]
    ) -> str:
        """生成文本报告

        Args:
            timeline: 合并后的时间线
            conflicts: 冲突列表
            gaps: 空白列表

        Returns:
            格式化文本报告
        """
        lines = []

        # 标题
        lines.append(self.separator)
        lines.append("手术室多设备日志时间线报告".center(self.line_width))
        lines.append(self.separator)
        lines.append("")

        # 基本信息
        lines.append("【基本信息】")
        lines.append(f"  手术ID: {timeline.surgery_id}")
        lines.append(f"  涉及设备数: {timeline.device_count}")
        lines.append(f"  事件总数: {len(timeline.events)}")
        lines.append(f"  冲突数量: {len(conflicts)}")
        lines.append(f"  空白数量: {len(gaps)}")

        # 时间范围
        if timeline.start_time:
            start_str = self._format_timestamp(timeline.start_time)
            lines.append(f"  开始时间: {start_str}")
        if timeline.end_time:
            end_str = self._format_timestamp(timeline.end_time)
            lines.append(f"  结束时间: {end_str}")
        if timeline.start_time and timeline.end_time:
            duration_min = (timeline.end_time - timeline.start_time) / 60000
            lines.append(f"  手术时长: {duration_min:.1f} 分钟")

        lines.append("")

        # 冲突详情
        lines.append(self.separator)
        lines.append("【冲突详情】")
        lines.append(self.separator)

        if conflicts:
            # 按类型分组冲突
            conflicts_by_type: Dict[str, List[Conflict]] = {}
            for conflict in conflicts:
                ctype = conflict.conflict_type
                if ctype not in conflicts_by_type:
                    conflicts_by_type[ctype] = []
                conflicts_by_type[ctype].append(conflict)

            for ctype, type_conflicts in conflicts_by_type.items():
                type_display = self.CONFLICT_TYPE_DISPLAY.get(ctype, ctype)
                lines.append(f"\n  [{type_display}] ({len(type_conflicts)} 个)")
                lines.append("-" * 40)

                for conflict in type_conflicts:
                    lines.append(f"    冲突ID: {conflict.conflict_id}")
                    lines.append(f"    设备ID: {conflict.device_id}")
                    if conflict.timestamp:
                        lines.append(f"    时间: {self._format_timestamp(conflict.timestamp)}")
                    lines.append(f"    描述: {conflict.description}")
                    if conflict.details:
                        for k, v in conflict.details.items():
                            if k not in ["device_id", "prerequisite_event", "subsequent_event"]:
                                lines.append(f"      {k}: {v}")
                    lines.append("")
        else:
            lines.append("\n  未检测到冲突。")

        lines.append("")

        # 空白详情
        if gaps:
            lines.append(self.separator)
            lines.append("【空白时段详情】")
            lines.append(self.separator)

            for i, gap in enumerate(gaps, 1):
                device_display = self.DEVICE_TYPE_DISPLAY.get(gap.device_type.value, gap.device_type.value)
                lines.append(f"\n  空白 #{i}")
                lines.append("-" * 40)
                lines.append(f"    设备ID: {gap.device_id} ({device_display})")
                lines.append(f"    开始: {self._format_timestamp(gap.gap_start)}")
                lines.append(f"    结束: {self._format_timestamp(gap.gap_end)}")
                duration_min = gap.gap_duration / 60000 if gap.gap_duration else 0
                lines.append(f"    时长: {duration_min:.1f} 分钟")

            lines.append("")

        # 事件时间线（按设备分组）
        lines.append(self.separator)
        lines.append("【事件时间线】")
        lines.append(self.separator)

        # 按设备分组
        events_by_device: Dict[str, List[DeviceEvent]] = {}
        for event in timeline.events:
            device_id = event.device_id
            if device_id not in events_by_device:
                events_by_device[device_id] = []
            events_by_device[device_id].append(event)

        for device_id, events in sorted(events_by_device.items()):
            device_type_display = self.DEVICE_TYPE_DISPLAY.get(events[0].device_type.value, events[0].device_type.value)
            lines.append(f"\n  设备: {device_id} ({device_type_display})")
            lines.append(f"  事件数: {len(events)}")
            lines.append("-" * 40)

            # 按时间排序
            sorted_events = sorted(events, key=lambda e: e.timestamp)

            for event in sorted_events:
                time_str = self._format_timestamp(event.timestamp)
                severity_marker = self._get_severity_marker(event)

                # 检查是否是冲突点
                is_conflict = any(c.timestamp == event.timestamp and c.device_id == device_id for c in conflicts)
                is_gap = any(g.device_id == device_id and g.gap_start <= event.timestamp <= g.gap_end for g in gaps)

                conflict_marker = " [冲突]" if is_conflict else ""
                gap_marker = " [空白]" if is_gap else ""

                lines.append(f"    {time_str} | {event.event_type}{severity_marker}{conflict_marker}{gap_marker}")
                lines.append(f"      描述: {event.description}")

        lines.append("")
        lines.append(self.separator)
        lines.append("报告生成时间: " + datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        lines.append(self.separator)

        return "\n".join(lines)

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

    def _get_severity_marker(self, event: DeviceEvent) -> str:
        """获取严重程度标记

        Args:
            event: 设备事件

        Returns:
            严重程度标记字符串
        """
        severity = event.severity
        if severity and severity.value == "warning":
            return " [警告]"
        elif severity and severity.value == "error":
            return " [错误]"
        elif severity and severity.value == "conflict":
            return " [冲突]"
        return ""