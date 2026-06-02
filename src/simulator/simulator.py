"""
手术模拟器
生成模拟手术设备日志数据，支持正常手术和异常注入
"""

import random
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.models import DeviceType, DeviceEvent, EventSeverity


class AnesthesiaLogGenerator:
    """麻醉机日志生成器

    生成标准麻醉机日志，包含诱导、给药、维持、苏醒各阶段事件
    """

    def __init__(self, device_id: str = "ANES_001"):
        self.device_id = device_id

    def generate(self, start_time: int, duration_minutes: int = 120,
                 inject_anomalies: bool = False) -> List[Dict]:
        """生成麻醉机日志

        Args:
            start_time: 手术开始时间戳（毫秒）
            duration_minutes: 手术持续时间（分钟）
            inject_anomalies: 是否注入异常

        Returns:
            麻醉机事件列表
        """
        events = []
        current_time = start_time

        # 麻醉诱导阶段 (0-10分钟)
        induction_events = [
            ("ANES_INDUCTION_START", "麻醉诱导开始"),
            ("ANES_INDUCTION_DRUG", "静脉推注丙泊酚 200mg"),
            ("ANES_INDUCTION_INTUBATE", "气管插管成功"),
            ("ANES_INDUCTION_VENTILATE", "机械通气开始"),
        ]

        for event_type, desc in induction_events:
            events.append({
                "device_id": self.device_id,
                "device_type": "anesthesia",
                "timestamp": current_time,
                "event_type": event_type,
                "description": desc,
                "raw_payload": {"surgery_id": f"surgery_{start_time}"}
            })
            current_time += random.randint(60000, 150000)  # 1-2.5分钟

        # 给药阶段 (10-60分钟) - 持续给药
        maintenance_start = current_time
        drug_events = [
            ("ANES_MAINTENANCE_SEVO", "七氟烷维持 2.0%"),
            ("ANES_MAINTENANCE_FENTANYL", "追加芬太尼 0.1mg"),
            ("ANES_MAINTENANCE_ROCURONIUM", "追加罗库溴铵 50mg"),
        ]

        # 每10分钟给药一次
        num_maintenance_cycles = max(1, (duration_minutes - 10) // 10)
        for cycle in range(num_maintenance_cycles):
            for event_type, desc in drug_events:
                events.append({
                    "device_id": self.device_id,
                    "device_type": "anesthesia",
                    "timestamp": current_time,
                    "event_type": event_type,
                    "description": desc,
                    "raw_payload": {"surgery_id": f"surgery_{start_time}"}
                })
                current_time += random.randint(300000, 600000)  # 5-10分钟

        # 苏醒阶段 (最后10分钟) - 直接在当前时间基础上继续
        # 不要跳回到计算出的wakeup_time，避免时间乱序
        wakeup_events = [
            ("ANES_WAKEUP_STOP", "停止七氟烷吸入"),
            ("ANES_WAKEUP_EXTUBATE", "拔除气管导管"),
            ("ANES_WAKEUP_COMPLETE", "麻醉苏醒完成"),
        ]

        for event_type, desc in wakeup_events:
            events.append({
                "device_id": self.device_id,
                "device_type": "anesthesia",
                "timestamp": current_time,
                "event_type": event_type,
                "description": desc,
                "raw_payload": {"surgery_id": f"surgery_{start_time}"}
            })
            current_time += random.randint(120000, 300000)  # 2-5分钟

        return events


class MonitorLogGenerator:
    """监护仪日志生成器

    生成标准监护仪日志，包含心率、血压、血氧等生命体征数据
    """

    def __init__(self, device_id: str = "MON_001"):
        self.device_id = device_id

    def generate(self, start_time: int, duration_minutes: int = 120,
                 inject_anomalies: bool = False) -> List[Dict]:
        """生成监护仪日志

        Args:
            start_time: 手术开始时间戳（毫秒）
            duration_minutes: 手术持续时间（分钟）
            inject_anomalies: 是否注入异常（会导致某些生命体征异常）

        Returns:
            监护仪事件列表
        """
        events = []
        current_time = start_time

        # 基础生命体征范围
        base_hr = 75  # 心率基础值
        base_sbp = 120  # 收缩压基础值
        base_dbp = 80  # 舒张压基础值
        base_spo2 = 98  # 血氧基础值

        # 每30秒采集一次
        num_samples = duration_minutes * 2

        for i in range(num_samples):
            hr = base_hr + random.randint(-10, 10)
            sbp = base_sbp + random.randint(-15, 15)
            dbp = base_dbp + random.randint(-10, 10)
            spo2 = base_spo2

            events.append({
                "device_id": self.device_id,
                "device_type": "monitor",
                "timestamp": current_time,
                "event_type": "VITAL_SIGNS",
                "description": f"HR:{hr} BP:{sbp}/{dbp} SpO2:{spo2}%",
                "raw_payload": {
                    "surgery_id": f"surgery_{start_time}",
                    "heart_rate": hr,
                    "systolic_bp": sbp,
                    "diastolic_bp": dbp,
                    "spo2": spo2,
                    "respiration_rate": random.randint(12, 20),
                    "temperature": round(36.5 + random.random(), 1)
                }
            })

            current_time += 30000  # 30秒

        # 因果矛盾异常：给药后血压应该下降但不下降
        # 在手术后中期注入，通过修改已生成的事件来实现
        if inject_anomalies and random.random() < 0.7:
            # 找到手术中期的事件（约30-60分钟位置）
            mid_start = duration_minutes // 4
            mid_end = duration_minutes // 2
            for event in events[mid_start * 2:mid_end * 2]:
                if event["event_type"] == "VITAL_SIGNS":
                    # 血压异常升高
                    event["raw_payload"]["systolic_bp"] += random.randint(20, 35)
                    event["raw_payload"]["heart_rate"] += random.randint(5, 15)
                    event["description"] = f"HR:{event['raw_payload']['heart_rate']} BP:{event['raw_payload']['systolic_bp']}/{event['raw_payload']['diastolic_bp']} SpO2:{event['raw_payload']['spo2']}%"

        return events


class InfusionPumpLogGenerator:
    """输液泵日志生成器

    生成输液泵日志，包含滴速设定与实际值
    """

    def __init__(self, device_id: str = "INFUS_001"):
        self.device_id = device_id

    def generate(self, start_time: int, duration_minutes: int = 120,
                 inject_anomalies: bool = False) -> List[Dict]:
        """生成输液泵日志

        Args:
            start_time: 手术开始时间戳（毫秒）
            duration_minutes: 手术持续时间（分钟）
            inject_anomalies: 是否注入异常

        Returns:
            输液泵事件列表
        """
        events = []
        current_time = start_time

        # 初始设定
        events.append({
            "device_id": self.device_id,
            "device_type": "infusion_pump",
            "timestamp": current_time,
            "event_type": "INFUS_START",
            "description": "输液泵启动 设定速率:50mL/h",
            "raw_payload": {
                "surgery_id": f"surgery_{start_time}",
                "set_rate": 50,
                "actual_rate": 50,
                "volume_remaining": 500
            }
        })
        current_time += 60000

        # 每5分钟记录一次
        num_records = duration_minutes // 5
        for i in range(num_records):
            set_rate = 50 + random.randint(-5, 5)
            actual_rate = set_rate + random.randint(-3, 3)  # 实际滴速有小幅波动

            events.append({
                "device_id": self.device_id,
                "device_type": "infusion_pump",
                "timestamp": current_time,
                "event_type": "INFUS_RATE",
                "description": f"输液速率 设定:{set_rate}mL/h 实际:{actual_rate}mL/h",
                "raw_payload": {
                    "surgery_id": f"surgery_{start_time}",
                    "set_rate": set_rate,
                    "actual_rate": actual_rate,
                    "volume_remaining": max(0, 500 - (i + 1) * 5)
                }
            })
            current_time += 300000  # 5分钟

        # 结束
        events.append({
            "device_id": self.device_id,
            "device_type": "infusion_pump",
            "timestamp": current_time,
            "event_type": "INFUS_END",
            "description": "输液泵结束",
            "raw_payload": {
                "surgery_id": f"surgery_{start_time}",
                "total_volume": 500,
                "duration": duration_minutes
            }
        })

        return events


class RobotLogGenerator:
    """手术机器人日志生成器

    生成达芬奇手术机器人日志，包含操作步骤
    """

    def __init__(self, device_id: str = "ROBOT_001"):
        self.device_id = device_id

    def generate(self, start_time: int, duration_minutes: int = 120,
                 inject_anomalies: bool = False) -> List[Dict]:
        """生成手术机器人日志

        Args:
            start_time: 手术开始时间戳（毫秒）
            duration_minutes: 手术持续时间（分钟）
            inject_anomalies: 是否注入异常

        Returns:
            手术机器人事件列表
        """
        events = []
        current_time = start_time + 10 * 60 * 1000  # 手术开始10分钟后机器人才启动

        robot_steps = [
            ("ROBOT_DOCK", "手术机器人对接完成"),
            ("ROBOT_TROCAR", "穿刺器置入成功"),
            ("ROBOT_INSTRUMENT", "器械臂部署完成"),
            ("ROBOT_VISION", "视觉系统标定完成"),
            ("ROBOT_CUT", "开始切割组织"),
            ("ROBOT_COAG", "电凝止血"),
            ("ROBOT_SUTURE", "缝合操作"),
            ("ROBOT_WRIST", "腕部微调"),
            ("ROBOT_COMPLETE", "机器人手术操作完成"),
        ]

        # 时间重叠异常：某些步骤时间重叠
        time_overlap_indices = []
        if inject_anomalies and random.random() < 0.6:
            # 随机选择两个步骤产生时间重叠
            time_overlap_indices = random.sample(range(1, len(robot_steps) - 1), 2)

        for idx, (event_type, desc) in enumerate(robot_steps):
            events.append({
                "device_id": self.device_id,
                "device_type": "robot",
                "timestamp": current_time,
                "event_type": event_type,
                "description": desc,
                "raw_payload": {"surgery_id": f"surgery_{start_time}"}
            })

            # 时间重叠异常注入
            if idx in time_overlap_indices:
                current_time += random.randint(30000, 60000)  # 重叠1分钟
            else:
                current_time += random.randint(180000, 600000)  # 3-10分钟

        return events


class ConflictInjector:
    """冲突注入器

    向正常的手术日志中注入各类异常，用于测试冲突检测功能
    """

    def __init__(self):
        self.conflict_types = [
            "time_overlap",
            "causality_violation",
            "event_gap",
            "time_sequence_violation"
        ]

    def inject_time_overlap(self, events: List[Dict],
                           device_id: str, overlap_start: int,
                           overlap_end: int) -> List[Dict]:
        """注入时间重叠冲突

        让同一设备在同一时间段产生两条事件
        """
        overlap_event = {
            "device_id": device_id,
            "device_type": events[0]["device_type"] if events else "monitor",
            "timestamp": overlap_start + 1000,  # 稍微偏移
            "event_type": "INJECTED_CONFLICT",
            "description": "[冲突] 时间重叠事件",
            "raw_payload": {"conflict_type": "time_overlap", "overlap_start": overlap_start, "overlap_end": overlap_end}
        }
        events.append(overlap_event)
        return events

    def inject_event_gap(self, events: List[Dict], device_id: str,
                         gap_start: int, gap_end: int) -> List[Dict]:
        """注入事件空白冲突

        在预期活跃的时间段内没有任何事件
        """
        # 这个通过删除中间事件来模拟
        return [e for e in events if not (gap_start <= e["timestamp"] <= gap_end)]

    def inject_time_sequence_violation(self, events: List[Dict]) -> List[Dict]:
        """注入时序跳步冲突

        手术结束先于手术开始等明显时序错误
        """
        if not events:
            return events

        # 找到手术开始事件
        for e in events:
            if e["event_type"] == "ANES_INDUCTION_START":
                # 将其时间改到手术结束之后
                end_time = max(e["timestamp"] for e in events if e["timestamp"] > e["timestamp"])
                e["timestamp"] = end_time + 60000  # 手术结束后1分钟
                e["raw_payload"]["conflict_type"] = "time_sequence_violation"
                break

        return events


class SurgerySimulator:
    """手术模拟器主类

    整合所有设备日志生成器，支持正常手术和异常注入
    """

    def __init__(self):
        self.anesthesia_gen = AnesthesiaLogGenerator("ANES_001")
        self.monitor_gen = MonitorLogGenerator("MON_001")
        self.infusion_gen = InfusionPumpLogGenerator("INFUS_001")
        self.robot_gen = RobotLogGenerator("ROBOT_001")
        self.conflict_injector = ConflictInjector()

    def generate(self, surgery_id: str, duration_minutes: int = 120,
                 inject_anomalies: bool = False,
                 anomaly_types: Optional[List[str]] = None) -> Dict[DeviceType, List[Dict]]:
        """生成完整手术日志

        Args:
            surgery_id: 手术ID
            duration_minutes: 手术持续时间（分钟）
            inject_anomalies: 是否注入异常
            anomaly_types: 指定注入的异常类型列表

        Returns:
            各设备日志字典，key为设备类型，value为事件列表
        """
        # 使用手术ID的哈希值作为随机种子的一部分，确保可重现
        random.seed(hash(surgery_id) % (2**32))
        base_time = int(datetime.now().timestamp() * 1000)

        result = {}

        # 生成各设备日志
        result[DeviceType.ANESTHESIA] = self.anesthesia_gen.generate(
            base_time, duration_minutes, inject_anomalies
        )
        result[DeviceType.MONITOR] = self.monitor_gen.generate(
            base_time, duration_minutes, inject_anomalies
        )
        result[DeviceType.INFUSION_PUMP] = self.infusion_gen.generate(
            base_time, duration_minutes, inject_anomalies
        )
        result[DeviceType.ROBOT] = self.robot_gen.generate(
            base_time, duration_minutes, inject_anomalies
        )

        return result

    def generate_surgery_log(self, surgery_id: str, inject_anomalies: bool = False,
                             anomaly_types: Optional[List[str]] = None) -> Dict[DeviceType, str]:
        """生成手术日志并转换为字符串格式

        Args:
            surgery_id: 手术ID
            inject_anomalies: 是否注入异常
            anomaly_types: 指定注入的异常类型列表

        Returns:
            各设备日志字符串字典，key为设备类型，value为JSON字符串
        """
        events_dict = self.generate(surgery_id, inject_anomalies=inject_anomalies,
                                    anomaly_types=anomaly_types)

        result = {}
        for device_type, events in events_dict.items():
            result[device_type] = json.dumps(events, ensure_ascii=False)

        return result


def generate_surgery_log(surgery_id: str, inject_anomalies: bool = False,
                        anomaly_types: Optional[List[str]] = None) -> Dict[DeviceType, str]:
    """生成手术日志的便捷函数

    Args:
        surgery_id: 手术ID
        inject_anomalies: 是否注入异常
        anomaly_types: 指定注入的异常类型列表

    Returns:
        各设备日志字符串字典
    """
    sim = SurgerySimulator()
    return sim.generate_surgery_log(surgery_id, inject_anomalies, anomaly_types)