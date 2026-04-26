# Smart Home Security Gateway（树莓派/边缘网关）

基于 `FastAPI + SQLite` 的智能家居安全网关示例项目，提供设备认证、协议接入、入侵检测、访问控制与安全告警能力。

## 功能概览

- 设备注册与认证（管理员与设备分级认证，JWT 鉴权）
- 证书能力（本地 CA 及设备证书签发）
- 多协议接入（HTTP / MQTT / CoAP）
- 基础 IDS（基于规则和流量阈值的异常检测）
- 访问控制策略（设备间 allow/deny 策略）
- 安全事件与告警（事件落库 + 通知通道）
- 管理接口与在线文档（FastAPI OpenAPI）

## 技术栈

- Python 3.10+
- FastAPI
- SQLAlchemy
- SQLite
- paho-mqtt
- aiocoap

## 项目结构

```text
app/
  main.py                # FastAPI 入口
  config.py              # 配置定义（读取 .env）
  database.py            # 数据库连接与会话
  models.py              # ORM 模型
  schemas.py             # Pydantic 数据模型
  services/              # 业务服务（认证、策略、协议适配、告警等）
certs/                   # 证书目录
scripts/                 # 部署脚本
requirements.txt
README.md
```

## 快速开始（Windows）

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## 快速开始（Linux/macOS）

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

启动后访问：

- Swagger UI：`http://127.0.0.1:8000/docs`
- 健康检查：`http://127.0.0.1:8000/health`

## 配置说明

项目通过 `.env` 加载配置（定义见 `app/config.py`），常用项包括：

- `API_HOST` / `API_PORT`：Web 服务监听地址和端口
- `DATABASE_URL`：数据库连接（默认 SQLite）
- `ADMIN_USERNAME` / `ADMIN_PASSWORD`：管理员账号
- `JWT_SECRET`：JWT 签名密钥
- `MQTT_ENABLED` 及 MQTT 连接参数
- `COAP_ENABLED` / `COAP_HOST` / `COAP_PORT`
- 企业微信告警参数（邮件告警功能已关闭）

> 提示：若本机网络栈不支持 CoAP 在 `0.0.0.0` 绑定，可先将 `COAP_ENABLED=false` 再启动服务。

## 基本使用流程

1. 管理员登录：`POST /api/admin/login`
2. 使用 Bearer Token 调用管理接口
3. 注册设备：`POST /api/devices/register`
4. 设备鉴权：`POST /api/devices/authenticate`
5. 上报事件：`POST /api/events/ingest`
6. 查看告警与日志：`/api/alerts`、`/api/logs`

## 树莓派部署（可选）

```bash
chmod +x scripts/install_rpi.sh
sudo ./scripts/install_rpi.sh
```

部署完成后建议立即执行自检脚本：

```bash
sed -i 's/\r$//' scripts/rpi_postcheck.sh
chmod +x scripts/rpi_postcheck.sh
./scripts/rpi_postcheck.sh
```

若服务为 HTTPS，可指定检查地址：

```bash
./scripts/rpi_postcheck.sh https://127.0.0.1:8000
```

## 测试（分层执行）

建议按“单元 -> 功能 -> 集成 -> 性能 -> 验收”顺序执行。

### 1) 单元测试（Unit）

```bash
python -m pytest -q tests/test_api.py
```

### 2) 功能测试（Functional）

HTTP 场景：

```bash
python tests/scripts/run_functional_tests.py
```

HTTPS 场景（示例）：

```bash
BASE_URL=https://127.0.0.1:8000 REQUESTS_CA_BUNDLE=./certs/server.cert.pem ADMIN_USER=admin ADMIN_PASS=admin python tests/scripts/run_functional_tests.py
```

前端告警自动刷新验证：

```bash
python tests/scripts/test_alert_refresh.py --base-url https://127.0.0.1:8000 --admin-username admin --admin-password admin
```

### 3) 集成测试（Integration）

```bash
python tests/scripts/run_integration_tests.py
```

### 4) 性能测试（Performance）

```bash
python tests/scripts/run_performance_tests.py
```

### 5) 验收测试（Acceptance）

```bash
python tests/scripts/run_acceptance_tests.py
```

### 6) 树莓派场景补充脚本（Linux）

```bash
tests/scripts/resource_monitor.sh
tests/scripts/attack_simulation.sh
```

> 完整测试计划与阶段结果见 `tests/TEST_REPORT.md`。

## 免责声明

该项目用于学习与原型验证，不建议直接用于生产环境。用于生产前请补充完善密钥管理、审计、容灾、压测与安全加固。

