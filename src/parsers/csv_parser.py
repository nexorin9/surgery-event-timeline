"""CSV格式设备日志解析器
支持解析CSV格式设备日志，处理自定义列映射和多种日期格式
"""

import csv
import io
from typing import List, Dict, Any, Optional
from datetime import datetime

from ..models import DeviceEvent, DeviceType, EventSeverity


class CsvDeviceParser:
    """CSV格式设备日志解析器"""

    # 默认列名映射（支持多种常见列名）
    DEFAULT_COLUMN_MAPPING = {
        "device_id": ["device_id", "deviceId", "id", "设备ID", "设备编号"],
        "timestamp": ["timestamp", "time", "datetime", "时间", "时间戳"],
        "event_type": ["event_type", "eventType", "action", "type", "事件类型", "操作类型"],
        "description": ["description", "desc", "message", "描述", "说明"],
        "device_type": ["device_type", "deviceType", "设备类型"],
    }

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

    def __init__(self, column_mapping: Optional[Dict[str, str]] = None):
        """初始化CSV解析器

        Args:
            column_mapping: 自定义列映射，key为标准字段名，value为CSV列名
        """
        self.events: List[DeviceEvent] = []
        self.column_mapping = column_mapping or {}

    def parse(self, raw: str) -> List[DeviceEvent]:
        """解析CSV格式设备日志

        Args:
            raw: 原始CSV字符串

        Returns:
            解析后的设备事件列表

        Raises:
            ValueError: CSV格式无效或解析失败
        """
        self.events = []

        if not raw or not raw.strip():
            raise ValueError("输入为空")

        try:
            # 检测CSV分隔符
            dialect = self._detect_dialect(raw)
            reader = csv.DictReader(io.StringIO(raw), dialect=dialect)
            rows = list(reader)
        except Exception as e:
            raise ValueError(f"CSV解析失败: {e}")

        if not rows:
            raise ValueError("CSV文件中没有数据行")

        # 检测列名映射
        column_map = self._detect_column_mapping(rows[0].keys())

        for row in rows:
            event = self._parse_single_row(row, column_map)
            if event:
                self.events.append(event)

        return self.events

    def _detect_dialect(self, raw: str) -> csv.Dialect:
        """检测CSV分隔符

        Args:
            raw: 原始CSV字符串

        Returns:
            CSV方言
        """
        # 尝试自动检测分隔符
        first_line = raw.split('\n')[0]
        if '\t' in first_line:
            return csv.excel_tab
        elif ';' in first_line:
            # Python csv模块没有excel_semicolon，注册一个自定义方言
            csv.register_dialect('semicolon', delimiter=';')
            return csv.get_dialect('semicolon')
        return csv.excel

    def _detect_column_mapping(self, columns) -> Dict[str, int]:
        """检测列名对应的索引

        Args:
            columns: CSV列名列表

        Returns:
            标准字段名到列索引的映射
        """
        column_map = {}
        columns_lower = {c.lower().strip(): c for c in columns}

        for std_name, aliases in self.DEFAULT_COLUMN_MAPPING.items():
            for alias in aliases:
                alias_lower = alias.lower()
                if alias_lower in columns_lower:
                    column_map[std_name] = columns_lower[alias_lower]
                    break

        # 使用用户自定义映射覆盖
        for std_name, col_name in self.column_mapping.items():
            col_name_lower = col_name.lower().strip()
            if col_name_lower in columns_lower:
                column_map[std_name] = columns_lower[col_name_lower]

        return column_map

    def _parse_single_row(self, row: Dict[str, str], column_map: Dict[str, str]) -> Optional[DeviceEvent]:
        """解析单行CSV数据

        Args:
            row: CSV行数据字典
            column_map: 列映射

        Returns:
            DeviceEvent对象，如果解析失败返回None
        """
        try:
            # 解析设备ID
            device_id = row.get(column_map.get("device_id", "")) or "unknown"

            # 解析设备类型（可选）
            device_type_str = row.get(column_map.get("device_type", ""), "monitor")
            device_type = self._parse_device_type(device_type_str)

            # 解析时间戳
            timestamp_str = row.get(column_map.get("timestamp", ""), "")
            timestamp = self._parse_timestamp(timestamp_str)

            # 解析事件类型
            event_type = row.get(column_map.get("event_type", ""), "unknown")

            # 解析描述
            description = row.get(column_map.get("description", ""), "")

            # 解析严重程度（可选）
            severity_str = row.get("severity", "info")
            severity = self._parse_severity(severity_str)

            # 原始负载为整行数据
            raw_payload = dict(row)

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
        type_lower = type_str.lower().strip() if isinstance(type_str, str) else "monitor"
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
        severity_lower = severity_str.lower().strip() if isinstance(severity_str, str) else "info"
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
        if ts is None or ts == "":
            return int(datetime.now().timestamp() * 1000)

        ts_str = str(ts).strip()

        # 首先判断是否是纯数字（应该作为时间戳处理）
        # 如果是纯数字，直接按时间戳处理，不再尝试日期格式解析
        try:
            ts_num = float(ts_str)
            # 小于1e12认为是秒，转为毫秒
            if ts_num < 1e12:
                return int(ts_num * 1000)
            return int(ts_num)
        except ValueError:
            # 不是纯数字，继续尝试日期格式解析
            pass

        # 尝试解析ISO8601格式
        try:
            dt = datetime.fromisoformat(ts_str.replace('Z', '+00:00'))
            return int(dt.timestamp() * 1000)
        except ValueError:
            pass

        # 尝试解析其他常见格式
        formats = [
            "%Y-%m-%d %H:%M:%S",
            "%Y/%m/%d %H:%M:%S",
            "%Y-%m-%d %H:%M:%S.%f",
            "%Y/%m/%d %H:%M:%S.%f",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%d",
            "%Y/%m/%d",
        ]
        for fmt in formats:
            try:
                dt = datetime.strptime(ts_str, fmt)
                return int(dt.timestamp() * 1000)
            except ValueError:
                continue

        # 无法解析时使用当前时间
        return int(datetime.now().timestamp() * 1000)