"""
配置文件加载模块
支持冲突检测阈值配置、异常注入概率、模拟手术参数
"""

import os
from dataclasses import dataclass, field
from typing import Dict, Any, Optional, List


@dataclass
class ConflictThresholds:
    """冲突检测阈值配置"""
    causality_violation_minutes: int = 2  # 因果矛盾阈值（分钟）
    event_gap_minutes: int = 5           # 事件空白阈值（分钟）
    time_overlap_seconds: int = 1         # 时间重叠阈值（秒）
    time_sequence_threshold_minutes: int = 5  # 时序跳步阈值（分钟）


@dataclass
class SimulatorParams:
    """模拟器参数配置"""
    anesthesia_duration_minutes: int = 60
    monitor_sampling_interval_seconds: int = 30
    infusion_pump_events_per_hour: int = 12
    robot_operation_steps: int = 20
    anomaly_injection_probability: float = 0.15


@dataclass
class OutputOptions:
    """输出选项配置"""
    show_raw_payload: bool = False
    show_conflict_details: bool = True
    color_output: bool = True
    export_format: str = "text"


@dataclass
class Config:
    """完整配置数据类"""
    thresholds: ConflictThresholds = field(default_factory=ConflictThresholds)
    simulator_params: SimulatorParams = field(default_factory=SimulatorParams)
    output_options: OutputOptions = field(default_factory=OutputOptions)
    expected_devices: List[str] = field(default_factory=lambda: ["anesthesia", "monitor", "infusion_pump", "robot"])

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Config':
        """从字典创建配置"""
        thresholds_data = data.get('thresholds', {})
        simulator_data = data.get('simulator_params', {})
        output_data = data.get('output_options', {})
        expected_devices = data.get('expected_devices', ["anesthesia", "monitor", "infusion_pump", "robot"])

        thresholds = ConflictThresholds(
            causality_violation_minutes=thresholds_data.get('causality_violation_minutes', 2),
            event_gap_minutes=thresholds_data.get('event_gap_minutes', 5),
            time_overlap_seconds=thresholds_data.get('time_overlap_seconds', 1),
            time_sequence_threshold_minutes=thresholds_data.get('time_sequence_threshold_minutes', 5)
        )

        simulator_params = SimulatorParams(
            anesthesia_duration_minutes=simulator_data.get('anesthesia_duration_minutes', 60),
            monitor_sampling_interval_seconds=simulator_data.get('monitor_sampling_interval_seconds', 30),
            infusion_pump_events_per_hour=simulator_data.get('infusion_pump_events_per_hour', 12),
            robot_operation_steps=simulator_data.get('robot_operation_steps', 20),
            anomaly_injection_probability=simulator_data.get('anomaly_injection_probability', 0.15)
        )

        output_options = OutputOptions(
            show_raw_payload=output_data.get('show_raw_payload', False),
            show_conflict_details=output_data.get('show_conflict_details', True),
            color_output=output_data.get('color_output', True),
            export_format=output_data.get('export_format', 'text')
        )

        return cls(
            thresholds=thresholds,
            simulator_params=simulator_params,
            output_options=output_options,
            expected_devices=expected_devices
        )


class ConfigLoader:
    """配置加载器类"""

    DEFAULT_CONFIG_NAME = "config.yaml"

    @staticmethod
    def load_config(config_path: Optional[str] = None) -> Config:
        """加载配置文件

        Args:
            config_path: 配置文件路径，如果为None则尝试加载默认配置文件

        Returns:
            Config: 配置对象
        """
        if config_path is None:
            # 尝试从默认位置加载
            config_path = os.path.join(os.getcwd(), ConfigLoader.DEFAULT_CONFIG_NAME)
            if not os.path.exists(config_path):
                # 尝试从项目根目录加载
                config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), ConfigLoader.DEFAULT_CONFIG_NAME)

        if not os.path.exists(config_path):
            # 返回默认配置
            return Config()

        try:
            import yaml
            with open(config_path, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)
            return Config.from_dict(data or {})
        except Exception as e:
            print(f"警告: 无法加载配置文件 {config_path} - {e}，使用默认配置")
            return Config()

    @staticmethod
    def save_config(config: Config, config_path: str):
        """保存配置到文件

        Args:
            config: 配置对象
            config_path: 配置文件路径
        """
        import yaml
        data = {
            'thresholds': {
                'causality_violation_minutes': config.thresholds.causality_violation_minutes,
                'event_gap_minutes': config.thresholds.event_gap_minutes,
                'time_overlap_seconds': config.thresholds.time_overlap_seconds,
                'time_sequence_threshold_minutes': config.thresholds.time_sequence_threshold_minutes
            },
            'simulator_params': {
                'anesthesia_duration_minutes': config.simulator_params.anesthesia_duration_minutes,
                'monitor_sampling_interval_seconds': config.simulator_params.monitor_sampling_interval_seconds,
                'infusion_pump_events_per_hour': config.simulator_params.infusion_pump_events_per_hour,
                'robot_operation_steps': config.simulator_params.robot_operation_steps,
                'anomaly_injection_probability': config.simulator_params.anomaly_injection_probability
            },
            'output_options': {
                'show_raw_payload': config.output_options.show_raw_payload,
                'show_conflict_details': config.output_options.show_conflict_details,
                'color_output': config.output_options.color_output,
                'export_format': config.output_options.export_format
            },
            'expected_devices': config.expected_devices
        }
        with open(config_path, 'w', encoding='utf-8') as f:
            yaml.dump(data, f, allow_unicode=True, default_flow_style=False)