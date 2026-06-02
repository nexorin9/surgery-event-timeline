"""JSON格式设备日志解析器
支持解析标准JSON格式设备日志，处理时间戳精度统一为毫秒epoch
"""

import json
from typing import List, Dict, Any
from datetime import datetime

from ..models import DeviceEvent, DeviceType, EventSeverity


class JsonDeviceParser:
    """JSON格式设备日志解析器"""

    # 支持的设备类型映射
    DEVICE_TYPE_MAP = {
        "anesthesia": DeviceType.ANESTHESIA,
        "麻醉机": DeviceType.ANESTHESIA,
        "monitor": DeviceType.MONITOR,
        "监护仪": DeviceType.MONITOR,
        "infusion_pump": DeviceType.INFUSION_PUMP,
        "输液泵": DeviceType.INFUSION_PUMP,
        "robot": DeviceType.ROBOT,
        "手术机器人": DeviceType.ROBOT
    }

    def __init__(self):
        self.events: List[DeviceEvent] = []

    def parse(self, raw: str) -> List[DeviceEvent]:
        """解析JSON格式设备日志

        Args:
            raw: 原始JSON字符串

        Returns:
            解析后的设备事件列表

        Raises:
            ValueError: JSON格式无效或解析失败
        """
        self.events = []

        if not raw or not raw.strip():
            # 空输入返回空列表，不崩溃
            return []

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as e:
            raise ValueError(f"JSON解析失败: {e}")

        # 处理多种JSON格式
        events = self._extract_events(data)
        return events

    def _extract_events(self, data: Any) -> List[DeviceEvent]:
        """从JSON数据中提取设备事件

        Args:
            data: JSON解析后的数据

        Returns:
            设备事件列表
        """
        events = []

        # 情况1: 多设备格式 {"anesthesia": [...], "monitor": [...], ...}
        if isinstance(data, dict):
            # 检查是否是设备类型映射的格式
            all_lists = all(isinstance(v, list) for v in data.values())
            all_dicts_or_lists = all(isinstance(v, (list, dict)) for v in data.values())

            if all_lists or (all_dicts_or_lists and not all_lists):
                # 这是多设备格式，按设备类型分组
                for device_category, events_data in data.items():
                    if isinstance(events_data, list):
                        for item in events_data:
                            event = self._parse_single_event(item)
                            if event:
                                events.append(event)
                    elif isinstance(events_data, dict):
                        event = self._parse_single_event(events_data)
                        if event:
                            events.append(event)
                return events

        # 情况2: 直接是事件列表
        if isinstance(data, list):
            for item in data:
                event = self._parse_single_event(item)
                if event:
                    events.append(event)

        # 情况3: 包含events字段的字典
        elif isinstance(data, dict):
            if "events" in data:
                events_data = data["events"]
                if isinstance(events_data, list):
                    for item in events_data:
                        event = self._parse_single_event(item)
                        if event:
                            events.append(event)
                else:
                    event = self._parse_single_event(events_data)
                    if event:
                        events.append(event)
            elif "device_logs" in data:
                # 支持 device_logs 字段格式
                logs_data = data["device_logs"]
                if isinstance(logs_data, list):
                    for item in logs_data:
                        event = self._parse_single_event(item)
                        if event:
                            events.append(event)
                else:
                    event = self._parse_single_event(logs_data)
                    if event:
                        events.append(event)
            else:
                # 单个事件对象
                event = self._parse_single_event(data)
                if event:
                    events.append(event)

        return events

    def _parse_single_event(self, item: Dict[str, Any]) -> DeviceEvent:
        """解析单个事件对象

        Args:
            item: 事件字典

        Returns:
            DeviceEvent对象，如果解析失败返回None
        """
        try:
            # 解析设备ID
            device_id = item.get("device_id") or item.get("deviceId") or item.get("id", "unknown")

            # 解析设备类型
            device_type_str = item.get("device_type") or item.get("deviceType") or item.get("type", "monitor")
            device_type = self._parse_device_type(device_type_str)

            # 解析时间戳
            timestamp = self._parse_timestamp(item.get("timestamp") or item.get("time"))

            # 解析事件类型
            event_type = item.get("event_type") or item.get("eventType") or item.get("action", "unknown")

            # 解析描述
            description = item.get("description") or item.get("desc", "")

            # 解析严重程度
            severity_str = item.get("severity", "info")
            severity = self._parse_severity(severity_str)

            # 获取原始负载
            raw_payload = item.get("raw_payload") or item.get("data") or item

            return DeviceEvent(
                device_id=device_id,
                device_type=device_type,
                timestamp=timestamp,
                event_type=event_type,
                description=description,
                raw_payload=raw_payload,
                severity=severity
            )

        except Exception:
            return None

    def _parse_device_type(self, type_str: str) -> DeviceType:
        """解析设备类型字符串

        Args:
            type_str: 设备类型字符串

        Returns:
            DeviceType枚举值
        """
        type_lower = type_str.lower() if isinstance(type_str, str) else "monitor"
        return self.DEVICE_TYPE_MAP.get(type_lower, DeviceType.MONITOR)

    def _parse_severity(self, severity_str: str) -> EventSeverity:
        """解析严重程度字符串

        Args:
            severity_str: 严重程度字符串

        Returns:
            EventSeverity枚举值
        """
        severity_map = {
            "info": EventSeverity.INFO,
            "information": EventSeverity.INFO,
            "normal": EventSeverity.INFO,
            "warning": EventSeverity.WARNING,
            "warn": EventSeverity.WARNING,
            "conflict": EventSeverity.CONFLICT,
            "error": EventSeverity.ERROR,
            "critical": EventSeverity.ERROR
        }
        severity_lower = severity_str.lower() if isinstance(severity_str, str) else "info"
        return severity_map.get(severity_lower, EventSeverity.INFO)

    def _parse_timestamp(self, ts) -> int:
        """解析时间戳为毫秒epoch

        Args:
            ts: 时间戳（可以是int/float毫秒、int/float秒、或ISO8601字符串）

        Returns:
            毫秒epoch时间戳

        Raises:
            ValueError: 时间戳格式无效
        """
        if ts is None:
            # 默认使用当前时间
            return int(datetime.now().timestamp() * 1000)

        # 如果是字符串，尝试解析
        if isinstance(ts, str):
            ts = ts.strip()
            # 尝试解析ISO8601格式
            try:
                dt = datetime.fromisoformat(ts.replace('Z', '+00:00'))
                return int(dt.timestamp() * 1000)
            except ValueError:
                pass
            # 尝试解析其他常见格式
            for fmt in ["%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"]:
                try:
                    dt = datetime.strptime(ts, fmt)
                    return int(dt.timestamp() * 1000)
                except ValueError:
                    continue
            # 尝试直接转换为数字
            try:
                return int(float(ts) * 1000) if float(ts) < 1e12 else int(float(ts))
            except ValueError:
                raise ValueError(f"无法解析时间戳: {ts}")

        # 如果是数字
        if isinstance(ts, (int, float)):
            # 小于1e12认为是秒，转为毫秒
            if ts < 1e12:
                return int(ts * 1000)
            return int(ts)

        raise ValueError(f"无法解析时间戳: {ts}")