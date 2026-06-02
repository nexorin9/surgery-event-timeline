"""CSV解析器测试"""

import pytest
import csv
import io
from datetime import datetime

from src.models import DeviceEvent, DeviceType, EventSeverity
from src.parsers.csv_parser import CsvDeviceParser


class TestCsvDeviceParser:
    """CsvDeviceParser 测试类"""

    def setup_method(self):
        """每个测试方法前设置"""
        self.parser = CsvDeviceParser()

    def test_parse_simple_csv(self):
        """测试解析简单CSV格式"""
        csv_data = """device_id,timestamp,event_type,description
ANES-001,1704067200000,induction,麻醉诱导开始
MON-001,1704067200000,vitals,心率 75bpm"""
        events = self.parser.parse(csv_data)

        assert len(events) == 2
        assert events[0].device_id == "ANES-001"
        assert events[0].device_type == DeviceType.MONITOR  # 默认类型
        assert events[1].device_id == "MON-001"

    def test_parse_csv_with_device_type_column(self):
        """测试解析包含设备类型列的CSV"""
        csv_data = """device_id,device_type,timestamp,event_type,description
ANES-001,anesthesia,1704067200000,induction,麻醉诱导
MON-001,monitor,1704067200000,vitals,心率
PUMP-001,infusion_pump,1704067200000,infusion_start,输液开始"""
        events = self.parser.parse(csv_data)

        assert len(events) == 3
        assert events[0].device_type == DeviceType.ANESTHESIA
        assert events[1].device_type == DeviceType.MONITOR
        assert events[2].device_type == DeviceType.INFUSION_PUMP

    def test_parse_csv_with_chinese_headers(self):
        """测试解析中文列名CSV"""
        csv_data = """设备ID,设备类型,时间戳,事件类型,描述
ANES-001,麻醉机,1704067200000,induction,麻醉诱导开始
MON-001,监护仪,1704067200000,vitals,心率 75bpm"""
        events = self.parser.parse(csv_data)

        assert len(events) == 2
        assert events[0].device_type == DeviceType.ANESTHESIA
        assert events[1].device_type == DeviceType.MONITOR

    def test_parse_csv_with_alternate_column_names(self):
        """测试解析备用列名CSV"""
        csv_data = """deviceId,deviceType,time,action,desc
ANES-001,anesthesia,1704067200000,induction,麻醉诱导"""
        events = self.parser.parse(csv_data)

        assert len(events) == 1
        assert events[0].device_id == "ANES-001"
        assert events[0].event_type == "induction"

    def test_parse_iso8601_timestamp(self):
        """测试解析ISO8601格式时间戳"""
        csv_data = """device_id,timestamp,event_type,description
ANES-001,2024-01-01T00:00:00,induction,麻醉诱导开始"""
        events = self.parser.parse(csv_data)

        assert len(events) == 1
        expected = int(datetime(2024, 1, 1, 0, 0, 0).timestamp() * 1000)
        assert abs(events[0].timestamp - expected) < 1000

    def test_parse_chinese_date_format(self):
        """测试解析中国常用日期格式"""
        csv_data = """device_id,timestamp,event_type,description
ANES-001,2024-01-01 00:00:00,induction,麻醉诱导开始"""
        events = self.parser.parse(csv_data)

        assert len(events) == 1
        expected = int(datetime(2024, 1, 1, 0, 0, 0).timestamp() * 1000)
        assert abs(events[0].timestamp - expected) < 1000

    def test_parse_second_timestamp(self):
        """测试解析秒级时间戳（自动转为毫秒）"""
        csv_data = """device_id,timestamp,event_type,description
ANES-001,1704067200,induction,麻醉诱导开始"""
        events = self.parser.parse(csv_data)

        assert len(events) == 1
        assert events[0].timestamp == 1704067200000

    def test_parse_missing_fields(self):
        """测试解析缺失字段（使用默认值）"""
        csv_data = """device_id,timestamp
ANES-001,1704067200000"""
        events = self.parser.parse(csv_data)

        assert len(events) == 1
        assert events[0].device_id == "ANES-001"
        assert events[0].event_type == "unknown"
        assert events[0].description == ""

    def test_parse_missing_device_id(self):
        """测试解析缺失设备ID（使用unknown）"""
        csv_data = """device_id,timestamp,event_type,description
,1704067200000,induction,麻醉诱导开始"""
        events = self.parser.parse(csv_data)

        assert len(events) == 1
        assert events[0].device_id == "unknown"

    def test_parse_missing_timestamp(self):
        """测试解析缺失时间戳（使用当前时间）"""
        csv_data = """device_id,timestamp,event_type,description
ANES-001,,induction,麻醉诱导开始"""
        events = self.parser.parse(csv_data)

        assert len(events) == 1
        # 应该使用当前时间
        now = int(datetime.now().timestamp() * 1000)
        assert abs(events[0].timestamp - now) < 5000  # 5秒内

    def test_parse_empty_csv(self):
        """测试解析空CSV"""
        with pytest.raises(ValueError, match="CSV文件中没有数据行"):
            self.parser.parse("device_id,timestamp,event_type")

    def test_parse_empty_input(self):
        """测试解析空输入"""
        with pytest.raises(ValueError, match="输入为空"):
            self.parser.parse("")

    def test_parse_whitespace_input(self):
        """测试解析空白字符输入"""
        with pytest.raises(ValueError, match="输入为空"):
            self.parser.parse("   \n\t  ")

    def test_parse_tab_separated(self):
        """测试解析Tab分隔CSV"""
        csv_data = """device_id\ttimestamp\tevent_type\tdescription
ANES-001\t1704067200000\tinduction\t麻醉诱导开始"""
        events = self.parser.parse(csv_data)

        assert len(events) == 1
        assert events[0].device_id == "ANES-001"

    def test_parse_semicolon_separated(self):
        """测试解析分号分隔CSV"""
        csv_data = """device_id;timestamp;event_type;description
ANES-001;1704067200000;induction;麻醉诱导开始"""
        events = self.parser.parse(csv_data)

        assert len(events) == 1
        assert events[0].device_id == "ANES-001"

    def test_parse_with_severity_column(self):
        """测试解析包含严重程度列的CSV"""
        csv_data = """device_id,device_type,timestamp,event_type,description,severity
ANES-001,anesthesia,1704067200000,induction,麻醉诱导开始,warning"""
        events = self.parser.parse(csv_data)

        assert len(events) == 1
        assert events[0].severity == EventSeverity.WARNING

    def test_parse_device_types(self):
        """测试设备类型解析"""
        parser = CsvDeviceParser()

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
        parser = CsvDeviceParser()

        assert parser._parse_severity("info") == EventSeverity.INFO
        assert parser._parse_severity("warning") == EventSeverity.WARNING
        assert parser._parse_severity("conflict") == EventSeverity.CONFLICT
        assert parser._parse_severity("error") == EventSeverity.ERROR
        assert parser._parse_severity("critical") == EventSeverity.ERROR

        # 默认值
        assert parser._parse_severity("unknown") == EventSeverity.INFO

    def test_custom_column_mapping(self):
        """测试自定义列映射"""
        csv_data = """编号,时间,类型,说明
ANES-001,1704067200000,induction,麻醉诱导开始"""
        parser = CsvDeviceParser(column_mapping={
            "device_id": "编号",
            "timestamp": "时间",
            "event_type": "类型",
            "description": "说明"
        })
        events = parser.parse(csv_data)

        assert len(events) == 1
        assert events[0].device_id == "ANES-001"

    def test_parse_multiple_devices(self):
        """测试解析多设备混合数据"""
        csv_data = """device_id,device_type,timestamp,event_type,description
ANES-001,anesthesia,1704067200000,induction,麻醉诱导
MON-001,monitor,1704067201000,vitals,心率 72bpm
MON-001,monitor,1704067202000,vitals,心率 75bpm
PUMP-001,infusion_pump,1704067203000,infusion_start,输液开始
ANES-001,anesthesia,1704067204000,maintenance,麻醉维持"""
        events = self.parser.parse(csv_data)

        assert len(events) == 5
        # 按时间排序
        assert events[0].timestamp <= events[1].timestamp <= events[2].timestamp

    def test_parse_with_raw_payload(self):
        """测试验证raw_payload包含原始行数据"""
        csv_data = """device_id,timestamp,event_type,description,extra_field
ANES-001,1704067200000,induction,麻醉诱导,extra_value"""
        events = self.parser.parse(csv_data)

        assert len(events) == 1
        assert events[0].raw_payload is not None
        assert "extra_field" in events[0].raw_payload


if __name__ == "__main__":
    pytest.main([__file__, "-v"])