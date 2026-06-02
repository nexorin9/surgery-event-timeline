"""
手术室多设备日志串联时间线系统 - CLI主入口
支持 --input（文件/目录）、--output（报告路径）、--format（自动检测/指定格式）、--verbose、--version 参数
"""

import argparse
import sys
import os
from datetime import datetime
from typing import List, Dict, Optional

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.models import DeviceEvent, MergedTimeline, DeviceType, Conflict, EventGap, AggregateStats
from src.parsers.factory import ParserFactory
from src.timeline.merger import TimelineMerger
from src.conflict.detector import ConflictDetector
from src.render.renderer import TimelineRenderer
from src.simulator.simulator import SurgerySimulator


def parse_args() -> argparse.Namespace:
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        prog="surgery-event-timeline",
        description="手术室多设备日志串联时间线系统 - 解析麻醉机、监护仪、输液泵、手术机器人日志，提取时间戳事件，合并成完整手术事件链，标出设备间时序冲突与空白"
    )

    parser.add_argument(
        "--input", "-i",
        required=True,
        help="输入日志文件路径或包含日志文件的目录路径"
    )

    parser.add_argument(
        "--output", "-o",
        help="输出报告文件路径（可选，默认输出到控制台）"
    )

    parser.add_argument(
        "--format", "-f",
        choices=["auto", "json", "csv", "text"],
        default="auto",
        help="日志格式类型（默认: auto 自动检测）"
    )

    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="显示详细的冲突信息和调试信息"
    )

    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s 1.0.0"
    )

    parser.add_argument(
        "--config",
        help="配置文件路径（YAML格式）"
    )

    parser.add_argument(
        "--export",
        choices=["json", "text", "markdown"],
        help="导出报告格式（需要配合 --output 使用）"
    )

    parser.add_argument(
        "--summary",
        action="store_true",
        help="批量处理模式：输出汇总统计报告"
    )

    return parser.parse_args()


