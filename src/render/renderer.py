"""
时间线渲染器（Rich CLI 彩色输出）
用 Rich 库输出手术时间线，类似 Git 分支图风格
"""

from typing import List, Optional
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.models import MergedTimeline, DeviceEvent, Conflict, EventGap, DeviceType


class TimelineRenderer:
    """时间线渲染器

    使用 Rich 库输出彩色的手术时间线，
    支持设备行、时间线、冲突标记、空白标记
    """

    def __init__(self, show_raw: bool = False):
        """初始化渲染器

        Args:
            show_raw: 是否显示原始负载数据
        """
        self.show_raw = show_raw

    def render_timeline(
        self,
        timeline: MergedTimeline,
        conflicts: List[Conflict],
        gaps: Optional[List[EventGap]] = None,
        disconnected_devices: Optional[List[str]] = None
    ) -> None:
        """渲染完整时间线到控制台

        Args:
            timeline: 合并后的时间线
            conflicts: 冲突列表
            gaps: 空白列表（可选）
            disconnected_devices: 失联设备类型列表（可选）
        """
        try:
            from rich.console import Console
            from rich.table import Table
            from rich.panel import Panel
            from rich.text import Text
            from rich.live import Live
            from rich.syntax import Syntax
            from rich.tree import Tree
        except ImportError:
            print("错误: 需要安装 rich 库，请运行: pip install rich")
            return

        console = Console()
        gaps = gaps or []
        disconnected_devices = disconnected_devices or []

        # 创建冲突和空白映射
        conflict_map = self._build_conflict_map(conflicts)
        gap_map = self._build_gap_map(gaps)

        # 渲染头部信息
        self._render_header(console, timeline)

        # 按设备分组渲染
        events_by_device = self._group_events_by_device(timeline.events)

        # 渲染每个设备的时间线
        for device_id, events in sorted(events_by_device.items()):
            self._render_device_row(
                console, device_id, events,
                conflict_map.get(device_id, []),
                gap_map.get(device_id, [])
            )

        # 渲染失联设备（灰色虚线）
        if disconnected_devices:
            self._render_disconnected_devices(console, disconnected_devices)

        # 渲染冲突汇总
        if conflicts:
            self._render_conflict_summary(console, conflicts)

    def _render_header(self, console, timeline: MergedTimeline) -> None:
        """渲染头部信息"""
        from rich.panel import Panel
        from rich.text import Text
        from rich.table import Table

        # 手术信息表
        info_table = Table(show_header=False, box=None, padding=(0, 2))
        info_table.add_column(style="bold cyan")
        info_table.add_column()

        info_table.add_row("手术ID:", f"[yellow]{timeline.surgery_id}[/yellow]")
        info_table.add_row("设备数量:", f"[cyan]{timeline.device_count}[/cyan]")
        info_table.add_row("事件总数:", f"[cyan]{len(timeline.events)}[/cyan]")

        if timeline.start_time:
            from datetime import datetime
            start_dt = datetime.fromtimestamp(timeline.start_time / 1000)
            info_table.add_row("开始时间:", f"[green]{start_dt.strftime('%Y-%m-%d %H:%M:%S')}[/green]")

        if timeline.end_time:
            from datetime import datetime
            end_dt = datetime.fromtimestamp(timeline.end_time / 1000)
            info_table.add_row("结束时间:", f"[green]{end_dt.strftime('%Y-%m-%d %H:%M:%S')}[/green]")

        if timeline.start_time and timeline.end_time:
            duration_min = (timeline.end_time - timeline.start_time) / 60000
            info_table.add_row("手术时长:", f"[magenta]{duration_min:.1f} 分钟[/magenta]")

        console.print(Panel(info_table, title="[bold]手术信息[/bold]", border_style="blue"))

    def _render_device_row(
        self,
        console,
        device_id: str,
        events: List[DeviceEvent],
        conflicts: List[Conflict],
        gaps: List[EventGap]
    ) -> None:
        """渲染单个设备的行"""
        from rich.panel import Panel
        from rich.text import Text
        from rich.table import Table
        from rich.box import ROUNDED

        # 设备类型标签
        if events:
            device_type = events[0].device_type
            device_type_str = {
                DeviceType.ANESTHESIA: "麻醉机",
                DeviceType.MONITOR: "监护仪",
                DeviceType.INFUSION_PUMP: "输液泵",
                DeviceType.ROBOT: "手术机器人"
            }.get(device_type, str(device_type))

            header = f"[bold]{device_id}[/bold] ([cyan]{device_type_str}[/cyan])"
        else:
            header = f"[bold]{device_id}[/bold]"

        # 创建事件表格
        event_table = Table(
            show_header=True,
            header_style="bold magenta",
            box=ROUNDED,
            padding=(0, 1)
        )
        event_table.add_column("时间", style="green", width=20)
        event_table.add_column("类型", style="yellow", width=20)
        event_table.add_column("描述", style="white", width=40)
        event_table.add_column("状态", style="white", width=15)

        # 按时间排序
        sorted_events = sorted(events, key=lambda e: e.timestamp)

        for event in sorted_events:
            from datetime import datetime
            time_str = datetime.fromtimestamp(event.timestamp / 1000).strftime('%H:%M:%S.%f')[:-3]

            # 检查是否有冲突
            event_conflicts = [c for c in conflicts if c.timestamp == event.timestamp]
            if event_conflicts:
                status = "[red]冲突[/red]"
                desc = event.description
            elif self._is_event_in_gap(event, gaps):
                status = "[yellow]空白[/yellow]"
                desc = event.description
            else:
                status = "[green]正常[/green]"
                desc = event.description

            event_table.add_row(time_str, event.event_type, desc, status)

        console.print(Panel(event_table, title=header, border_style="cyan"))

    def _render_disconnected_devices(self, console, disconnected_devices: List[str]) -> None:
        """渲染失联设备（灰色虚线）"""
        from rich.panel import Panel
        from rich.text import Text
        from rich.table import Table

        device_type_display = {
            "anesthesia": "麻醉机",
            "monitor": "监护仪",
            "infusion_pump": "输液泵",
            "robot": "手术机器人"
        }

        disconnected_table = Table(
            show_header=True,
            header_style="bold dim",
            title="[bold dim]设备失联[/bold dim]"
        )
        disconnected_table.add_column("设备类型", style="dim")
        disconnected_table.add_column("状态", style="dim")
        disconnected_table.add_column("建议", style="dim")

        for device in disconnected_devices:
            display_name = device_type_display.get(device, device)
            disconnected_table.add_row(
                display_name,
                "[dim]无数据记录[/dim]",
                "[dim]请检查设备连接和日志采集[/dim]"
            )

        console.print(Panel(disconnected_table, border_style="dim"))

    def _render_conflict_summary(self, console, conflicts: List[Conflict]) -> None:
        """渲染冲突汇总"""
        from rich.table import Table
        from rich.panel import Panel

        conflict_table = Table(
            show_header=True,
            header_style="bold red",
            title="[bold red]检测到的冲突[/bold red]"
        )
        conflict_table.add_column("冲突ID", style="red")
        conflict_table.add_column("类型", style="yellow")
        conflict_table.add_column("设备", style="cyan")
        conflict_table.add_column("描述", style="white")

        for conflict in conflicts:
            conflict_type_display = {
                "time_overlap": "时间重叠",
                "causality_violation": "因果矛盾",
                "event_gap": "事件空白",
                "time_sequence_violation": "时序跳步",
                "device_disconnected": "设备失联"
            }.get(conflict.conflict_type, conflict.conflict_type)

            conflict_table.add_row(
                conflict.conflict_id,
                conflict_type_display,
                conflict.device_id,
                conflict.description
            )

        console.print(Panel(conflict_table, border_style="red"))

    def _build_conflict_map(self, conflicts: List[Conflict]) -> dict:
        """构建设备ID到冲突列表的映射"""
        conflict_map = {}
        for conflict in conflicts:
            if conflict.device_id not in conflict_map:
                conflict_map[conflict.device_id] = []
            conflict_map[conflict.device_id].append(conflict)
        return conflict_map

    def _build_gap_map(self, gaps: List[EventGap]) -> dict:
        """构建设备ID到空白列表的映射"""
        gap_map = {}
        for gap in gaps:
            if gap.device_id not in gap_map:
                gap_map[gap.device_id] = []
            gap_map[gap.device_id].append(gap)
        return gap_map

    def _group_events_by_device(self, events: List[DeviceEvent]) -> dict:
        """按设备ID分组事件"""
        events_by_device = {}
        for event in events:
            if event.device_id not in events_by_device:
                events_by_device[event.device_id] = []
            events_by_device[event.device_id].append(event)
        return events_by_device

    def _is_event_in_gap(self, event: DeviceEvent, gaps: List[EventGap]) -> bool:
        """检查事件是否在空白时间段内"""
        for gap in gaps:
            if gap.device_id == event.device_id:
                if gap.gap_start <= event.timestamp <= gap.gap_end:
                    return True
        return False

    def render_timeline_as_text(
        self,
        timeline: MergedTimeline,
        conflicts: List[Conflict],
        gaps: Optional[List[EventGap]] = None,
        disconnected_devices: Optional[List[str]] = None
    ) -> str:
        """将时间线渲染为纯文本（用于导出）

        Args:
            timeline: 合并后的时间线
            conflicts: 冲突列表
            gaps: 空白列表
            disconnected_devices: 失联设备类型列表

        Returns:
            格式化的文本字符串
        """
        from datetime import datetime
        gaps = gaps or []
        disconnected_devices = disconnected_devices or []

        lines = []
        lines.append("=" * 80)
        lines.append(f"手术时间线报告 - {timeline.surgery_id}")
        lines.append("=" * 80)
        lines.append(f"设备数量: {timeline.device_count}")
        lines.append(f"事件总数: {len(timeline.events)}")

        if timeline.start_time:
            start_dt = datetime.fromtimestamp(timeline.start_time / 1000)
            lines.append(f"开始时间: {start_dt.strftime('%Y-%m-%d %H:%M:%S')}")

        if timeline.end_time:
            end_dt = datetime.fromtimestamp(timeline.end_time / 1000)
            lines.append(f"结束时间: {end_dt.strftime('%Y-%m-%d %H:%M:%S')}")

        if timeline.start_time and timeline.end_time:
            duration_min = (timeline.end_time - timeline.start_time) / 60000
            lines.append(f"手术时长: {duration_min:.1f} 分钟")

        lines.append("")
        lines.append("-" * 80)
        lines.append("设备事件时间线")
        lines.append("-" * 80)

        # 按设备分组
        events_by_device = self._group_events_by_device(timeline.events)
        conflict_map = self._build_conflict_map(conflicts)
        gap_map = self._build_gap_map(gaps)

        for device_id, events in sorted(events_by_device.items()):
            lines.append(f"\n[{device_id}]")
            sorted_events = sorted(events, key=lambda e: e.timestamp)

            for event in sorted_events:
                time_str = datetime.fromtimestamp(event.timestamp / 1000).strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]

                event_conflicts = [c for c in conflict_map.get(device_id, [])
                                  if c.timestamp == event.timestamp]
                in_gap = self._is_event_in_gap(event, gap_map.get(device_id, []))

                if event_conflicts:
                    status = "[CONFLICT]"
                elif in_gap:
                    status = "[GAP]"
                else:
                    status = "[OK]"

                lines.append(f"  {time_str} {status} {event.event_type}: {event.description}")

        # 渲染失联设备
        if disconnected_devices:
            lines.append("")
            lines.append("-" * 80)
            lines.append("设备失联")
            lines.append("-" * 80)
            device_type_display = {
                "anesthesia": "麻醉机",
                "monitor": "监护仪",
                "infusion_pump": "输液泵",
                "robot": "手术机器人"
            }
            for device in disconnected_devices:
                display_name = device_type_display.get(device, device)
                lines.append(f"  [设备失联] {display_name}: 无数据记录，请检查设备连接")

        if conflicts:
            lines.append("")
            lines.append("-" * 80)
            lines.append("冲突汇总")
            lines.append("-" * 80)

            conflict_type_display = {
                "time_overlap": "时间重叠",
                "causality_violation": "因果矛盾",
                "event_gap": "事件空白",
                "time_sequence_violation": "时序跳步",
                "device_disconnected": "设备失联"
            }

            for conflict in conflicts:
                lines.append(f"  {conflict.conflict_id} [{conflict_type_display.get(conflict.conflict_type, conflict.conflict_type)}] {conflict.device_id}: {conflict.description}")

        lines.append("=" * 80)
        return "\n".join(lines)


def create_renderer(show_raw: bool = False) -> TimelineRenderer:
    """创建渲染器的工厂函数"""
    return TimelineRenderer(show_raw=show_raw)