"""
手术模拟器单元测试
"""

import pytest
import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.models import DeviceType
from src.simulator.simulator import (
    SurgerySimulator,
    AnesthesiaLogGenerator,
    MonitorLogGenerator,
    InfusionPumpLogGenerator,
    RobotLogGenerator,
    ConflictInjector
)


class TestAnesthesiaLogGenerator:
    """麻醉机日志生成器测试"""

    def test_generate_basic(self):
        """测试基本生成功能"""
        gen = AnesthesiaLogGenerator("TEST_ANES")
        start_time = 1700000000000
        events = gen.generate(start_time, duration_minutes=60)

        assert len(events) > 0
        assert all(e["device_id"] == "TEST_ANES" for e in events)
        assert all(e["device_type"] == "anesthesia" for e in events)
        assert all("timestamp" in e for e in events)
        assert all("event_type" in e for e in events)

    def test_induction_phase(self):
        """测试诱导阶段事件"""
        gen = AnesthesiaLogGenerator()
        start_time = 1700000000000
        events = gen.generate(start_time, duration_minutes=30)

        event_types = [e["event_type"] for e in events]
        assert "ANES_INDUCTION_START" in event_types
        assert "ANES_INDUCTION_INTUBATE" in event_types
        assert "ANES_WAKEUP_COMPLETE" in event_types

    def test_timestamp_ordering(self):
        """测试时间戳递增"""
        gen = AnesthesiaLogGenerator()
        start_time = 1700000000000
        events = gen.generate(start_time, duration_minutes=60)

        timestamps = [e["timestamp"] for e in events]
        assert timestamps == sorted(timestamps)


class TestMonitorLogGenerator:
    """监护仪日志生成器测试"""

    def test_generate_basic(self):
        """测试基本生成功能"""
        gen = MonitorLogGenerator("TEST_MON")
        start_time = 1700000000000
        events = gen.generate(start_time, duration_minutes=30)

        assert len(events) == 60  # 30分钟，每30秒一次

        # 检查第一条和最后一条的时间差（60个事件，59个间隔）
        time_diff = events[-1]["timestamp"] - events[0]["timestamp"]
        assert time_diff == 59 * 30000  # 59个间隔

    def test_vital_signs_format(self):
        """测试生命体征数据格式"""
        gen = MonitorLogGenerator()
        start_time = 1700000000000
        events = gen.generate(start_time, duration_minutes=10)

        for event in events[:5]:
            assert event["event_type"] == "VITAL_SIGNS"
            payload = event["raw_payload"]
            assert "heart_rate" in payload
            assert "systolic_bp" in payload
            assert "diastolic_bp" in payload
            assert "spo2" in payload

    def test_anomaly_injection(self):
        """测试异常注入"""
        gen = MonitorLogGenerator()
        start_time = 1700000000000

        # 多次运行取平均，确保因果矛盾注入生效
        anomaly_detected = False
        for _ in range(5):
            events_anomaly = gen.generate(start_time, duration_minutes=30, inject_anomalies=True)
            bp_values = [e["raw_payload"]["systolic_bp"] for e in events_anomaly]
            # 异常模式下血压峰值应该明显高于基础值(120)+正常波动(15)=135
            if max(bp_values) > 140:
                anomaly_detected = True
                break

        assert anomaly_detected, "异常注入后应该能检测到血压异常升高"


class TestInfusionPumpLogGenerator:
    """输液泵日志生成器测试"""

    def test_generate_basic(self):
        """测试基本生成功能"""
        gen = InfusionPumpLogGenerator("TEST_INFUS")
        start_time = 1700000000000
        events = gen.generate(start_time, duration_minutes=30)

        assert len(events) > 0
        event_types = [e["event_type"] for e in events]
        assert "INFUS_START" in event_types
        assert "INFUS_END" in event_types

    def test_rate_recording(self):
        """测试速率记录"""
        gen = InfusionPumpLogGenerator()
        start_time = 1700000000000
        events = gen.generate(start_time, duration_minutes=30)

        rate_events = [e for e in events if e["event_type"] == "INFUS_RATE"]
        assert len(rate_events) > 0

        for event in rate_events:
            payload = event["raw_payload"]
            assert "set_rate" in payload
            assert "actual_rate" in payload


