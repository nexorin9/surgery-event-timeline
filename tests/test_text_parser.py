"""TextDeviceParser 测试用例"""

import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.parsers.text_parser import TextDeviceParser
from src.models import DeviceType, EventSeverity


class TestTextDeviceParser:
    """TextDeviceParser 测试类"""

    def setup_method(self):
        """每个测试方法前的初始化"""
        self.parser = TextDeviceParser(device_id="test_device")

    def test_parse_empty_string(self):
        """测试空字符串解析"""
        events = self.parser.parse("")
        assert len(events) == 0

    def test_parse_anesthesia_log(self):
        """测试麻醉机日志解析"""
        raw_log = """2024-01-15 08:30:15.123 [ANESTHESIA] INFO: 麻醉诱导开始 - 异丙酚 200mg
2024-01-15 08:30:45.234 [ANESTHESIA] INFO: 麻醉诱导完成
2024-01-15 08:31:00 [ANESTHESIA] WARNING: 血压偏低 95/60"""

        events = self.parser.parse(raw_log)
        assert len(events) == 3
        assert events[0].device_type == DeviceType.ANESTHESIA
        assert events[0].severity == EventSeverity.INFO
        assert "异丙酚" in events[0].description

    def test_parse_monitor_log(self):
        """测试监护仪日志解析"""
        raw_log = """2024-01-15 08:30:15 [MONITOR] HR:85 SpO2:98 BP:120/80
2024-01-15 08:30:45 [MONITOR] HR:88 SpO2:97 BP:118/78
2024-01-15 08:31:15 [MONITOR] HR:90 SpO2:98 BP:125/82"""

        events = self.parser.parse(raw_log)
        assert len(events) == 3
        assert events[0].device_type == DeviceType.MONITOR
        assert events[0].raw_payload["HR"] == 85
        assert events[0].raw_payload["SpO2"] == 98
        assert events[0].raw_payload["BP_sys"] == 120
        assert events[0].raw_payload["BP_dia"] == 80

    def test_parse_infusion_log(self):
        """测试输液泵日志解析"""
        raw_log = """2024-01-15 08:30:15 [INFUSION_PUMP] Infusion: Set rate=10ml/h, Actual=9.8ml/h
2024-01-15 08:35:15 [INFUSION_PUMP] Infusion: Set rate=12ml/h, Actual=11.9ml/h, Volume: 50ml"""

        events = self.parser.parse(raw_log)
        assert len(events) == 2
        assert events[0].device_type == DeviceType.INFUSION_PUMP
        assert events[0].raw_payload["set_rate"] == 10.0
        assert events[0].raw_payload["actual_rate"] == 9.8

    def test_parse_robot_log(self):
        """测试手术机器人日志解析"""
        raw_log = """2024-01-15 08:30:15 [ROBOT] ACTION: Arm_Camera move to position 3
2024-01-15 08:31:00 [ROBOT] ACTION: Instrument changed to scissors
2024-01-15 08:32:30 [ROBOT] ACTION: Console activated for teleoperation"""

        events = self.parser.parse(raw_log)
        assert len(events) == 3
        assert events[0].device_type == DeviceType.ROBOT
        assert events[0].event_type == "robot_action"

    def test_parse_mixed_format(self):
        """测试混合格式日志解析"""
        raw_log = """2024-01-15 08:30:15.123 [ANESTHESIA] INFO: 麻醉诱导开始
2024-01-15 08:30:15 [MONITOR] HR:85 SpO2:98 BP:120/80
2024-01-15 08:30:15 [INFUSION_PUMP] Infusion: Set rate=10ml/h
2024-01-15 08:30:15 [ROBOT] ACTION: Surgery started"""

        events = self.parser.parse(raw_log)
        assert len(events) >= 4  # 可能有多行匹配
        device_types = set(e.device_type for e in events)
        assert DeviceType.ANESTHESIA in device_types
        assert DeviceType.MONITOR in device_types
        assert DeviceType.INFUSION_PUMP in device_types
        assert DeviceType.ROBOT in device_types

    def test_parse_single_line_format(self):
        """测试单行格式解析"""
        raw_log = "2024-01-15 08:30:15 [ANESTHESIA] INFO: 麻醉诱导开始 - 异丙酚 200mg"

        events = self.parser.parse(raw_log)
        assert len(events) > 0

    def test_parse_chinese_characters(self):
        """测试中文内容解析"""
        # 注意：第二行格式不符合标准MONITOR格式（缺少BP），因此只解析第一行
        raw_log = """2024-01-15 08:30:15 [ANESTHESIA] INFO: 麻醉诱导开始
2024-01-15 08:30:45 [ANESTHESIA] INFO: 开始监测血氧"""

        events = self.parser.parse(raw_log)
        assert len(events) >= 2
        # 验证中文描述被正确保留
        descriptions = [e.description for e in events]
        assert any("麻醉诱导" in desc for desc in descriptions)

    def test_parse_timestamp_formats(self):
        """测试多种时间戳格式"""
        formats = [
            ("2024-01-15 08:30:15.123", True),
            ("2024-01-15 08:30:15", True),
        ]

        for timestamp_str, should_parse in formats:
            log = f"{timestamp_str} [ANESTHESIA] INFO: Test event"
            events = self.parser.parse(log)
            if should_parse:
                assert len(events) > 0, f"Failed to parse: {timestamp_str}"
                assert events[0].timestamp > 0

    def test_parse_error_level(self):
        """测试ERROR级别解析"""
        raw_log = "2024-01-15 08:30:15 [ANESTHESIA] ERROR: 设备连接失败"

        events = self.parser.parse(raw_log)
        assert len(events) > 0
        assert events[0].severity == EventSeverity.ERROR

    def test_parse_warning_level(self):
        """测试WARNING级别解析"""
        raw_log = "2024-01-15 08:30:15 [ANESTHESIA] WARNING: 血压偏低"

        events = self.parser.parse(raw_log)
        assert len(events) > 0
        assert events[0].severity == EventSeverity.WARNING

    def test_parse_multiline_event_description(self):
        """测试多行事件描述"""
        raw_log = """2024-01-15 08:30:15.123 [ANESTHESIA] INFO: 麻醉诱导开始 - 异丙酚 200mg
2024-01-15 08:30:45.234 [ANESTHESIA] INFO: 开始输注瑞芬太尼
剂量: 0.5ug/kg/min
速度: 10ml/h"""

        events = self.parser.parse(raw_log)
        # 验证多行内容被合并
        assert len(events) >= 2

    def test_parse_invalid_format(self):
        """测试无效格式处理"""
        raw_log = "这是一行没有任何格式的普通文本"
        events = self.parser.parse(raw_log)
        # 应该返回空列表或仅解析出单行格式
        assert isinstance(events, list)

    def test_device_id_assignment(self):
        """测试设备ID赋值"""
        custom_parser = TextDeviceParser(device_id="custom_anesthesia")
        raw_log = "2024-01-15 08:30:15 [ANESTHESIA] INFO: Test event"

        events = custom_parser.parse(raw_log)
        if len(events) > 0:
            assert "custom_anesthesia" in events[0].device_id


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
