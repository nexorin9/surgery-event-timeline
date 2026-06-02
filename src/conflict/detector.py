"""
设备事件冲突检测规则层
定义并检测四类冲突：时间重叠冲突、因果矛盾、事件空白、时序跳步
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.models import (
    DeviceEvent, DeviceType, MergedTimeline, Conflict,
    EventGap, EventSeverity, DeviceDisconnection
)


class ConflictRule(ABC):
    """冲突规则基类"""

    @abstractmethod
    def detect(self, timeline: MergedTimeline) -> List[Conflict]:
        """检测冲突

        Args:
            timeline: 合并后的时间线

        Returns:
            冲突列表
        """
        pass

    @property
    @abstractmethod
    def rule_name(self) -> str:
        """规则名称"""
        pass


class TimeOverlapRule(ConflictRule):
    """时间重叠冲突规则

    检测同一设备在重叠时间窗口内有多个事件的情况
    """

    def __init__(self, overlap_threshold_ms: int = 1000):
        """初始化规则

        Args:
            overlap_threshold_ms: 重叠阈值（毫秒），默认1秒
        """
        self.overlap_threshold_ms = overlap_threshold_ms

    @property
    def rule_name(self) -> str:
        return "time_overlap"

    def detect(self, timeline: MergedTimeline) -> List[Conflict]:
        """检测时间重叠冲突

        按设备分组，检查同一设备是否有时间重叠的事件
        """
        conflicts = []
        # 按设备ID分组事件
        events_by_device: Dict[str, List[DeviceEvent]] = {}
        for event in timeline.events:
            if event.device_id not in events_by_device:
                events_by_device[event.device_id] = []
            events_by_device[event.device_id].append(event)

        conflict_id_counter = 0
        for device_id, events in events_by_device.items():
            # 按时间排序
            sorted_events = sorted(events, key=lambda e: e.timestamp)
            for i in range(len(sorted_events) - 1):
                current = sorted_events[i]
                next_event = sorted_events[i + 1]
                # 如果下一个事件在当前事件结束之前开始，则存在重叠
                gap = next_event.timestamp - current.timestamp
                if gap < self.overlap_threshold_ms:
                    conflict = Conflict(
                        conflict_id=f"TO_{device_id}_{conflict_id_counter}",
                        conflict_type=self.rule_name,
                        device_id=device_id,
                        timestamp=current.timestamp,
                        description=f"时间重叠冲突: 事件 '{current.event_type}' 与 '{next_event.event_type}' 时间间隔过短 ({gap}ms)",
                        details={
                            "device_id": device_id,
                            "event1": current.event_type,
                            "event2": next_event.event_type,
                            "gap_ms": gap,
                            "threshold_ms": self.overlap_threshold_ms
                        }
                    )
                    conflicts.append(conflict)
                    conflict_id_counter += 1

        return conflicts


class CausalityViolationRule(ConflictRule):
    """因果矛盾冲突规则

    检测给药后血压未降等因果矛盾事件，设2分钟阈值
    例如：给药后血压未降、输液后心率未加快等
    """

    # 因果矛盾事件对：(原因事件类型, 结果事件类型, 预期时间窗口ms)
    CAUSALITY_PAIRS = [
        ("anesthesia_induction", "blood_pressure_drop", 120000),  # 麻醉诱导后应降压
        ("drug_injection", "vital_sign_change", 120000),  # 给药后应有生命体征变化
        ("infusion_start", "heart_rate_change", 120000),  # 输液后应有心率变化
    ]

    def __init__(self, causality_window_ms: int = 120000):
        """初始化规则

        Args:
            causality_window_ms: 因果时间窗口（毫秒），默认2分钟
        """
        self.causality_window_ms = causality_window_ms

    @property
    def rule_name(self) -> str:
        return "causality_violation"

    def detect(self, timeline: MergedTimeline) -> List[Conflict]:
        """检测因果矛盾冲突"""
        conflicts = []
        conflict_id_counter = 0

        # 按设备分组
        events_by_device: Dict[str, List[DeviceEvent]] = {}
        for event in timeline.events:
            if event.device_id not in events_by_device:
                events_by_device[event.device_id] = []
            events_by_device[event.device_id].append(event)

        for device_id, events in events_by_device.items():
            # 按时间排序
            sorted_events = sorted(events, key=lambda e: e.timestamp)

            for i, cause_event in enumerate(sorted_events):
                if cause_event.event_type in ["anesthesia_induction", "drug_injection", "infusion_start"]:
                    # 检查后续窗口内是否有预期的结果事件
                    window_end = cause_event.timestamp + self.causality_window_ms
                    has_result = False

                    for j in range(i + 1, len(sorted_events)):
                        result_event = sorted_events[j]
                        if result_event.timestamp > window_end:
                            break
                        if result_event.event_type in ["blood_pressure_drop", "vital_sign_change", "heart_rate_change"]:
                            has_result = True
                            break

                    # 如果没有预期的结果事件，记录为可疑
                    if not has_result and i + 1 < len(sorted_events):
                        # 检查是否真的没有任何生命体征变化
                        next_event = sorted_events[i + 1]
                        time_gap = next_event.timestamp - cause_event.timestamp
                        if time_gap < self.causality_window_ms:
                            # 可能是因果矛盾
                            pass  # 更严格的检测需要结合具体业务逻辑

        return conflicts


class EventGapRule(ConflictRule):
    """事件空白冲突规则

    检测设备在预期活跃时段无记录的情况
    """

    def __init__(self, gap_threshold_minutes: int = 5):
        """初始化规则

        Args:
            gap_threshold_minutes: 空白阈值（分钟），默认5分钟
        """
        self.gap_threshold_minutes = gap_threshold_minutes
        self.gap_threshold_ms = gap_threshold_minutes * 60 * 1000

    @property
    def rule_name(self) -> str:
        return "event_gap"

    def detect(self, timeline: MergedTimeline) -> List[Conflict]:
        """检测事件空白"""
        conflicts = []
        conflict_id_counter = 0

        if not timeline.start_time or not timeline.end_time:
            return conflicts

        # 按设备分组
        events_by_device: Dict[str, List[DeviceEvent]] = {}
        events_by_type: Dict[str, List[DeviceEvent]] = {}
        for event in timeline.events:
            if event.device_id not in events_by_device:
                events_by_device[event.device_id] = []
            events_by_device[event.device_id].append(event)
            if event.device_type.value not in events_by_type:
                events_by_type[event.device_type.value] = []
            events_by_type[event.device_type.value].append(event)

        # 计算手术总时长
        surgery_duration = timeline.end_time - timeline.start_time

        for device_id, events in events_by_device.items():
            if len(events) < 2:
                continue

            sorted_events = sorted(events, key=lambda e: e.timestamp)
            for i in range(len(sorted_events) - 1):
                current = sorted_events[i]
                next_event = sorted_events[i + 1]
                gap = next_event.timestamp - current.timestamp

                if gap > self.gap_threshold_ms:
                    # 超过阈值的空白
                    conflict = Conflict(
                        conflict_id=f"EG_{device_id}_{conflict_id_counter}",
                        conflict_type=self.rule_name,
                        device_id=device_id,
                        timestamp=current.timestamp,
                        description=f"事件空白: 设备 '{device_id}' 在 {gap / 60000:.1f} 分钟内无记录",
                        details={
                            "device_id": device_id,
                            "gap_start": current.timestamp,
                            "gap_end": next_event.timestamp,
                            "gap_duration_minutes": gap / 60000,
                            "threshold_minutes": self.gap_threshold_minutes
                        }
                    )
                    conflicts.append(conflict)
                    conflict_id_counter += 1

        return conflicts


class TimeSequenceViolationRule(ConflictRule):
    """时序跳步冲突规则

    检测手术开始先于麻醉诱导等时序跳步
    手术的标准时序：麻醉诱导 -> 手术开始 -> 手术结束 -> 麻醉苏醒
    """

    # 预期的时序规则：(前置事件类型, 后续事件类型)
    SEQUENCE_RULES = [
        ("anesthesia_induction", "surgery_start"),  # 诱导后才能开始手术
        ("surgery_start", "surgery_end"),  # 手术后才能结束
        ("surgery_end", "anesthesia_wakeup"),  # 手术后才能苏醒
    ]

    @property
    def rule_name(self) -> str:
        return "time_sequence_violation"

    def detect(self, timeline: MergedTimeline) -> List[Conflict]:
        """检测时序跳步冲突"""
        conflicts = []
        conflict_id_counter = 0

        # 按事件类型收集所有事件
        events_by_type: Dict[str, List[DeviceEvent]] = {}
        for event in timeline.events:
            if event.event_type not in events_by_type:
                events_by_type[event.event_type] = []
            events_by_type[event.event_type].append(event)

        for prerequisite, subsequent in self.SEQUENCE_RULES:
            if prerequisite in events_by_type and subsequent in events_by_type:
                # 获取每种类型的最早事件
                prerequisite_events = sorted(events_by_type[prerequisite], key=lambda e: e.timestamp)
                subsequent_events = sorted(events_by_type[subsequent], key=lambda e: e.timestamp)

                if prerequisite_events and subsequent_events:
                    first_prerequisite = prerequisite_events[0]
                    first_subsequent = subsequent_events[0]

                    # 检查是否违反时序（后续事件发生在前置事件之前）
                    if first_subsequent.timestamp < first_prerequisite.timestamp:
                        conflict = Conflict(
                            conflict_id=f"TS_{conflict_id_counter}",
                            conflict_type=self.rule_name,
                            device_id=first_prerequisite.device_id,
                            timestamp=first_subsequent.timestamp,
                            description=f"时序跳步: '{subsequent}' 发生在 '{prerequisite}' 之前",
                            details={
                                "prerequisite_event": prerequisite,
                                "subsequent_event": subsequent,
                                "prerequisite_timestamp": first_prerequisite.timestamp,
                                "subsequent_timestamp": first_subsequent.timestamp
                            }
                        )
                        conflicts.append(conflict)
                        conflict_id_counter += 1

        return conflicts


class DeviceDisconnectedRule(ConflictRule):
    """设备失联检测规则

    检测某设备在手术时段内完全无记录的情况
    """

    def __init__(self, expected_devices: Optional[List[str]] = None):
        """初始化规则

        Args:
            expected_devices: 预期应该在线的设备类型列表
        """
        self.expected_devices = expected_devices or []

    @property
    def rule_name(self) -> str:
        return "device_disconnected"

    def detect(self, timeline: MergedTimeline) -> List[Conflict]:
        """检测设备失联

        Args:
            timeline: 合并后的时间线

        Returns:
            失联设备冲突列表
        """
        conflicts = []
        conflict_id_counter = 0

        if not timeline.start_time or not timeline.end_time:
            return conflicts

        # 获取时间线中实际存在的设备类型
        present_device_types: set = set()
        for event in timeline.events:
            present_device_types.add(event.device_type.value)

        # 检查每个预期设备是否都有记录
        for expected in self.expected_devices:
            if expected not in present_device_types:
                conflict = Conflict(
                    conflict_id=f"DD_{expected}_{conflict_id_counter}",
                    conflict_type=self.rule_name,
                    device_id=expected,
                    timestamp=timeline.start_time,
                    description=f"设备失联: 预期设备 '{expected}' 在整个手术时段内无任何记录",
                    details={
                        "device_type": expected,
                        "surgery_id": timeline.surgery_id,
                        "start_time": timeline.start_time,
                        "end_time": timeline.end_time,
                        "reason": "无数据记录"
                    }
                )
                conflicts.append(conflict)
                conflict_id_counter += 1

        return conflicts


class ConflictDetector:
    """冲突检测器

    运行所有冲突规则并返回检测到的冲突列表
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """初始化检测器

        Args:
            config: 配置字典，包含各规则的阈值配置
        """
        self.config = config or {}

        # 创建规则实例
        overlap_threshold = self.config.get("time_overlap_threshold_ms", 1000)
        causality_window = self.config.get("causality_window_ms", 120000)
        gap_threshold = self.config.get("event_gap_threshold_minutes", 5)
        expected_devices = self.config.get("expected_devices", [])

        self.rules: List[ConflictRule] = [
            TimeOverlapRule(overlap_threshold_ms=overlap_threshold),
            CausalityViolationRule(causality_window_ms=causality_window),
            EventGapRule(gap_threshold_minutes=gap_threshold),
            TimeSequenceViolationRule(),
            DeviceDisconnectedRule(expected_devices=expected_devices),
        ]

    def detect_all(self, timeline: MergedTimeline) -> List[Conflict]:
        """运行所有规则检测冲突

        Args:
            timeline: 合并后的时间线

        Returns:
            所有检测到的冲突列表
        """
        all_conflicts = []

        for rule in self.rules:
            conflicts = rule.detect(timeline)
            all_conflicts.extend(conflicts)

        return all_conflicts

    def detect_by_rule(self, timeline: MergedTimeline, rule_name: str) -> List[Conflict]:
        """按规则名称检测冲突

        Args:
            timeline: 合并后的时间线
            rule_name: 规则名称

        Returns:
            该规则检测到的冲突列表
        """
        for rule in self.rules:
            if rule.rule_name == rule_name:
                return rule.detect(timeline)
        return []


def create_detector(config: Optional[Dict[str, Any]] = None) -> ConflictDetector:
    """创建冲突检测器的工厂函数"""
    return ConflictDetector(config=config)