class TestRobotLogGenerator:
    """手术机器人日志生成器测试"""

    def test_generate_basic(self):
        """测试基本生成功能"""
        gen = RobotLogGenerator("TEST_ROBOT")
        start_time = 1700000000000
        events = gen.generate(start_time, duration_minutes=120)

        assert len(events) > 0

        event_types = [e["event_type"] for e in events]
        assert "ROBOT_DOCK" in event_types
        assert "ROBOT_COMPLETE" in event_types

    def test_timestamp_ordering(self):
        """测试时间戳递增"""
        gen = RobotLogGenerator()
        start_time = 1700000000000
        events = gen.generate(start_time, duration_minutes=120)

        timestamps = [e["timestamp"] for e in events]
        assert timestamps == sorted(timestamps)


class TestConflictInjector:
    """冲突注入器测试"""

    def test_time_overlap_injection(self):
        """测试时间重叠注入"""
        injector = ConflictInjector()
        events = [
            {"device_id": "D1", "device_type": "monitor", "timestamp": 1000, "event_type": "E1", "description": "Test", "raw_payload": {}},
            {"device_id": "D1", "device_type": "monitor", "timestamp": 2000, "event_type": "E2", "description": "Test", "raw_payload": {}},
        ]

        result = injector.inject_time_overlap(events, "D1", 1500, 2500)
        assert len(result) == 3  # 新增了一个重叠事件

    def test_event_gap_injection(self):
        """测试事件空白注入"""
        injector = ConflictInjector()
        events = [
            {"device_id": "D1", "device_type": "monitor", "timestamp": 1000, "event_type": "E1", "description": "Test", "raw_payload": {}},
            {"device_id": "D1", "device_type": "monitor", "timestamp": 5000, "event_type": "E2", "description": "Test", "raw_payload": {}},
            {"device_id": "D1", "device_type": "monitor", "timestamp": 9000, "event_type": "E3", "description": "Test", "raw_payload": {}},
        ]

        # 删除时间在3000-7000范围内的事件，造成空白
        result = injector.inject_event_gap(events, "D1", 3000, 7000)
        assert len(result) == 2  # 删除了中间的事件


class TestSurgerySimulator:
    """手术模拟器集成测试"""

    def test_generate_normal_surgery(self):
        """测试生成正常手术"""
        sim = SurgerySimulator()
        result = sim.generate("test_surgery_001", duration_minutes=60, inject_anomalies=False)

        assert DeviceType.ANESTHESIA in result
        assert DeviceType.MONITOR in result
        assert DeviceType.INFUSION_PUMP in result
        assert DeviceType.ROBOT in result

        # 各设备应有事件
        assert len(result[DeviceType.ANESTHESIA]) > 0
        assert len(result[DeviceType.MONITOR]) > 0
        assert len(result[DeviceType.INFUSION_PUMP]) > 0
        assert len(result[DeviceType.ROBOT]) > 0

    def test_generate_with_anomalies(self):
        """测试生成带异常的手术"""
        sim = SurgerySimulator()
        result = sim.generate("test_surgery_002", duration_minutes=60, inject_anomalies=True)

        assert DeviceType.ANESTHESIA in result
        assert DeviceType.MONITOR in result
        # 带异常的数据应该也能正常生成
        assert len(result[DeviceType.MONITOR]) > 0

    def test_reproducibility(self):
        """测试可重现性：相同seed应生成相同数据"""
        sim1 = SurgerySimulator()
        sim2 = SurgerySimulator()

        result1 = sim1.generate("reproduce_test", duration_minutes=30, inject_anomalies=False)
        result2 = sim2.generate("reproduce_test", duration_minutes=30, inject_anomalies=False)

        for device_type in [DeviceType.ANESTHESIA, DeviceType.MONITOR, DeviceType.INFUSION_PUMP, DeviceType.ROBOT]:
            assert len(result1[device_type]) == len(result2[device_type])
            for e1, e2 in zip(result1[device_type], result2[device_type]):
                assert e1["timestamp"] == e2["timestamp"]
                assert e1["event_type"] == e2["event_type"]

    def test_generate_surgery_log(self):
        """测试生成JSON字符串格式"""
        sim = SurgerySimulator()
        result = sim.generate_surgery_log("test_json", inject_anomalies=False)

        for device_type, json_str in result.items():
            # 应该能正确解析为JSON
            parsed = json.loads(json_str)
            assert isinstance(parsed, list)
            assert len(parsed) > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])