# 土壤温湿度检测系统

基于 `Flask + SQLite + HTML/CSS + micro:bit` 的教学演示项目，用于采集并展示土壤温湿度数据，支持历史记录和阈值告警。

## 技术栈

- 后端：Flask
- 前端：原生 HTML/CSS/JavaScript
- 数据库：SQLite
- 硬件：micro:bit + DHT11 + 土壤湿度模拟探针 + Obloq WiFi

## 功能列表

- [x] 实时温度与土壤湿度展示
- [x] 历史数据列表展示
- [x] 阈值配置与告警判定
- [x] 30 天历史数据清理策略
- [x] micro:bit 上报脚本模板
- [x] pytest API 自动化测试

## 快速启动

### 1. 安装依赖

```bash
python -m pip install -r requirements.txt
```

### 2. 初始化数据库

```bash
python seed.py
```

### 3. 启动服务

```bash
python app.py
```

默认地址：`http://127.0.0.1:8088`

## API 概览

1. `GET /api/upload`
2. `GET /api/latest`
3. `GET /api/history`
4. `GET /api/thresholds`
5. `POST /api/thresholds`
6. `GET /healthz`

## 设备上报示例

```text
/api/upload?device_id=soil-001&temp_c=24.3&moisture_raw=612&sample_ms=5000
```

## 运行测试

```bash
pytest -q
```

## micro:bit 脚本说明

脚本路径：`microbit/microbit_soil_uploader.py`

使用前请修改以下配置：

- `WIFI_SSID`
- `WIFI_PASSWORD`
- `SERVER_IP`
- `SERVER_PORT`

## 主要风险

1. 当前按需求未启用鉴权，存在伪造上报风险
2. DHT11 与土壤探针读值受硬件接线和供电质量影响
3. 需根据实际土壤环境调整 `moisture_raw_wet` / `moisture_raw_dry`
