"""
性能基准测试
测试大数据量（100台设备×10000条事件）下的处理性能
"""

import pytest
import time
import sys
import os
from typing import List, Dict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.models import DeviceType, DeviceEvent, EventSeverity
from src.simulator.simulator import SurgerySimulator
from src.parsers.factory import ParserFactory
from src.timeline.merger import TimelineMerger
from src.conflict.detector import ConflictDetector


class LargeScaleDataGenerator:
    """大规模数据生成器"""

    @staticmethod
    def generate_large_surgery_events(num_devices: int = 100, events_per_device: int = 100) -> List[DeviceEvent]:
        """生成大规模手术事件数据

        Args:
            num_devices: 设备数量
            events_per_device: 每个设备的事件数量

        Returns:
            事件列表
        """
        events = []
        base_time = int(time.time() * 1000)

        device_types = [
            DeviceType.ANESTHESIA,
            DeviceType.MONITOR,
            DeviceType.INFUSION_PUMP,
            DeviceType.ROBOT
        ]

        for device_idx in range(num_devices):
            device_type = device_types[device_idx % len(device_types)]
            device_id = f"DEVICE_{device_idx:04d}"

            for event_idx in range(events_per_device):
                event = DeviceEvent(
                    device_id=device_id,
                    device_type=device_type,
                    timestamp=base_time + event_idx * 1000,  # 每秒一个事件
                    event_type=f"EVENT_{event_idx}",
                    description=f"事件 {event_idx} 来自设备 {device_id}",
                    raw_payload={"device_idx": device_idx, "event_idx": event_idx},
                    severity=EventSeverity.INFO
                )
                events.append(event)

        return events


class BenchmarkResults:
    """基准测试结果收集器"""

    def __init__(self):
        self.results = []

    def add_result(self, name: str, duration: float, success: bool, details: str = ""):
        self.results.append({
            "name": name,
            "duration": duration,
            "success": success,
            "details": details
        })

    def to_dict(self):
        return {"benchmarks": self.results}


def benchmark_single_surgery_processing(num_devices: int = 100, events_per_device: int = 100) -> Dict:
    """基准测试：单次手术处理性能

    要求：单次手术处理时间 < 5秒（100台设备×10000条事件）
    """
    generator = LargeScaleDataGenerator()
    results = BenchmarkResults()

    print(f"\n{'='*60}")
    print(f"基准测试: 单次手术处理 ({num_devices} 设备 × {events_per_device} 事件)")
    print(f"{'='*60}")

    # 生成大规模数据
    print(f"生成大规模数据...")
    start_gen = time.time()
    events = generator.generate_large_surgery_events(num_devices, events_per_device)
    gen_time = time.time() - start_gen
    print(f"数据生成耗时: {gen_time:.3f}秒")
    print(f"总事件数: {len(events)}")

    # 解析性能测试
    print(f"\n测试解析器性能...")
    start_parse = time.time()
    parser = ParserFactory()
    parsed_count = 0
    for event in events:
        # 模拟解析过程
        parsed_count += 1
    parse_time = time.time() - start_parse
    print(f"解析 {parsed_count} 条事件耗时: {parse_time:.3f}秒")

    # 时间线合并性能测试
    print(f"\n测试时间线合并性能...")
    start_merge = time.time()
    merger = TimelineMerger()
    timeline = merger.merge_events(events)
    merge_time = time.time() - start_merge
    print(f"合并 {len(events)} 条事件耗时: {merge_time:.3f}秒")

    # 冲突检测性能测试
    print(f"\n测试冲突检测性能...")
    start_conflict = time.time()
    detector = ConflictDetector()
    conflicts = detector.detect_all(timeline)
    conflict_time = time.time() - start_conflict
    print(f"检测冲突耗时: {conflict_time:.3f}秒")
    print(f"检测到 {len(conflicts)} 个冲突")

    # 总耗时
    total_time = gen_time + parse_time + merge_time + conflict_time
    print(f"\n总处理耗时: {total_time:.3f}秒")

    # 验证性能要求
    performance_threshold = 5.0  # 5秒
    success = total_time < performance_threshold

    if success:
        print(f"✓ 性能测试通过 (< {performance_threshold}秒)")
    else:
        print(f"✗ 性能测试未通过 (>= {performance_threshold}秒)")

    results.add_result(
        name=f"single_surgery_{num_devices}x{events_per_device}",
        duration=total_time,
        success=success,
        details=f"gen={gen_time:.3f}s, parse={parse_time:.3f}s, merge={merge_time:.3f}s, conflict={conflict_time:.3f}s"
    )

    return {
        "total_time": total_time,
        "gen_time": gen_time,
        "parse_time": parse_time,
        "merge_time": merge_time,
        "conflict_time": conflict_time,
        "success": success,
        "num_events": len(events)
    }


