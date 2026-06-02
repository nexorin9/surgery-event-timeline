"""解析器工厂测试"""
import pytest
from src.parsers.factory import ParserFactory
from src.parsers.json_parser import JsonDeviceParser
from src.parsers.csv_parser import CsvDeviceParser
from src.parsers.text_parser import TextDeviceParser
from src.models import DeviceEvent, DeviceType


class TestParserFactory:
    """ParserFactory 测试类"""

    # ===== detect_format 测试 =====

    def test_detect_format_json_object(self):
        """检测 JSON 对象格式"""
        raw = '{"device_id": "dev1", "timestamp": 1704067200000, "event_type": "test"}'
        assert ParserFactory.detect_format(raw) == 'json'

    def test_detect_format_json_array(self):
        """检测 JSON 数组格式"""
        raw = '[{"device_id": "dev1", "timestamp": 1704067200000}]'
        assert ParserFactory.detect_format(raw) == 'json'

    def test_detect_format_csv(self):
        """检测 CSV 格式"""
        raw = 'device_id,timestamp,event_type\ndev1,1704067200000,test'
        assert ParserFactory.detect_format(raw) == 'csv'

    def test_detect_format_text(self):
        """检测文本正则格式"""
        raw = '2024-01-15 08:30:15 [ANESTHESIA] INFO: 麻醉诱导开始'
        assert ParserFactory.detect_format(raw) == 'text'

    def test_detect_format_empty(self):
        """检测空输入"""
        assert ParserFactory.detect_format('') == 'text'
        assert ParserFactory.detect_format('   ') == 'text'

    def test_detect_format_invalid_json(self):
        """检测无效 JSON（非文本）"""
        # JSON格式错误但包含逗号，应识别为text（不是有效的json也不是标准csv）
        raw = '2024-01-15 08:30:15 [ANESTHESIA] INFO: 事件1, 事件2'
        assert ParserFactory.detect_format(raw) == 'text'

    # ===== get_parser_for_format 测试 =====

    def test_get_parser_json(self):
        """获取 JSON 解析器"""
        parser = ParserFactory.get_parser_for_format('json')
        assert isinstance(parser, JsonDeviceParser)

    def test_get_parser_csv(self):
        """获取 CSV 解析器"""
        parser = ParserFactory.get_parser_for_format('csv')
        assert isinstance(parser, CsvDeviceParser)

    def test_get_parser_text(self):
        """获取文本解析器"""
        parser = ParserFactory.get_parser_for_format('text')
        assert isinstance(parser, TextDeviceParser)

    def test_get_parser_invalid(self):
        """获取不支持格式的解析器"""
        with pytest.raises(ValueError):
            ParserFactory.get_parser_for_format('invalid')

    def test_get_parser_case_insensitive(self):
        """格式检测大小写不敏感"""
        parser = ParserFactory.get_parser_for_format('JSON')
        assert isinstance(parser, JsonDeviceParser)
        parser = ParserFactory.get_parser_for_format('Csv')
        assert isinstance(parser, CsvDeviceParser)

    # ===== detect_and_parse 测试 =====

    def test_detect_and_parse_json(self):
        """自动检测并解析 JSON 格式"""
        raw = '{"device_id": "dev1", "device_type": "anesthesia", "timestamp": 1704067200000, "event_type": "test", "description": "test event"}'
        events = ParserFactory.detect_and_parse(raw)
        assert len(events) == 1
        assert events[0].device_id == 'dev1'
        assert events[0].device_type == DeviceType.ANESTHESIA

    def test_detect_and_parse_csv(self):
        """自动检测并解析 CSV 格式"""
        raw = 'device_id,timestamp,event_type,description\ndev1,1704067200000,test,test event'
        events = ParserFactory.detect_and_parse(raw)
        assert len(events) >= 1

    def test_detect_and_parse_text(self):
        """自动检测并解析文本正则格式"""
        raw = '2024-01-15 08:30:15 [ANESTHESIA] INFO: 麻醉诱导开始'
        events = ParserFactory.detect_and_parse(raw)
        assert len(events) >= 1
        assert events[0].device_type == DeviceType.ANESTHESIA

    def test_detect_and_parse_empty(self):
        """自动检测空输入"""
        events = ParserFactory.detect_and_parse('')
        assert events == []
        events = ParserFactory.detect_and_parse('   ')
        assert events == []

    # ===== parse_device_log 测试 =====

    def test_parse_device_log_auto(self):
        """使用 auto 模式解析"""
        raw = '{"device_id": "dev1", "timestamp": 1704067200000, "event_type": "test"}'
        events = ParserFactory.parse_device_log(raw, format='auto')
        assert len(events) == 1

    def test_parse_device_log_specified_json(self):
        """指定 JSON 格式解析"""
        raw = '{"device_id": "dev1", "timestamp": 1704067200000, "event_type": "test"}'
        events = ParserFactory.parse_device_log(raw, format='json')
        assert len(events) == 1

    def test_parse_device_log_specified_csv(self):
        """指定 CSV 格式解析"""
        raw = 'device_id,timestamp,event_type\ndev1,1704067200000,test'
        events = ParserFactory.parse_device_log(raw, format='csv')
        assert len(events) >= 1

    def test_parse_device_log_specified_text(self):
        """指定文本格式解析"""
        raw = '2024-01-15 08:30:15 [MONITOR] HR:85 SpO2:98 BP:120/80'
        events = ParserFactory.parse_device_log(raw, format='text')
        assert len(events) >= 1

    def test_parse_device_log_none_format(self):
        """format=None 等同于 auto"""
        raw = '{"device_id": "dev1", "timestamp": 1704067200000, "event_type": "test"}'
        events = ParserFactory.parse_device_log(raw, format=None)
        assert len(events) == 1


