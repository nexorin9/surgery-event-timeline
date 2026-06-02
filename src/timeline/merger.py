"""
时间线合并引擎核心
合并多设备事件为统一时间线
"""

from typing import List, Dict, Any
from datetime import datetime
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.models import DeviceEvent, MergedTimeline, EventSeverity


class TimelineMerger:
    """时间线合并器

    负责将来自不同设备的事件合并为统一时间线，
    处理时间戳精度统一、去重、排序
    """

    def __init__(self):
        """初始化合并器"""
        self.events: List[DeviceEvent] = []

    @staticmethod
    def normalize_timestamp(dt: Any) -> int:
        """统一时间戳精度为毫秒epoch

        Args:
            dt: datetime对象、秒/毫秒epoch、ISO8601字符串

        Returns:
            毫秒epoch时间戳
        """
        if isinstance(dt, datetime):
            # datetime对象 -> 毫秒epoch
            return int(dt.timestamp() * 1000)
        elif isinstance(dt, (int, float)):
            # 判断是秒还是毫秒
            if dt > 1e12:  # 毫秒级（大于1万亿，即1e12）
                return int(dt)
            else:  # 秒级
                return int(dt * 1000)
        elif isinstance(dt, str):
            # ISO8601字符串
            dt_obj = datetime.fromisoformat(dt.replace('Z', '+00:00'))
            return int(dt_obj.timestamp() * 1000)
        else:
            raise ValueError(f"不支持的时间戳格式: {type(dt)}")

    def merge_events(self, events: List[DeviceEvent]) -> MergedTimeline:
        """合并事件列表为时间线

        Args:
            events: 设备事件列表

        Returns:
            合并后的时间线对象
        """
        if not events:
            # 返回空时间线
            return MergedTimeline(
                surgery_id="unknown",
                events=[],
                start_time=None,
                end_time=None,
                device_count=0
            )

        # 去重
        deduplicated = self.deduplicate_events(events)

        # 排序
        sorted_events = sorted(deduplicated, key=lambda e: e.timestamp)

        # 计算时间范围
        start_time = sorted_events[0].timestamp if sorted_events else None
        end_time = sorted_events[-1].timestamp if sorted_events else None

        # 统计设备数量
        device_ids = set(e.device_id for e in sorted_events)

        # 创建时间线
        timeline = MergedTimeline(
            surgery_id=self._infer_surgery_id(sorted_events),
            events=sorted_events,
            start_time=start_time,
            end_time=end_time,
            device_count=len(device_ids)
        )

        return timeline

    def sort_timeline(self, timeline: MergedTimeline) -> MergedTimeline:
        """对时间线排序

        Args:
            timeline: 输入时间线

        Returns:
            排序后的时间线
        """
        sorted_events = sorted(timeline.events, key=lambda e: e.timestamp)
        timeline.events = sorted_events
        timeline.start_time = sorted_events[0].timestamp if sorted_events else None
        timeline.end_time = sorted_events[-1].timestamp if sorted_events else None
        return timeline

    def deduplicate_events(self, events: List[DeviceEvent]) -> List[DeviceEvent]:
        """去除重复事件

        相同设备、相同时间戳、相同事件类型的事件视为重复

        Args:
            events: 事件列表

        Returns:
            去重后的事件列表
        """
        seen = set()
        result = []

        for event in events:
            key = (event.device_id, event.timestamp, event.event_type)
            if key not in seen:
                seen.add(key)
                result.append(event)

        return result

    def _infer_surgery_id(self, events: List[DeviceEvent]) -> str:
        """从事件中推断手术ID

        Args:
            events: 事件列表

        Returns:
            手术ID字符串
        """
        if not events:
            return "unknown"

        # 尝试从第一个事件的raw_payload中获取surgery_id
        for event in events:
            if event.raw_payload and 'surgery_id' in event.raw_payload:
                return event.raw_payload['surgery_id']

        # 使用时间戳作为默认ID
        first_ts = events[0].timestamp
        return f"surgery_{first_ts}"

    def merge_multiple_sources(
        self, event_sources: Dict[str, List[DeviceEvent]]
    ) -> MergedTimeline:
        """合并多个数据源的事件

        Args:
            event_sources: 数据源字典，key为数据源标识，value为事件列表

        Returns:
            合并后的时间线
        """
        all_events = []
        for source_events in event_sources.values():
            all_events.extend(source_events)

        return self.merge_events(all_events)

    def detect_gaps(self, timeline: MergedTimeline, gap_threshold_minutes: int = 5) -> List:
        """检测时间线中的空白时段

        Args:
            timeline: 合并后的时间线
            gap_threshold_minutes: 空白阈值（分钟）

        Returns:
            空白列表
        """
        from src.models import EventGap

        gaps = []
        gap_threshold_ms = gap_threshold_minutes * 60 * 1000

        # 按设备分组
        events_by_device: Dict[str, List[DeviceEvent]] = {}
        for event in timeline.events:
            if event.device_id not in events_by_device:
                events_by_device[event.device_id] = []
            events_by_device[event.device_id].append(event)

        for device_id, events in events_by_device.items():
            if len(events) < 2:
                continue

            sorted_events = sorted(events, key=lambda e: e.timestamp)
            for i in range(len(sorted_events) - 1):
                current = sorted_events[i]
                next_event = sorted_events[i + 1]
                gap = next_event.timestamp - current.timestamp

                if gap > gap_threshold_ms:
                    gap_obj = EventGap(
                        device_id=device_id,
                        device_type=current.device_type,
                        gap_start=current.timestamp,
                        gap_end=next_event.timestamp,
                        expected_duration=gap_threshold_minutes
                    )
                    gaps.append(gap_obj)

        return gaps


def create_merger() -> TimelineMerger:
    """创建合并器的工厂函数"""
    return TimelineMerger()