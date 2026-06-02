# 手术室多设备日志格式使用指南

本指南帮助用户准备符合系统输入格式的设备日志数据。

## 支持的格式

系统支持三种设备日志格式：**JSON**、**CSV** 和 **文本正则**。

系统会自动检测输入文件格式，也可用 `--format` 参数手动指定。

---

## 1. JSON 格式（推荐）

适用于结构化数据导出场景，支持多设备混合格式。

### 单设备日志格式

```json
{
  "device_id": "ANESTHESIA_01",
  "device_type": "ANESTHESIA",
  "timestamp": 1704067200000,
  "event_type": "INDUCTION",
  "description": "麻醉诱导开始"
}
```

### 多设备混合数组

```json
[
  {
    "device_id": "ANESTHESIA_01",
    "device_type": "ANESTHESIA",
    "timestamp": 1704067200000,
    "event_type": "INDUCTION",
    "description": "麻醉诱导开始"
  },
  {
    "device_id": "MONITOR_01",
    "device_type": "MONITOR",
    "timestamp": 1704067205000,
    "event_type": "HR",
    "description": "心率 75 bpm"
  }
]
```

### 嵌套格式（部分设备支持）

```json
{
  "surgery_id": "SURGERY_001",
  "devices": [
    {
      "device_id": "ANESTHESIA_01",
      "device_type": "ANESTHESIA",
      "events": [
        {"timestamp": 1704067200000, "event_type": "INDUCTION", "description": "麻醉诱导开始"},
        {"timestamp": 1704067230000, "event_type": "MAINTENANCE", "description": "麻醉维持"}
      ]
    }
  ]
}
```

### 字段说明

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| device_id | string | 是 | 设备唯一标识 |
| device_type | string | 是 | 设备类型：ANESTHESIA/MONITOR/INFUSION_PUMP/ROBOT |
| timestamp | integer | 是 | 时间戳（毫秒 Unix epoch 或 ISO8601 字符串） |
| event_type | string | 是 | 事件类型（英文大写下划线） |
| description | string | 否 | 事件描述（中文或英文） |

---

## 2. CSV 格式

适用于 Excel 导出、数据库导出等场景。

### 基本格式

```csv
device_id,device_type,timestamp,event_type,description
ANESTHESIA_01,ANESTHESIA,1704067200000,INDUCTION,麻醉诱导开始
MONITOR_01,MONITOR,1704067205000,HR,心率 75 bpm
```

### 列名映射说明

系统自动识别以下列名（不区分大小写）：

- `device_id` / `deviceId` / `设备ID`
- `device_type` / `deviceType` / `设备类型`
- `timestamp` / `time` / `时间戳` / `时间`
- `event_type` / `eventType` / `事件类型`
- `description` / `desc` / `描述` / `说明`

### 时间格式支持

| 格式 | 示例 |
|------|------|
| Unix epoch（毫秒） | `1704067200000` |
| Unix epoch（秒） | `1704067200` |
| ISO8601 | `2024-01-01T08:00:00.000Z` |
| 中国常用格式 | `2024-01-01 08:00:00` |
| 中文日期 | `2024年01月01日 08:00:00` |

---

## 3. 文本正则格式

适用于日志文件、仪器导出文本等场景。

### 麻醉机日志格式

```
2024-01-01 08:00:00 [ANESTHESIA] INDUCTION: 麻醉诱导开始
2024-01-01 08:00:30 [ANESTHESIA] MAINTENANCE: 麻醉维持开始
2024-01-01 08:30:00 [ANESTHESIA] EMERGENCY: 紧急停止
```

### 监护仪日志格式

```
2024-01-01 08:00:00 [MONITOR] HR: 75 bpm | BP: 120/80 mmHg | SpO2: 98%
2024-01-01 08:00:30 [MONITOR] HR: 78 bpm | BP: 118/78 mmHg | SpO2: 98%
```

### 输液泵日志格式

```
2024-01-01 08:00:00 [INFUSION_PUMP] RATE_SET: 50 ml/h
2024-01-01 08:00:30 [INFUSION_PUMP] INFUSION_START: 开始输注
2024-01-01 08:30:00 [INFUSION_PUMP] RATE_CHANGE: 75 ml/h
```

### 手术机器人日志格式

```
2024-01-01 08:01:00 [ROBOT] ARM_INIT: 机械臂初始化完成
2024-01-01 08:01:30 [ROBOT] INCISION_START: 切口开始
2024-01-01 08:45:00 [ROBOT] SUTURE_START: 缝合开始
```

### 正则模式说明

系统使用以下正则模式识别文本日志：

```
时间戳: \d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}
设备类型: \[(ANESTHESIA|MONITOR|INFUSION_PUMP|ROBOT)\]
事件类型: [A-Z_]+:
描述: .*$
```

---

## 批量处理多格式文件

将不同格式的日志文件放入同一目录，系统会自动识别：

```
data/
├── normal_surgery.json      # JSON格式
├── monitor_log.csv         # CSV格式
├── anesthesia.txt          # 文本格式
└── mixed_format/           # 子目录
    ├── json/
    ├── csv/
    └── text/
```

运行批量处理：
```bash
python -m surgery_event_timeline --input ./data/ --summary
```

---

## 常见问题

### Q: 如何处理只有单一设备日志的情况？

A: 系统支持单设备日志输入，缺失设备的时间线会显示为空（黄色背景提示）。

### Q: 时间戳格式不统一怎么办？

A: 系统会自动转换：Unix epoch（秒/毫秒）、ISO8601、中国常用格式均支持。

### Q: 设备事件描述可以用中文吗？

A: 可以，系统完全支持中文描述内容。

### Q: 如何导出报告？

A: 使用 `--export` 参数指定格式：
```bash
--export json --output report.json   # JSON格式
--export text --output report.txt    # 文本格式
```

---

## 技术支持

如遇到格式兼容性问题，请提供：
1. 原始日志文件片段（前10行）
2. 设备型号和厂商
3. 导出方式（手动/自动）