"""解析器工厂与自动格式检测

根据日志内容自动选择最优解析器（JSON > CSV > Text），并提供统一入口 parse_device_log()
"""

from typing import List

from ..models import DeviceEvent
from .base import DeviceParser
from .json_parser import JsonDeviceParser
from .csv_parser import CsvDeviceParser
from .text_parser import TextDeviceParser


class ParserFactory:
    """解析器工厂类

    根据日志格式自动选择最优解析器
    """

    # 解析器优先级（按检测顺序）
    PARSER_PRIORITY = [
        ('json', JsonDeviceParser),
        ('csv', CsvDeviceParser),
        ('text', TextDeviceParser)
    ]

    @classmethod
    def detect_format(cls, raw: str) -> str:
        """检测日志格式

        Args:
            raw: 原始日志字符串

        Returns:
            格式类型：'json', 'csv', 'text'
        """
        raw = raw.strip()

        if not raw:
            return 'text'

        # 检测 JSON 格式
        if raw.startswith('{') or raw.startswith('['):
            try:
                import json
                json.loads(raw)
                return 'json'
            except json.JSONDecodeError:
                pass

        # 检测 CSV 格式（简单的逗号分隔检测）
        lines = raw.split('\n')
        if len(lines) > 1:
            first_line = lines[0]
            if ',' in first_line and not first_line.startswith('['):
                # 检查是否是结构化数据（不是麻醉机日志的文本格式）
                # 如果第一行包含设备类型关键字，可能是CSV
                csv_indicators = ['device_id', 'timestamp', 'event_type', 'deviceId', '设备ID']
                if any(indicator in first_line.lower() for indicator in csv_indicators):
                    return 'csv'
                # 如果行数多且各行结构相似，可能是CSV
                if len(lines) > 2:
                    second_line = lines[1]
                    if ',' in second_line and len(first_line.split(',')) == len(second_line.split(',')):
                        return 'csv'

        # 默认文本正则格式
        return 'text'

    @classmethod
    def get_parser_for_format(cls, format: str) -> DeviceParser:
        """获取指定格式的解析器

        Args:
            format: 格式类型 ('json', 'csv', 'text')

        Returns:
            对应格式的解析器实例

        Raises:
            ValueError: 不支持的格式类型
        """
        format_lower = format.lower().strip()
        parser_map = {
            'json': JsonDeviceParser,
            'csv': CsvDeviceParser,
            'text': TextDeviceParser
        }

        parser_class = parser_map.get(format_lower)
        if parser_class is None:
            raise ValueError(f"不支持的格式类型: {format}，支持的格式: json, csv, text")

        return parser_class()

    @classmethod
    def detect_and_parse(cls, raw: str) -> List[DeviceEvent]:
        """自动检测格式并解析日志

        Args:
            raw: 原始日志字符串

        Returns:
            解析后的设备事件列表

        Raises:
            ValueError: 无法解析日志内容
        """
        if not raw or not raw.strip():
            return []

        # 检测格式
        format_type = cls.detect_format(raw)

        # 获取对应解析器
        parser = cls.get_parser_for_format(format_type)

        # 解析日志
        events = parser.parse(raw)

        return events

    @classmethod
    def parse_device_log(cls, raw: str, format: str = 'auto') -> List[DeviceEvent]:
        """统一入口：解析设备日志

        Args:
            raw: 原始日志字符串
            format: 格式类型，'auto' 表示自动检测，或指定 'json'/'csv'/'text'

        Returns:
            解析后的设备事件列表

        Raises:
            ValueError: 无法解析日志内容
        """
        if format == 'auto' or format is None:
            return cls.detect_and_parse(raw)
        else:
            parser = cls.get_parser_for_format(format)
            return parser.parse(raw)