class TestParserFactoryIntegration:
    """解析器工厂集成测试"""

    def test_mixed_format_log(self):
        """混合格式日志检测"""
        # JSON格式应该被正确识别
        json_raw = '{"device_id": "anesthesia_1", "device_type": "anesthesia", "timestamp": 1704067200000, "event_type": "induction", "description": "麻醉诱导"}'
        format_type = ParserFactory.detect_format(json_raw)
        assert format_type == 'json'

    def test_multi_line_log(self):
        """多行文本日志检测"""
        raw = """2024-01-15 08:30:15 [ANESTHESIA] INFO: 麻醉诱导开始
2024-01-15 08:30:20 [MONITOR] HR:75 SpO2:99 BP:115/75
2024-01-15 08:30:25 [INFUSION_PUMP] Infusion: Set rate=10ml/h, Actual=9.8ml/h"""
        format_type = ParserFactory.detect_format(raw)
        assert format_type == 'text'
        events = ParserFactory.detect_and_parse(raw)
        assert len(events) >= 3

    def test_complex_csv_log(self):
        """复杂 CSV 日志检测"""
        raw = """device_id,device_type,timestamp,event_type,description,severity
anesthesia_1,anesthesia,1704067200000,induction,麻醉诱导开始,info
monitor_1,monitor,1704067200000,vital_signs,心率75血压115/75,info
infusion_pump_1,infusion_pump,1704067200000,infusion,输液开始,info"""
        format_type = ParserFactory.detect_format(raw)
        assert format_type == 'csv'
        events = ParserFactory.detect_and_parse(raw)
        assert len(events) >= 3

    def test_json_with_events_array(self):
        """JSON 包含 events 数组格式"""
        raw = """{
    "events": [
        {"device_id": "dev1", "timestamp": 1704067200000, "event_type": "test1"},
        {"device_id": "dev2", "timestamp": 1704067201000, "event_type": "test2"}
    ]
}"""
        events = ParserFactory.detect_and_parse(raw)
        assert len(events) == 2

    def test_json_with_device_logs(self):
        """JSON 包含 device_logs 字段格式"""
        raw = """{
    "device_logs": [
        {"device_id": "dev1", "timestamp": 1704067200000, "event_type": "test1"},
        {"device_id": "dev2", "timestamp": 1704067201000, "event_type": "test2"}
    ]
}"""
        events = ParserFactory.detect_and_parse(raw)
        assert len(events) == 2