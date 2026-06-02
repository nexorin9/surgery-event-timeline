"""
配置错误处理与边界情况测试
测试配置文件缺失/损坏、空输入文件、非法时间戳格式等边界情况
"""

import pytest
import os
import tempfile
import json
from src.config import ConfigLoader, Config


class TestConfigErrorHandling:
    """测试配置错误处理"""

    def test_missing_config_file(self):
        """测试配置文件缺失场景"""
        config = ConfigLoader.load_config('/nonexistent/path/config.yaml')
        # 应该返回默认配置而不崩溃
        assert isinstance(config, Config)
        assert config.thresholds.causality_violation_minutes == 2
        assert config.simulator_params.anesthesia_duration_minutes == 60

    def test_empty_config_file(self):
        """测试空配置文件场景"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False, encoding='utf-8') as f:
            f.write('')
            config_path = f.name

        try:
            config = ConfigLoader.load_config(config_path)
            # 应该返回默认配置
            assert isinstance(config, Config)
        finally:
            os.unlink(config_path)

    def test_invalid_yaml_format(self):
        """测试损坏的YAML文件"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False, encoding='utf-8') as f:
            f.write("thresholds:\n  - invalid: yaml\n    structure\n      broken: [")
            config_path = f.name

        try:
            config = ConfigLoader.load_config(config_path)
            # 应该返回默认配置而不崩溃
            assert isinstance(config, Config)
        finally:
            os.unlink(config_path)


class TestInputErrorHandling:
    """测试输入错误处理"""

    def test_empty_input_file(self):
        """测试空输入文件场景"""
        from src.parsers.factory import ParserFactory

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            f.write('')
            config_path = f.name

        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                content = f.read()
            events = ParserFactory.parse_device_log(content, format='json')
            # 空输入应返回空列表而不崩溃
            assert events == []
        finally:
            os.unlink(config_path)

    def test_empty_json_array(self):
        """测试空JSON数组"""
        from src.parsers.factory import ParserFactory

        content = "[]"
        events = ParserFactory.parse_device_log(content, format='json')
        assert events == []

    def test_empty_json_object(self):
        """测试空JSON对象"""
        from src.parsers.factory import ParserFactory

        content = "{}"
        events = ParserFactory.parse_device_log(content, format='json')
        assert events == []

    def test_whitespace_only_input(self):
        """测试纯空白字符输入"""
        from src.parsers.factory import ParserFactory

        content = "   \n\t  \n   "
        events = ParserFactory.parse_device_log(content, format='json')
        assert events == []

    def test_invalid_json_with_alphabetical_timestamps(self):
        """测试带字母的非法时间戳格式"""
        from src.parsers.factory import ParserFactory

        # JSON格式但时间戳包含字母（非数字）
        content = json.dumps({
            "device_id": "ANESTHESIA_01",
            "timestamp": "2024-01-15T10:30:00ABC",  # 非法时间戳
            "event_type": "DRUG_ADMIN",
            "description": "给药"
        })
        events = ParserFactory.parse_device_log(content, format='json')
        # 应该跳过解析失败的事件或返回空
        # 具体行为取决于解析器的容错设计
        assert isinstance(events, list)

    def test_corrupted_json_file(self):
        """测试损坏的JSON文件"""
        from src.parsers.json_parser import JsonDeviceParser

        content = '{"device_id": "MONITOR_01", "timestamp": 1705312200000, "event_type": "VITAL"'
        # 缺少闭合括号
        parser = JsonDeviceParser()
        try:
            events = parser.parse(content)
            # 如果JSON完全损坏，可能返回空列表（当前实现）
            assert isinstance(events, list)
        except ValueError as e:
            # 应该抛出有意义的异常而不是崩溃
            assert "JSON" in str(e)

    def test_corrupted_csv_file(self):
        """测试损坏的CSV文件"""
        from src.parsers.csv_parser import CsvDeviceParser

        # CSV但内容损坏
        content = "device_id,timestamp,event_type\MONITOR_01,1705312200000,VITAL"
        parser = CsvDeviceParser()
        try:
            events = parser.parse(content)
            assert isinstance(events, list)
        except Exception as e:
            # 应该抛出可预期的异常而不是崩溃
            assert str(e)

    def test_csv_with_missing_columns(self):
        """测试缺失必需列的CSV"""
        from src.parsers.csv_parser import CsvDeviceParser

        # 只有部分列
        content = "device_id,timestamp\nMONITOR_01,1705312200000"
        parser = CsvDeviceParser()
        events = parser.parse(content)
        # 应该处理缺失列情况
        assert isinstance(events, list)

    def test_text_parser_with_invalid_format(self):
        """测试文本解析器处理无效格式"""
        from src.parsers.text_parser import TextDeviceParser

        content = "这是一段完全无效的日志内容，没有任何可识别的格式"
        parser = TextDeviceParser()
        events = parser.parse(content)
        # 应该返回空列表而不崩溃
        assert events == []

    def test_unix_timestamp_in_milliseconds_vs_seconds(self):
        """测试Unix时间戳精度问题（毫秒 vs 秒）"""
        from src.parsers.json_parser import JsonDeviceParser

        # 毫秒级时间戳（13位）
        content = json.dumps({
            "device_id": "ANESTHESIA_01",
            "timestamp": 1705312200000,  # 毫秒
            "event_type": "INDUCTION",
            "description": "麻醉诱导"
        })
        parser = JsonDeviceParser()
        events = parser.parse(content)
        assert len(events) == 1
        assert events[0].timestamp == 1705312200000

    def test_unix_timestamp_seconds(self):
        """测试秒级时间戳（10位）"""
        from src.parsers.json_parser import JsonDeviceParser

        # 秒级时间戳（10位）
        content = json.dumps({
            "device_id": "ANESTHESIA_01",
            "timestamp": 1705312200,  # 秒
            "event_type": "INDUCTION",
            "description": "麻醉诱导"
        })
        parser = JsonDeviceParser()
        events = parser.parse(content)
        assert len(events) == 1
        # 应该转换为毫秒
        assert events[0].timestamp == 1705312200000


