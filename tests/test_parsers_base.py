"""解析器基类单元测试"""
import pytest
from src.parsers.base import DeviceParser


class TestDeviceParser:
    """测试解析器基类"""

    def test_detect_format_json(self):
        """测试 JSON 格式检测"""
        json_data = '{"device_id": "AN001", "timestamp": 1234567890, "event_type": "START"}'
        assert DeviceParser.detect_format(json_data) == 'json'

    def test_detect_format_json_array(self):
        """测试 JSON 数组格式检测"""
        json_array = '[{"device_id": "AN001"}, {"device_id": "AN002"}]'
        assert DeviceParser.detect_format(json_array) == 'json'

    def test_detect_format_csv(self):
        """测试 CSV 格式检测"""
        csv_data = 'device_id,timestamp,event_type\nAN001,1234567890,START'
        assert DeviceParser.detect_format(csv_data) == 'csv'

    def test_detect_format_text(self):
        """测试文本正则格式检测"""
        text_data = '2024-01-01 10:00:00 ANESTHESIA START anesthesia started'
        assert DeviceParser.detect_format(text_data) == 'text'

    def test_detect_format_text_no_comma(self):
        """测试无逗号文本格式"""
        text_data = '2024-01-01 10:00:00 START'
        assert DeviceParser.detect_format(text_data) == 'text'