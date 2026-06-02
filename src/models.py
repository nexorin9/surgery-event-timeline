"""
设备事件数据模型
定义手术室多设备日志系统的核心数据结构
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any, List


class DeviceType(Enum):
    """设备类型枚举"""
    ANESTHESIA = "anesthesia"      # 麻醉机
    MONITOR = "monitor"            # 监护仪
    INFUSION_PUMP = "infusion_pump"  # 输液泵
    ROBOT = "robot"                # 手术机器人


class EventSeverity(Enum):
    """事件严重程度枚举"""
    INFO = "info"                  # 信息
    WARNING = "warning"            # 警告
    CONFLICT = "conflict"          # 冲突
    ERROR = "error"                # 错误


@dataclass
class DeviceEvent:
    """设备事件数据类

    Attributes:
        device_id: 设备唯一标识
        device_type: 设备类型
        timestamp: 事件时间戳（毫秒epoch）
        event_type: 事件类型
        description: 事件描述
        raw_payload: 原始负载数据
        severity: 严重程度
    """
    device_id: str
    device_type: DeviceType
    timestamp: int  # 毫秒epoch
    event_type: str
    description: str
    raw_payload: Optional[Dict[str, Any]] = None
    severity: EventSeverity = EventSeverity.INFO

    def __post_init__(self):
        """数据类型校验"""
        if not self.device_id:
            raise ValueError("device_id不能为空")
        if self.timestamp < 0:
            raise ValueError("timestamp必须为非负数")

    @property
    def datetime(self) -> datetime:
        """将时间戳转换为datetime对象"""
        return datetime.fromtimestamp(self.timestamp / 1000.0)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "device_id": self.device_id,
            "device_type": self.device_type.value,
            "timestamp": self.timestamp,
            "event_type": self.event_type,
            "description": self.description,
            "raw_payload": self.raw_payload,
            "severity": self.severity.value
        }


@dataclass
class Conflict:
    """冲突事件数据类

    Attributes:
        conflict_id: 冲突唯一标识
        conflict_type: 冲突类型（time_overlap/causality_violation/event_gap/time_sequence_violation）
        device_id: 相关设备ID
        timestamp: 冲突发生时间
        description: 冲突描述
        details: 冲突详细信息
    """
    conflict_id: str
    conflict_type: str
    device_id: str
    timestamp: int
    description: str
    details: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "conflict_id": self.conflict_id,
            "conflict_type": self.conflict_type,
            "device_id": self.device_id,
            "timestamp": self.timestamp,
            "description": self.description,
            "details": self.details
        }


@dataclass
class EventGap:
    """事件空白数据类

    Attributes:
        device_id: 设备ID
        gap_start: 空白开始时间
        gap_end: 空白结束时间
        expected_duration: 预期活跃时长（分钟）
    """
    device_id: str
    device_type: DeviceType
    gap_start: int
    gap_end: int
    expected_duration: int = 0  # 分钟

    @property
    def gap_duration(self) -> int:
        """计算空白时长（毫秒）"""
        return self.gap_end - self.gap_start

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "device_id": self.device_id,
            "device_type": self.device_type.value,
            "gap_start": self.gap_start,
            "gap_end": self.gap_end,
            "expected_duration": self.expected_duration
        }


@dataclass
class MergedTimeline:
    """合并后的时间线数据类

    Attributes:
        surgery_id: 手术ID
        events: 合并后的事件列表
        conflicts: 冲突列表
        gaps: 空白列表
        start_time: 手术开始时间
        end_time: 手术结束时间
        device_count: 涉及设备数量
    """
    surgery_id: str
    events: List[DeviceEvent] = field(default_factory=list)
    conflicts: List[Conflict] = field(default_factory=list)
    gaps: List[EventGap] = field(default_factory=list)
    start_time: Optional[int] = None
    end_time: Optional[int] = None
    device_count: int = 0

    def add_event(self, event: DeviceEvent):
        """添加事件到时间线"""
        self.events.append(event)

    def add_conflict(self, conflict: Conflict):
        """添加冲突到时间线"""
        self.conflicts.append(conflict)

    def add_gap(self, gap: EventGap):
        """添加空白到时间线"""
        self.gaps.append(gap)

    def get_events_by_device(self, device_id: str) -> List[DeviceEvent]:
        """获取指定设备的所有事件"""
        return [e for e in self.events if e.device_id == device_id]

    def get_events_by_type(self, device_type: DeviceType) -> List[DeviceEvent]:
        """获取指定类型设备的所有事件"""
        return [e for e in self.events if e.device_type == device_type]

    def get_conflicts_by_device(self, device_id: str) -> List[Conflict]:
        """获取指定设备的冲突"""
        return [c for c in self.conflicts if c.device_id == device_id]

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "surgery_id": self.surgery_id,
            "events": [e.to_dict() for e in self.events],
            "conflicts": [c.to_dict() for c in self.conflicts],
            "gaps": [g.to_dict() for g in self.gaps],
            "start_time": self.start_time,
            "end_time": self.end_time,
            "device_count": self.device_count
        }


@dataclass
class DeviceDisconnection:
    """设备失联数据类

    Attributes:
        device_type: 设备类型
        surgery_id: 手术ID
        reason: 失联原因
    """
    device_type: DeviceType
    surgery_id: str
    reason: str = "无数据记录"

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "device_type": self.device_type.value,
            "surgery_id": self.surgery_id,
            "reason": self.reason
        }


@dataclass
class AggregateStats:
    """批量处理汇总统计数据类

    Attributes:
        total_surgeries: 手术总数
        total_conflicts: 冲突总数
        total_gaps: 空白总数
        device_disconnect_count: 设备失联总次数
        duration_stats: 手术时长统计 {"min": float, "max": float, "avg": float, "count": int}
        file_stats: 各文件详细统计
    """
    total_surgeries: int = 0
    total_conflicts: int = 0
    total_gaps: int = 0
    device_disconnect_count: int = 0
    duration_stats: Dict[str, Any] = None
    file_stats: List[Dict[str, Any]] = None

    def __post_init__(self):
        if self.duration_stats is None:
            self.duration_stats = {"min": 0.0, "max": 0.0, "avg": 0.0, "count": 0}
        if self.file_stats is None:
            self.file_stats = []

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "total_surgeries": self.total_surgeries,
            "total_conflicts": self.total_conflicts,
            "total_gaps": self.total_gaps,
            "device_disconnect_count": self.device_disconnect_count,
            "duration_stats": self.duration_stats,
            "file_stats": self.file_stats
        }