def load_log_file(file_path: str) -> str:
    """加载日志文件内容"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        print(f"错误: 文件不存在 - {file_path}")
        sys.exit(1)
    except UnicodeDecodeError:
        # 尝试其他编码
        try:
            with open(file_path, 'r', encoding='gbk') as f:
                return f.read()
        except Exception as e:
            print(f"错误: 无法读取文件 {file_path} - {e}")
            sys.exit(1)


def load_logs_from_directory(dir_path: str) -> Dict[str, str]:
    """从目录加载所有日志文件"""
    logs = {}
    try:
        for filename in os.listdir(dir_path):
            file_path = os.path.join(dir_path, filename)
            if os.path.isfile(file_path) and filename.endswith(('.json', '.csv', '.txt', '.log')):
                logs[filename] = load_log_file(file_path)
    except Exception as e:
        print(f"错误: 无法读取目录 {dir_path} - {e}")
        sys.exit(1)
    return logs


def parse_logs(raw: str, format_type: str = "auto") -> List[DeviceEvent]:
    """解析日志内容"""
    try:
        events = ParserFactory.parse_device_log(raw, format=format_type)
        return events
    except Exception as e:
        print(f"错误: 解析日志失败 - {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


def merge_and_analyze(events: List[DeviceEvent], config: Optional[Dict] = None) -> tuple:
    """合并事件并分析冲突"""
    # 创建时间线合并器
    merger = TimelineMerger()

    # 创建MergedTimeline
    timeline = MergedTimeline(surgery_id="surgery_" + datetime.now().strftime("%Y%m%d%H%M%S"))

    # 添加事件
    for event in events:
        timeline.add_event(event)

    # 合并事件
    timeline = merger.merge_events(events)
    timeline.surgery_id = "surgery_" + datetime.now().strftime("%Y%m%d%H%M%S")

    # 检测冲突
    detector = ConflictDetector(config=config)
    conflicts = detector.detect_all(timeline)

    # 检测空白
    gaps = merger.detect_gaps(timeline)

    return timeline, conflicts, gaps


def render_and_output(timeline: MergedTimeline, conflicts: List[Conflict], gaps: List[EventGap], output_path: Optional[str] = None, export_format: Optional[str] = None):
    """渲染并输出时间线"""
    renderer = TimelineRenderer()

    if export_format and output_path:
        # 导出到文件
        if export_format == "json":
            import json
            result = {
                "surgery_id": timeline.surgery_id,
                "device_count": timeline.device_count,
                "event_count": len(timeline.events),
                "conflict_count": len(conflicts),
                "gap_count": len(gaps),
                "start_time": timeline.start_time,
                "end_time": timeline.end_time,
                "events": [e.to_dict() for e in timeline.events],
                "conflicts": [c.to_dict() for c in conflicts],
                "gaps": [g.to_dict() for g in gaps]
            }
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            print(f"报告已导出到: {output_path}")
        elif export_format == "text":
            text_output = renderer.render_timeline_as_text(timeline, conflicts, gaps)
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(text_output)
            print(f"报告已导出到: {output_path}")
        elif export_format == "markdown":
            md_output = generate_markdown_report(timeline, conflicts, gaps)
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(md_output)
            print(f"报告已导出到: {output_path}")
    else:
        # 输出到控制台
        renderer.render_timeline(timeline, conflicts, gaps)


def generate_markdown_report(timeline: MergedTimeline, conflicts: List[Conflict], gaps: List[EventGap]) -> str:
    """生成Markdown格式报告"""
    from datetime import datetime

    lines = []
    lines.append("# 手术时间线报告")
    lines.append("")
    lines.append(f"**手术ID**: {timeline.surgery_id}")
    lines.append(f"**设备数量**: {timeline.device_count}")
    lines.append(f"**事件总数**: {len(timeline.events)}")
    lines.append(f"**冲突数量**: {len(conflicts)}")
    lines.append(f"**空白数量**: {len(gaps)}")

    if timeline.start_time:
        start_dt = datetime.fromtimestamp(timeline.start_time / 1000)
        lines.append(f"**开始时间**: {start_dt.strftime('%Y-%m-%d %H:%M:%S')}")

    if timeline.end_time:
        end_dt = datetime.fromtimestamp(timeline.end_time / 1000)
        lines.append(f"**结束时间**: {end_dt.strftime('%Y-%m-%d %H:%M:%S')}")

    if timeline.start_time and timeline.end_time:
        duration_min = (timeline.end_time - timeline.start_time) / 60000
        lines.append(f"**手术时长**: {duration_min:.1f} 分钟")

    lines.append("")
    lines.append("## 冲突详情")

    if conflicts:
        lines.append("")
        lines.append("| 冲突ID | 类型 | 设备 | 描述 |")
        lines.append("|--------|------|------|------|")
        for conflict in conflicts:
            conflict_type_display = {
                "time_overlap": "时间重叠",
                "causality_violation": "因果矛盾",
                "event_gap": "事件空白",
                "time_sequence_violation": "时序跳步"
            }.get(conflict.conflict_type, conflict.conflict_type)
            lines.append(f"| {conflict.conflict_id} | {conflict_type_display} | {conflict.device_id} | {conflict.description} |")
    else:
        lines.append("")
        lines.append("未检测到冲突。")

    lines.append("")
    lines.append("## 事件时间线")

    # 按设备分组
    from src.render.renderer import TimelineRenderer
    renderer = TimelineRenderer()
    events_by_device = renderer._group_events_by_device(timeline.events)

    for device_id, events in sorted(events_by_device.items()):
        lines.append(f"\n### {device_id}")
        lines.append("")
        lines.append("| 时间 | 类型 | 描述 | 状态 |")
        lines.append("|------|------|------|------|")

        sorted_events = sorted(events, key=lambda e: e.timestamp)
        for event in sorted_events:
            time_str = datetime.fromtimestamp(event.timestamp / 1000).strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]

            event_conflicts = [c for c in conflicts if c.timestamp == event.timestamp and c.device_id == device_id]
            if event_conflicts:
                status = "⚠️ 冲突"
            elif any(g.device_id == device_id and g.gap_start <= event.timestamp <= g.gap_end for g in gaps):
                status = "⚠️ 空白"
            else:
                status = "✅ 正常"

            lines.append(f"| {time_str} | {event.event_type} | {event.description} | {status} |")

    return "\n".join(lines)


def process_single_file(file_path: str, format_type: str, output_path: Optional[str], export_format: Optional[str], verbose: bool, config: Optional[Dict]):
    """处理单个日志文件"""
    if verbose:
        print(f"正在读取文件: {file_path}")

    raw = load_log_file(file_path)

    if verbose:
        print(f"正在解析日志 (格式: {format_type})...")

    events = parse_logs(raw, format_type)

    if verbose:
        print(f"解析完成，共 {len(events)} 条事件")

    timeline, conflicts, gaps = merge_and_analyze(events, config)

    if verbose:
        print(f"冲突检测完成，共发现 {len(conflicts)} 个冲突，{len(gaps)} 个空白")

    render_and_output(timeline, conflicts, gaps, output_path, export_format)


def process_directory(dir_path: str, format_type: str, output_path: Optional[str], export_format: Optional[str], verbose: bool, config: Optional[Dict], summary: bool):
    """处理目录中的多个日志文件"""
    if verbose:
        print(f"正在读取目录: {dir_path}")

    logs = load_logs_from_directory(dir_path)

    if not logs:
        print(f"警告: 目录中未找到日志文件 - {dir_path}")
        return

    if verbose:
        print(f"找到 {len(logs)} 个日志文件")

    results = []

    for filename, raw in logs.items():
        if verbose:
            print(f"处理文件: {filename}")

        events = parse_logs(raw, format_type)
        timeline, conflicts, gaps = merge_and_analyze(events, config)

        results.append({
            "filename": filename,
            "timeline": timeline,
            "conflicts": conflicts,
            "gaps": gaps
        })

    if summary:
        # 输出汇总报告
        stats = aggregate_stats(results)

        print("\n" + "=" * 60)
        print("批量处理汇总报告")
        print("=" * 60)
        print(f"总文件数: {stats.total_surgeries}")
        print(f"总冲突数: {stats.total_conflicts}")
        print(f"总空白数: {stats.total_gaps}")
        print(f"设备失联次数: {stats.device_disconnect_count}")
        print(f"手术时长统计: 最短 {stats.duration_stats['min']:.1f}分钟, 最长 {stats.duration_stats['max']:.1f}分钟, 平均 {stats.duration_stats['avg']:.1f}分钟")
        print("=" * 60)

        # 详细列表
        print("\n各文件详情:")
        print("-" * 60)
        for fs in stats.file_stats:
            print(f"\n[{fs['filename']}]")
            print(f"  事件数: {fs['event_count']}")
            print(f"  冲突数: {fs['conflict_count']} (设备失联: {fs['device_disconnect_count']})")
            print(f"  空白数: {fs['gap_count']}")
            if 'duration_minutes' in fs:
                print(f"  手术时长: {fs['duration_minutes']:.1f}分钟")

        if output_path and export_format:
            import json
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(stats.to_dict(), f, ensure_ascii=False, indent=2)
            print(f"\n汇总报告已导出到: {output_path}")
    else:
        # 分别处理每个文件
        for result in results:
            print(f"\n{'=' * 60}")
            print(f"文件: {result['filename']}")
            print('=' * 60)
            renderer = TimelineRenderer()
            renderer.render_timeline(result["timeline"], result["conflicts"], result["gaps"])


def aggregate_stats(surgery_results: List[Dict]) -> AggregateStats:
    """聚合多个手术结果统计

    Args:
        surgery_results: 包含 timeline, conflicts, gaps 等字段的结果列表

    Returns:
        AggregateStats: 汇总统计数据
    """
    total_surgeries = len(surgery_results)
    total_conflicts = sum(len(r["conflicts"]) for r in surgery_results)
    total_gaps = sum(len(r["gaps"]) for r in surgery_results)
    device_disconnect_count = sum(
        len([c for c in r["conflicts"] if c.conflict_type == "device_disconnected"])
        for r in surgery_results
    )

    # 计算手术时长统计
    durations = []
    for r in surgery_results:
        timeline = r["timeline"]
        if timeline.start_time and timeline.end_time:
            duration_min = (timeline.end_time - timeline.start_time) / 60000
            durations.append(duration_min)

    if durations:
        duration_stats = {
            "min": min(durations),
            "max": max(durations),
            "avg": sum(durations) / len(durations),
            "count": len(durations)
        }
    else:
        duration_stats = {"min": 0.0, "max": 0.0, "avg": 0.0, "count": 0}

    # 各文件详细统计
    file_stats = []
    for r in surgery_results:
        timeline = r["timeline"]
        disconnect_count = len([c for c in r["conflicts"] if c.conflict_type == "device_disconnected"])

        file_stat = {
            "filename": r["filename"],
            "event_count": len(timeline.events),
            "conflict_count": len(r["conflicts"]),
            "gap_count": len(r["gaps"]),
            "device_disconnect_count": disconnect_count,
            "device_count": timeline.device_count
        }

        if timeline.start_time and timeline.end_time:
            file_stat["duration_minutes"] = (timeline.end_time - timeline.start_time) / 60000

        file_stats.append(file_stat)

    return AggregateStats(
        total_surgeries=total_surgeries,
        total_conflicts=total_conflicts,
        total_gaps=total_gaps,
        device_disconnect_count=device_disconnect_count,
        duration_stats=duration_stats,
        file_stats=file_stats
    )


def load_config(config_path: str) -> Optional[Dict]:
    """加载配置文件"""
    if not config_path or not os.path.exists(config_path):
        return None

    try:
        import yaml
        with open(config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
    except Exception as e:
        print(f"警告: 无法加载配置文件 {config_path} - {e}")
        return None


def main():
    """主函数"""
    global args
    args = parse_args()

    # 加载配置
    config = load_config(args.config) if args.config else None

    # 检查输入路径是文件还是目录
    if os.path.isfile(args.input):
        process_single_file(args.input, args.format, args.output, args.export, args.verbose, config)
    elif os.path.isdir(args.input):
        process_directory(args.input, args.format, args.output, args.export, args.verbose, config, args.summary)
    else:
        print(f"错误: 输入路径不存在 - {args.input}")
        sys.exit(1)


if __name__ == "__main__":
    main()