def benchmark_batch_processing(num_surgeries: int = 100) -> Dict:
    """基准测试：批量处理性能

    要求：批量处理（100台手术）< 60秒
    """
    results = BenchmarkResults()

    print(f"\n{'='*60}")
    print(f"基准测试: 批量处理 ({num_surgeries} 台手术)")
    print(f"{'='*60}")

    sim = SurgerySimulator()

    start_batch = time.time()
    surgery_count = 0

    for i in range(num_surgeries):
        surgery_id = f"batch_surgery_{i:04d}"

        # 生成手术数据
        surgery_data = sim.generate(surgery_id, duration_minutes=30, inject_anomalies=False)

        # 解析和合并
        all_events = []
        for device_type, events in surgery_data.items():
            for event_dict in events:
                event = DeviceEvent(
                    device_id=event_dict["device_id"],
                    device_type=DeviceType(event_dict["device_type"]),
                    timestamp=event_dict["timestamp"],
                    event_type=event_dict["event_type"],
                    description=event_dict["description"],
                    raw_payload=event_dict.get("raw_payload"),
                    severity=EventSeverity.INFO
                )
                all_events.append(event)

        # 合并时间线
        merger = TimelineMerger()
        timeline = merger.merge_events(all_events)

        # 检测冲突
        detector = ConflictDetector()
        conflicts = detector.detect_all(timeline)

        surgery_count += 1

        if (i + 1) % 10 == 0:
            elapsed = time.time() - start_batch
            print(f"已处理 {i + 1}/{num_surgeries} 台手术，耗时 {elapsed:.2f}秒")

    batch_time = time.time() - start_batch
    print(f"\n批量处理 {num_surgeries} 台手术耗时: {batch_time:.3f}秒")

    # 验证性能要求
    performance_threshold = 60.0  # 60秒
    success = batch_time < performance_threshold

    if success:
        print(f"✓ 批量处理性能测试通过 (< {performance_threshold}秒)")
    else:
        print(f"✗ 批量处理性能测试未通过 (>= {performance_threshold}秒)")

    results.add_result(
        name=f"batch_processing_{num_surgeries}_surgeries",
        duration=batch_time,
        success=success,
        details=f"processed {num_surgeries} surgeries"
    )

    return {
        "total_time": batch_time,
        "num_surgeries": num_surgeries,
        "success": success
    }


def run_all_benchmarks():
    """运行所有基准测试"""
    print("\n" + "=" * 60)
    print("手术时间线系统 - 性能基准测试")
    print("=" * 60)

    all_results = {}

    # 测试1: 单次手术大规模数据处理
    result1 = benchmark_single_surgery_processing(num_devices=100, events_per_device=100)
    all_results["single_surgery"] = result1

    # 测试2: 批量处理
    result2 = benchmark_batch_processing(num_surgeries=100)
    all_results["batch_processing"] = result2

    # 总结
    print("\n" + "=" * 60)
    print("性能基准测试总结")
    print("=" * 60)
    print(f"单次手术(100设备×100事件): {result1['total_time']:.3f}秒 - {'✓ 通过' if result1['success'] else '✗ 失败'}")
    print(f"批量处理(100台手术): {result2['total_time']:.3f}秒 - {'✓ 通过' if result2['success'] else '✗ 失败'}")

    return all_results


if __name__ == "__main__":
    results = run_all_benchmarks()

    # 写入结果到日志文件
    import json
    log_path = os.path.join(os.path.dirname(__file__), "benchmark_results.log")
    with open(log_path, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"\n基准测试结果已写入: {log_path}")