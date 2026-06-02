"""JSON解析器测试"""

import pytest
import json
from datetime import datetime

from src.models import DeviceEvent, DeviceType, EventSeverity
from src.parsers.json_parser import JsonDeviceParser


class TestJsonDeviceParser:
    """JsonDeviceParser 测试类"""

    def setup_method(self):
        """每个测试方法前设置"""
        self.parser = JsonDeviceParser()

    def test_parse_simple_json_array(self):
        """测试解析简单JSON数组"""
        json_data = json.dumps([
            {
                "device_id": "ANES-001",
                "device_type": "anesthesia",
                "timestamp": 1704067200000,  # 2024-01-01 00:00:00 UTC
                "event_type": "induction",
                "description": "麻醉诱导开始"
            },
            {
                "device_id": "MON-001",
                "device_type": "monitor",
                "timestamp": 1704067200000,
                "event_type": "vitals",
                "description": "心率 75bpm"
            }
        ])

        events = self.parser.parse(json_data)

        assert len(events) == 2
        assert events[0].device_id == "ANES-001"
        assert events[0].device_type == DeviceType.ANESTHESIA
        assert events[1].device_id == "MON-001"
        assert events[1].device_type == DeviceType.MONITOR

    def test_parse_json_with_events_field(self):
        """测试解析包含events字段的JSON"""
        json_data = json.dumps({
            "events": [
                {
                    "deviceId": "PUMP-001",
                    "deviceType": "infusion_pump",
                    "timestamp": 1704067200000,
                    "eventType": "infusion_start",
                    "description": "输液开始",
                    "severity": "info"
                }
            ]
        })

        events = self.parser.parse(json_data)

        assert len(events) == 1
        assert events[0].device_id == "PUMP-001"
        assert events[0].device_type == DeviceType.INFUSION_PUMP

    def test_parse_json_with_device_logs_field(self):
        """测试解析包含device_logs字段的JSON"""
        json_data = json.dumps({
            "device_logs": [
                {
                    "device_id": "ROBOT-001",
                    "type": "robot",
                    "timestamp": 1704067200000,
                    "action": "arm_activate",
                    "desc": "机械臂激活"
                }
            ]
        })

        events = self.parser.parse(json_data)

        assert len(events) == 1
        assert events[0].device_type == DeviceType.ROBOT

    def test_parse_json_with_nested_events(self):
        """测试解析嵌套JSON事件数组"""
        json_data = json.dumps({
            "surgery_id": "SUR-001",
            "events": [
                {
                    "device_id": "ANES-001",
                    "device_type": "anesthesia",
                    "timestamp": 1704067200000,
                    "event_type": "induction",
                    "description": "麻醉诱导",
                    "data": {"drug": "propofol", "dose": 200}
                }
            ]
        })

        events = self.parser.parse(json_data)

        assert len(events) == 1
        assert events[0].raw_payload is not None

    def test_parse_timestamp_formats(self):
        """测试不同时间戳格式解析"""
        # 毫秒epoch
        parser = JsonDeviceParser()
        ts_ms = parser._parse_timestamp(1704067200000)
        assert ts_ms == 1704067200000

        # 秒epoch (小于1e12)
        ts_s = parser._parse_timestamp(1704067200)
        assert ts_s == 1704067200000

        # ISO8601字符串
        ts_iso = parser._parse_timestamp("2024-01-01T00:00:00")
        expected = int(datetime(2024, 1, 1, 0, 0, 0).timestamp() * 1000)
        assert abs(ts_iso - expected) < 1000

    def test_parse_device_types(self):
        """测试设备类型解析"""
        parser = JsonDeviceParser()

        assert parser._parse_device_type("anesthesia") == DeviceType.ANESTHESIA
        assert parser._parse_device_type("麻醉机") == DeviceType.ANESTHESIA
        assert parser._parse_device_type("monitor") == DeviceType.MONITOR
        assert parser._parse_device_type("监护仪") == DeviceType.MONITOR
        assert parser._parse_device_type("infusion_pump") == DeviceType.INFUSION_PUMP
        assert parser._parse_device_type("输液泵") == DeviceType.INFUSION_PUMP
        assert parser._parse_device_type("robot") == DeviceType.ROBOT
        assert parser._parse_device_type("手术机器人") == DeviceType.ROBOT

        # 默认类型
        assert parser._parse_device_type("unknown") == DeviceType.MONITOR

    def test_parse_severity(self):
        """测试严重程度解析"""
        parser = JsonDeviceParser()

        assert parser._parse_severity("info") == EventSeverity.INFO
        assert parser._parse_severity("warning") == EventSeverity.WARNING
        assert parser._parse_severity("conflict") == EventSeverity.CONFLICT
        assert parser._parse_severity("error") == EventSeverity.ERROR
        assert parser._parse_severity("critical") == EventSeverity.ERROR

        # 默认值
        assert parser._parse_severity("unknown") == EventSeverity.INFO

    def test_parse_malformed_json(self):
        """测试解析畸形JSON"""
        with pytest.raises(ValueError, match="JSON解析失败"):
            self.parser.parse("{invalid json}")

    def test_parse_empty_input(self):
        """测试解析空输入"""
        events = self.parser.parse("")
        assert events == []

    def test_parse_whitespace_input(self):
        """测试解析空白字符输入"""
        events = self.parser.parse("   \n\t  ")
        assert events == []

    def test_parse_single_event_object(self):
        """测试解析单个事件对象（不是数组）"""
        json_data = json.dumps({
            "device_id": "ANES-001",
            "device_type": "anesthesia",
            "timestamp": 1704067200000,
            "event_type": "induction",
            "description": "麻醉诱导开始"
        })

        events = self.parser.parse(json_data)

        assert len(events) == 1
        assert events[0].device_id == "ANES-001"

    def test_chinese_device_type(self):
        """测试中文设备类型解析"""
        json_data = json.dumps([
            {
                "device_id": "ANES-CN-001",
                "device_type": "麻醉机",
                "timestamp": 1704067200000,
                "event_type": "induction",
                "description": "麻醉诱导"
            },
            {
                "device_id": "MON-CN-001",
                "device_type": "监护仪",
                "timestamp": 1704067200000,
                "event_type": "vitals",
                "description": "生命体征监控"
            }
        ])

        events = self.parser.parse(json_data)

        assert len(events) == 2
        assert events[0].device_type == DeviceType.ANESTHESIA
        assert events[1].device_type == DeviceType.MONITOR

    def test_missing_fields_with_defaults(self):
        """测试缺失字段使用默认值"""
        json_data = json.dumps([
            {
                "timestamp": 1704067200000
            }
        ])

        events = self.parser.parse(json_data)

        assert len(events) == 1
        assert events[0].device_id == "unknown"
        assert events[0].device_type == DeviceType.MONITOR
        assert events[0].event_type == "unknown"

    def test_millisecond_vs_second_timestamp(self):
        """测试毫秒 vs 秒时间戳自动识别"""
        # 毫秒时间戳 (>= 1e12)
        ms_data = json.dumps([{
            "device_id": "TEST-001",
            "timestamp": 1704067200000,
            "event_type": "test"
        }])
        events_ms = self.parser.parse(ms_data)
        assert events_ms[0].timestamp == 1704067200000

        # 秒时间戳 (< 1e12)
        s_data = json.dumps([{
            "device_id": "TEST-002",
            "timestamp": 1704067200,
            "event_type": "test"
        }])
        events_s = self.parser.parse(s_data)
        assert events_s[0].timestamp == 1704067200000


if __name__ == "__main__":
    pytest.main([__file__, "-v"])