class TestBoundaryConditions:
    """边界条件测试"""

    def test_negative_timestamp(self):
        """测试负数时间戳"""
        from src.parsers.json_parser import JsonDeviceParser

        content = json.dumps({
            "device_id": "MONITOR_01",
            "timestamp": -1,
            "event_type": "VITAL",
            "description": "测试"
        })
        parser = JsonDeviceParser()
        events = parser.parse(content)
        # 负数时间戳被模型拒绝，返回空列表
        assert events == []

    def test_very_large_timestamp(self):
        """测试非常大的时间戳"""
        from src.parsers.json_parser import JsonDeviceParser

        content = json.dumps({
            "device_id": "MONITOR_01",
            "timestamp": 9999999999999,
            "event_type": "VITAL",
            "description": "测试"
        })
        parser = JsonDeviceParser()
        events = parser.parse(content)
        assert len(events) == 1

    def test_null_values_in_json(self):
        """测试JSON中的null值"""
        from src.parsers.json_parser import JsonDeviceParser

        content = json.dumps({
            "device_id": None,
            "timestamp": 1705312200000,
            "event_type": "VITAL",
            "description": None
        })
        parser = JsonDeviceParser()
        events = parser.parse(content)
        # 应该处理null值
        assert isinstance(events, list)

    def test_special_characters_in_description(self):
        """测试描述中的特殊字符"""
        from src.parsers.json_parser import JsonDeviceParser

        content = json.dumps({
            "device_id": "ANESTHESIA_01",
            "timestamp": 1705312200000,
            "event_type": "DRUG_ADMIN",
            "description": "给药 \\n \\t \"quotes\" 和 <script>标签"
        })
        parser = JsonDeviceParser()
        events = parser.parse(content)
        assert len(events) == 1
        # 应该正确转义
        assert "\\n" in events[0].description or "quotes" in events[0].description

    def test_unicode_in_all_fields(self):
        """测试各字段的Unicode字符"""
        from src.parsers.json_parser import JsonDeviceParser

        content = json.dumps({
            "device_id": "设备_麻醉机_01",
            "timestamp": 1705312200000,
            "event_type": "麻醉诱导_测试",
            "description": "中文测试 测试医疗器械在手术室中的应用"
        })
        parser = JsonDeviceParser()
        events = parser.parse(content)
        assert len(events) == 1
        assert "设备_麻醉机_01" in events[0].device_id


if __name__ == "__main__":
    pytest.main([__file__, "-v"])