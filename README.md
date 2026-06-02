# Surgery Event Timeline

手术室多设备日志串联时间线系统 — 解析麻醉机、监护仪、输液泵、手术机器人日志，提取时间戳事件，合并成完整手术事件链，标出设备间时序冲突与空白，输出CLI彩色时间线报告。

## 功能特性

- **多设备日志解析**：支持 JSON、CSV、文本正则三种格式
- **自动格式检测**：ParserFactory 根据日志内容自动选择最优解析器
- **时间线合并**：统一时间戳精度，跨设备事件排序
- **冲突检测**：时间重叠、因果矛盾、事件空白、时序跳步
- **Rich CLI 彩色输出**：类似 Git 分支图风格的直观展示
- **模拟数据生成**：用于测试和演示

## 安装依赖

```bash
pip install -r requirements.txt
```

## 输入格式说明

### JSON 格式

```json
{
  "device_id": "ANESTHESIA_01",
  "device_type": "ANESTHESIA",
  "timestamp": 1704067200000,
  "event_type": "INDUCTION",
  "description": "麻醉诱导开始"
}
```

### CSV 格式

```
device_id,device_type,timestamp,event_type,description
ANESTHESIA_01,ANESTHESIA,1704067200000,INDUCTION,麻醉诱导开始
```

### 文本正则格式

```
2024-01-01 08:00:00 [ANESTHESIA] INDUCTION: 麻醉诱导开始
2024-01-01 08:00:30 [MONITOR] HR: 75 bpm
```

## 快速开始

```bash
# 解析单个手术日志文件
python -m surgery_event_timeline --input data/normal_surgery.json --verbose

# 指定格式解析
python -m surgery_event_timeline --input data/normal_surgery.json --format json --verbose

# 批量处理目录
python -m surgery_event_timeline --input ./data/ --summary

# 导出报告
python -m surgery_event_timeline --input data/normal_surgery.json --export json --output report.json
```

## 示例输出

详细格式示例请参考 [templates/usage_guide.md](templates/usage_guide.md)。

```
设备     | 时间                | 事件                    | 状态
---------|---------------------|-------------------------|------
麻醉机   | 08:00:00            | 麻醉诱导开始            | ✓
监护仪   | 08:00:05            | 心率 75bpm              | ✓
输液泵   | 08:00:30            | 滴速设定 50ml/h        | ✓
手术机器人 | 08:01:00          | 手术开始                | ✓
...
```

## 项目结构

```
surgery-event-timeline/
├── src/
│   ├── models.py          # 数据模型
│   ├── parsers/           # 解析器
│   ├── timeline/          # 时间线合并
│   ├── conflict/          # 冲突检测
│   ├── render/            # CLI渲染
│   ├── simulator/         # 模拟数据生成
│   └── main.py            # CLI入口
├── data/                  # 示例数据
├── templates/             # 使用指南（含详细格式说明）
│   ├── usage_guide.md     # 完整输入格式说明
│   ├── sample_input.json  # JSON格式示例
│   ├── sample_input.csv   # CSV格式示例
│   └── sample_input.txt   # 文本正则格式示例
└── tests/                 # 测试
```

## 常见问题

**Q: 支持哪些设备日志格式？**
A: 支持 JSON、CSV、文本正则三种格式。JSON 格式适合结构化导出，CSV 适合表格数据，文本正则格式适合麻醉机、监护仪等专用日志。

**Q: 如何处理混合格式的日志文件？**
A: 使用 `--format auto` 参数，程序会自动检测格式。也可在 `data/mixed_format/` 目录下放置同一手术的不同格式日志，批量处理时将自动识别。

**Q: 冲突检测的阈值可以调整吗？**
A: 可以。通过 `config.yaml` 配置文件修改因果矛盾阈值（默认2分钟）、空白窗口阈值（默认5分钟）、时间重叠阈值（默认1秒）。

**Q: 批量处理支持哪些输出格式？**
A: 支持 `--summary` 参数输出汇总统计（JSON 和文本格式），也支持 `--export` 导出单个手术的详细报告（JSON/文本）。

**Q: 程序支持 Windows/Linux/macOS 吗？**
A: 支持 Python 3.8+ 的所有平台。Windows 建议使用 PowerShell 或 WSL 运行。

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |