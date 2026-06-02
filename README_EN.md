# Surgery Event Timeline

Multi-device log串联时间线系统 — Parses anesthesia machines, patient monitors, infusion pumps, and surgical robot logs to extract timestamped events, merges them into a complete surgical event chain, flags inter-device timing conflicts and gaps, and outputs a CLI color-coded timeline report.

## Features

- **Multi-device log parsing**: Supports JSON, CSV, and text regex formats
- **Automatic format detection**: ParserFactory automatically selects the optimal parser based on log content
- **Timeline merging**: Unified timestamp precision, cross-device event ordering
- **Conflict detection**: Time overlaps, causal contradictions, event gaps, sequence skips
- **Rich CLI color output**: Intuitive display similar to Git branch graphs
- **Simulated data generation**: For testing and demonstration

## Installation

```bash
pip install -r requirements.txt
```

## Input Format

### JSON Format

```json
{
  "device_id": "ANESTHESIA_01",
  "device_type": "ANESTHESIA",
  "timestamp": 1704067200000,
  "event_type": "INDUCTION",
  "description": "麻醉诱导开始"
}
```

### CSV Format

```
device_id,device_type,timestamp,event_type,description
ANESTHESIA_01,ANESTHESIA,1704067200000,INDUCTION,麻醉诱导开始
```

### Text Regex Format

```
2024-01-01 08:00:00 [ANESTHESIA] INDUCTION: 麻醉诱导开始
2024-01-01 08:00:30 [MONITOR] HR: 75 bpm
```

## Quick Start

```bash
# Parse a single surgery log file
python -m surgery_event_timeline --input data/normal_surgery.json --verbose

# Specify format parsing
python -m surgery_event_timeline --input data/normal_surgery.json --format json --verbose

# Batch process a directory
python -m surgery_event_timeline --input ./data/ --summary

# Export report
python -m surgery_event_timeline --input data/normal_surgery.json --export json --output report.json
```

## Example Output

See [templates/usage_guide.md](templates/usage_guide.md) for detailed format examples.

```
设备     | 时间                | 事件                    | 状态
---------|---------------------|-------------------------|------
麻醉机   | 08:00:00            | 麻醉诱导开始            | ✓
监护仪   | 08:00:05            | 心率 75bpm              | ✓
输液泵   | 08:00:30            | 滴速设定 50ml/h        | ✓
手术机器人 | 08:01:00          | 手术开始                | ✓
...
```

## Project Structure

```
surgery-event-timeline/
├── src/
│   ├── models.py          # Data models
│   ├── parsers/           # Parsers
│   ├── timeline/          # Timeline merging
│   ├── conflict/          # Conflict detection
│   ├── render/            # CLI rendering
│   ├── simulator/         # Simulated data generation
│   └── main.py            # CLI entry point
├── data/                  # Sample data
├── templates/             # Usage guide (with detailed format documentation)
│   ├── usage_guide.md     # Complete input format reference
│   ├── sample_input.json  # JSON format example
│   ├── sample_input.csv   # CSV format example
│   └── sample_input.txt   # Text regex format example
└── tests/                 # Tests
```

## FAQ

**Q: What device log formats are supported?**
A: Supports JSON, CSV, and text regex formats. JSON is suitable for structured exports, CSV for tabular data, and text regex format for anesthesia machines, patient monitors, and other specialized logs.

**Q: How to handle mixed-format log files?**
A: Use `--format auto` parameter and the program will automatically detect the format. You can also place same-surgery logs in different formats under `data/mixed_format/` directory; batch processing will auto-recognize them.

**Q: Can conflict detection thresholds be adjusted?**
A: Yes. Modify the `config.yaml` configuration file to change causal contradiction threshold (default 2 minutes), gap window threshold (default 5 minutes), and time overlap threshold (default 1 second).

**Q: What output formats are supported for batch processing?**
A: Supports `--summary` parameter for summary statistics (JSON and text format), and `--export` for detailed single-surgery reports (JSON/text).

**Q: Does the program support Windows/Linux/macOS?**
A: Supports all platforms with Python 3.8+. Windows users are recommended to use PowerShell or WSL.

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
