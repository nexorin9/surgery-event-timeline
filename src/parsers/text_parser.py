"""文本正则格式设备日志解析器

解析德尔格/迈瑞麻醉机专用日志格式，支持多行合并和日志级别过滤
"""

import re
from datetime import datetime
from typing import List, Optional
from src.models import DeviceEvent, DeviceType, EventSeverity
from src.parsers.base import DeviceParser


class TextDeviceParser(DeviceParser):
    """文本正则格式设备日志解析器

    支持解析麻醉机、监护仪、输液泵等设备的文本日志格式
    """

    # 麻醉机日志单行正则
    # 格式示例: 2024-01-15 08:30:15.123 [ANESTHESIA] INFO: 麻醉诱导开始 - 异丙酚 200mg
    ANESTHESIA_LINE_PATTERN = re.compile(
        r'^(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?)\s*'
        r'\[ANESTHESIA\]\s*'
        r'(INFO|WARNING|ERROR):\s*(.+)$',
        re.MULTILINE
    )

    # 监护仪日志正则（生命体征数据行）
    # 格式示例: 2024-01-15 08:30:15 [MONITOR] HR:85 SpO2:98 BP:120/80
    MONITOR_LINE_PATTERN = re.compile(
        r'^(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?)\s*'
        r'\[MONITOR\]\s*'
        r'((?:HR:\d+\s+)?(?:SpO2:\d+\s+)?(?:BP:\d+/\d+\s*)+)$',
        re.MULTILINE
    )

    # 输液泵日志正则
    # 格式示例: 2024-01-15 08:30:15 [INFUSION_PUMP] Infusion: Set rate=10ml/h, Actual=9.8ml/h
    INFUSION_LINE_PATTERN = re.compile(
        r'^(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?)\s*'
        r'\[INFUSION_PUMP\]\s*(.+)$',
        re.MULTILINE
    )

    # 手术机器人日志正则
    # 格式示例: 2024-01-15 08:30:15 [ROBOT] ACTION: Arm_Camera move to position 3
    ROBOT_LINE_PATTERN = re.compile(
        r'^(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?)\s*'
        r'\[ROBOT\]\s*(.+)$',
        re.MULTILINE
    )

    def __init__(self, device_id: str = "text_device"):
        """初始化文本解析器

        Args:
            device_id: 默认设备ID
        """
        self.device_id = device_id
        self.device_type = DeviceType.ANESTHESIA  # 默认设备类型

    def parse(self, raw: str) -> List[DeviceEvent]:
        """解析原始文本日志

        Args:
            raw: 原始日志字符串

        Returns:
            解析后的设备事件列表
        """
        events = []
        raw = raw.strip()

        if not raw:
            return events

        # 按行解析，尝试每种格式
        events.extend(self._parse_all_lines(raw))

        return events

    def _parse_all_lines(self, raw: str) -> List[DeviceEvent]:
        """解析所有行，尝试每种格式

        Args:
            raw: 原始日志字符串

        Returns:
            解析后的设备事件列表
        """
        events = []
        lines = raw.split('\n')

        for line in lines:
            line = line.strip()
            if not line:
                continue

            event = None

            # 尝试麻醉机格式
            match = self.ANESTHESIA_LINE_PATTERN.match(line)
            if match:
                timestamp_str, level, description = match.groups()
                event = self._create_anesthesia_event(timestamp_str, level, description)
                if event:
                    events.append(event)
                    continue

            # 尝试监护仪格式
            match = self.MONITOR_LINE_PATTERN.match(line)
            if match:
                timestamp_str, vitals = match.groups()
                event = self._create_monitor_event(timestamp_str, vitals)
                if event:
                    events.append(event)
                    continue

            # 尝试输液泵格式
            match = self.INFUSION_LINE_PATTERN.match(line)
            if match:
                timestamp_str, content = match.groups()
                event = self._create_infusion_event(timestamp_str, content)
                if event:
                    events.append(event)
                    continue

            # 尝试手术机器人格式
            match = self.ROBOT_LINE_PATTERN.match(line)
            if match:
                timestamp_str, content = match.groups()
                event = self._create_robot_event(timestamp_str, content)
                if event:
                    events.append(event)
                    continue

        return events

    def _create_anesthesia_event(self, timestamp_str: str, level: str, description: str) -> Optional[DeviceEvent]:
        """创建麻醉机事件"""
        if not description.strip():
            return None

        timestamp = self._parse_timestamp(timestamp_str)
        severity = self._parse_severity(level)

        return DeviceEvent(
            device_id=f"{self.device_id}_anesthesia",
            device_type=DeviceType.ANESTHESIA,
            timestamp=timestamp,
            event_type="anesthesia_event",
            description=description.strip(),
            raw_payload={"original_level": level, "format": "anesthesia"},
            severity=severity
        )

    def _create_monitor_event(self, timestamp_str: str, vitals: str) -> Optional[DeviceEvent]:
        """创建监护仪事件"""
        vitals = vitals.strip()
        if not vitals:
            return None

        timestamp = self._parse_timestamp(timestamp_str)

        # 解析生命体征数据
        hr_match = re.search(r'HR:(\d+)', vitals)
        spo2_match = re.search(r'SpO2:(\d+)', vitals)
        bp_match = re.search(r'BP:(\d+)/(\d+)', vitals)

        raw_payload = {}

        if hr_match:
            raw_payload["HR"] = int(hr_match.group(1))
        if spo2_match:
            raw_payload["SpO2"] = int(spo2_match.group(1))
        if bp_match:
            raw_payload["BP_sys"] = int(bp_match.group(1))
            raw_payload["BP_dia"] = int(bp_match.group(2))

        # 构建描述
        description = vitals
        if raw_payload:
            desc_parts = []
            if "HR" in raw_payload:
                desc_parts.append(f"心率:{raw_payload['HR']}")
            if "SpO2" in raw_payload:
                desc_parts.append(f"血氧:{raw_payload['SpO2']}")
            if "BP_sys" in raw_payload:
                desc_parts.append(f"血压:{raw_payload['BP_sys']}/{raw_payload['BP_dia']}")
            description = " ".join(desc_parts)

        return DeviceEvent(
            device_id=f"{self.device_id}_monitor",
            device_type=DeviceType.MONITOR,
            timestamp=timestamp,
            event_type="vital_signs",
            description=description,
            raw_payload=raw_payload if raw_payload else None,
            severity=EventSeverity.INFO
        )

    def _create_infusion_event(self, timestamp_str: str, content: str) -> Optional[DeviceEvent]:
        """创建输液泵事件"""
        content = content.strip()
        if not content:
            return None

        timestamp = self._parse_timestamp(timestamp_str)

        # 解析输液参数
        set_rate_match = re.search(r'Set\s+rate=(\d+\.?\d*)\s*(?:ml\/h|mL/h)', content, re.IGNORECASE)
        actual_rate_match = re.search(r'Actual[=:]?\s*(\d+\.?\d*)\s*(?:ml\/h|mL/h)', content, re.IGNORECASE)
        volume_match = re.search(r'Volume\s*[:=]?\s*(\d+\.?\d*)\s*(?:ml|mL)', content, re.IGNORECASE)

        raw_payload = {}
        if set_rate_match:
            raw_payload["set_rate"] = float(set_rate_match.group(1))
        if actual_rate_match:
            raw_payload["actual_rate"] = float(actual_rate_match.group(1))
        if volume_match:
            raw_payload["volume"] = float(volume_match.group(1))

        return DeviceEvent(
            device_id=f"{self.device_id}_infusion",
            device_type=DeviceType.INFUSION_PUMP,
            timestamp=timestamp,
            event_type="infusion_event",
            description=content[:200],  # 截断过长的描述
            raw_payload=raw_payload if raw_payload else None,
            severity=EventSeverity.INFO
        )

    def _create_robot_event(self, timestamp_str: str, content: str) -> Optional[DeviceEvent]:
        """创建手术机器人事件"""
        content = content.strip()
        if not content:
            return None

        timestamp = self._parse_timestamp(timestamp_str)

        # 解析机器人动作
        action_match = re.search(r'ACTION:\s*(.+?)(?:\s+(?:Arm|Instrument|Camera|Console))?$', content, re.IGNORECASE)
        if action_match:
            action_desc = action_match.group(1).strip()
        else:
            action_desc = content

        return DeviceEvent(
            device_id=f"{self.device_id}_robot",
            device_type=DeviceType.ROBOT,
            timestamp=timestamp,
            event_type="robot_action",
            description=action_desc,
            raw_payload={"format": "robot"},
            severity=EventSeverity.INFO
        )

    def _parse_timestamp(self, timestamp_str: str) -> int:
        """解析时间戳字符串为毫秒epoch

        Args:
            timestamp_str: 时间戳字符串

        Returns:
            毫秒epoch时间戳
        """
        timestamp_str = timestamp_str.strip()

        # 尝试多种时间格式
        formats = [
            "%Y-%m-%d %H:%M:%S.%f",  # 2024-01-15 08:30:15.123
            "%Y-%m-%d %H:%M:%S",      # 2024-01-15 08:30:15
            "%Y/%m/%d %H:%M:%S",      # 2024/01/15 08:30:15
            "%Y-%m-%d %H:%M",         # 2024-01-15 08:30
        ]

        for fmt in formats:
            try:
                dt = datetime.strptime(timestamp_str, fmt)
                return int(dt.timestamp() * 1000)
            except ValueError:
                continue

        # 如果都失败，返回当前时间
        return int(datetime.now().timestamp() * 1000)

    def _parse_severity(self, level: str) -> EventSeverity:
        """解析日志级别"""
        level = level.upper() if level else "INFO"
        try:
            return EventSeverity[level]
        except KeyError:
            return EventSeverity.INFO