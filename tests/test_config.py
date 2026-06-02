"""
测试配置文件加载模块
"""

import pytest
import os
import tempfile
from src.config import Config, ConfigLoader, ConflictThresholds, SimulatorParams, OutputOptions


class TestConflictThresholds:
    """测试冲突阈值配置"""

    def test_default_values(self):
        """测试默认值"""
        thresholds = ConflictThresholds()
        assert thresholds.causality_violation_minutes == 2
        assert thresholds.event_gap_minutes == 5
        assert thresholds.time_overlap_seconds == 1
        assert thresholds.time_sequence_threshold_minutes == 5

    def test_custom_values(self):
        """测试自定义值"""
        thresholds = ConflictThresholds(
            causality_violation_minutes=5,
            event_gap_minutes=10,
            time_overlap_seconds=2,
            time_sequence_threshold_minutes=10
        )
        assert thresholds.causality_violation_minutes == 5
        assert thresholds.event_gap_minutes == 10
        assert thresholds.time_overlap_seconds == 2
        assert thresholds.time_sequence_threshold_minutes == 10


class TestSimulatorParams:
    """测试模拟器参数配置"""

    def test_default_values(self):
        """测试默认值"""
        params = SimulatorParams()
        assert params.anesthesia_duration_minutes == 60
        assert params.monitor_sampling_interval_seconds == 30
        assert params.infusion_pump_events_per_hour == 12
        assert params.robot_operation_steps == 20
        assert params.anomaly_injection_probability == 0.15


class TestOutputOptions:
    """测试输出选项配置"""

    def test_default_values(self):
        """测试默认值"""
        options = OutputOptions()
        assert options.show_raw_payload is False
        assert options.show_conflict_details is True
        assert options.color_output is True
        assert options.export_format == "text"


class TestConfig:
    """测试完整配置数据类"""

    def test_default_config(self):
        """测试默认配置"""
        config = Config()
        assert config.thresholds.causality_violation_minutes == 2
        assert config.simulator_params.anesthesia_duration_minutes == 60
        assert config.expected_devices == ["anesthesia", "monitor", "infusion_pump", "robot"]

    def test_from_dict(self):
        """测试从字典创建配置"""
        data = {
            'thresholds': {
                'causality_violation_minutes': 3,
                'event_gap_minutes': 10
            },
            'simulator_params': {
                'anesthesia_duration_minutes': 120
            },
            'output_options': {
                'show_raw_payload': True
            },
            'expected_devices': ['anesthesia', 'monitor']
        }
        config = Config.from_dict(data)
        assert config.thresholds.causality_violation_minutes == 3
        assert config.thresholds.event_gap_minutes == 10
        assert config.simulator_params.anesthesia_duration_minutes == 120
        assert config.output_options.show_raw_payload is True
        assert config.expected_devices == ['anesthesia', 'monitor']

    def test_from_dict_with_missing_values(self):
        """测试从字典创建配置时缺失值使用默认值"""
        data = {}
        config = Config.from_dict(data)
        assert config.thresholds.causality_violation_minutes == 2
        assert config.simulator_params.anesthesia_duration_minutes == 60


class TestConfigLoader:
    """测试配置加载器"""

    def test_load_config_from_file(self):
        """测试从文件加载配置"""
        config_content = """
thresholds:
  causality_violation_minutes: 3
  event_gap_minutes: 10

simulator_params:
  anesthesia_duration_minutes: 120

output_options:
  show_raw_payload: true

expected_devices:
  - anesthesia
  - monitor
"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False, encoding='utf-8') as f:
            f.write(config_content)
            config_path = f.name

        try:
            config = ConfigLoader.load_config(config_path)
            assert config.thresholds.causality_violation_minutes == 3
            assert config.thresholds.event_gap_minutes == 10
            assert config.simulator_params.anesthesia_duration_minutes == 120
            assert config.output_options.show_raw_payload is True
            assert config.expected_devices == ['anesthesia', 'monitor']
        finally:
            os.unlink(config_path)

    def test_load_config_file_not_found(self):
        """测试加载不存在的配置文件返回默认配置"""
        config = ConfigLoader.load_config('/nonexistent/path/config.yaml')
        assert config.thresholds.causality_violation_minutes == 2
        assert config.simulator_params.anesthesia_duration_minutes == 60

    def test_save_and_load_config(self):
        """测试保存和加载配置"""
        config = Config()
        config.thresholds.causality_violation_minutes = 8
        config.simulator_params.anesthesia_duration_minutes = 90

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False, encoding='utf-8') as f:
            config_path = f.name

        try:
            ConfigLoader.save_config(config, config_path)
            loaded_config = ConfigLoader.load_config(config_path)
            assert loaded_config.thresholds.causality_violation_minutes == 8
            assert loaded_config.simulator_params.anesthesia_duration_minutes == 90
        finally:
            os.unlink(config_path)