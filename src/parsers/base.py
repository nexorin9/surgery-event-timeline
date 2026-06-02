"""设备日志解析器基类"""

from abc import ABC, abstractmethod
from typing import List
import json


class DeviceParser(ABC):
    """设备日志解析器抽象基类"""

    @abstractmethod
    def parse(self, raw: str) -> List:
        """解析原始日志字符串

        Args:
            raw: 原始日志字符串

        Returns:
            解析后的设备事件列表
        """
        pass

    @staticmethod
    def detect_format(raw: str) -> str:
        """检测日志格式

        Args:
            raw: 原始日志字符串

        Returns:
            格式类型：'json', 'csv', 'text'
        """
        raw = raw.strip()

        # 检测 JSON 格式
        if raw.startswith('{') or raw.startswith('['):
            try:
                json.loads(raw)
                return 'json'
            except json.JSONDecodeError:
                pass

        # 检测 CSV 格式（简单的逗号分隔检测）
        lines = raw.split('\n')
        if len(lines) > 1:
            first_line = lines[0]
            if ',' in first_line:
                return 'csv'

        # 默认文本正则格式
        return 'text'