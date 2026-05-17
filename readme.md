# Trasher 边缘设备命令说明书

## 架构

```
树莓派 5 (edge_server.py :5000)
   │
   ├── POST /capture   拍照 → 识别 → 分拣 → 上报后端
   ├── POST /reset     舵机复位
   ├── GET  /status    系统资源状态
   ├── GET  /ping      连通性测试
   │
   └── 心跳线程 → POST 后端 /api/v1/edge/heartbeat (每 30s)
```

## 1. 启动边缘服务

```bash
cd /home/pi/trasher
python edge_server.py --backend http://192.168.1.100:8080 --key edge-key-2026
```

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--backend` | `http://localhost:8080` | SpringBoot 后端地址 |
| `--key` | `edge-key-2026` | API Key |
| `--name` | `raspberry-pi-5` | 设备名 |
| `--port` | `5000` | HTTP 服务端口 |
| `--heartbeat` | `30` | 心跳间隔(秒)，0 关闭 |

## 2. 触发拍照识别（核心指令）

从任何设备向树莓派发送 POST 请求：

```bash
curl -X POST http://<树莓派IP>:5000/capture
```

返回示例：
```json
{
  "success": true,
  "classId": 39,
  "className": "可回收物_电牙刷",
  "confidence": 0.9919,
  "durationMs": 337,
  "imagePath": "/home/pi/trasher/images/trash_20260511_190000.jpg",
  "recordId": 5
}
```

流程：拍照 → 推理 → 舵机分拣 → 上报后端数据库。

## 3. 舵机复位

```bash
curl -X POST http://<树莓派IP>:5000/reset
```

## 4. 系统状态

```bash
curl http://<树莓派IP>:5000/status
```
```json
{"cpuUsage": 12.5, "memoryUsage": 45.3, "diskUsage": 74.1}
```

## 5. 连通性测试

```bash
curl http://<树莓派IP>:5000/ping
```
```json
{"status": "ok", "device": "raspberry-pi-5"}
```

## 6. 独立单次运行（不启动服务）

```bash
cd /home/pi/trasher
python run.py
```

直接执行：拍照 → 推理 → 分拣 → 上报，完成后退出。

## 后端接口对照

| 树莓派 | 后端 |
|--------|------|
| 心跳线程 | `POST /api/v1/edge/heartbeat` |
| 拍照上报 | `POST /api/v1/edge/report` |
| 启动时检测 | `GET /api/v1/edge/ping` |

## 故障排查

| 问题 | 解决 |
|------|------|
| 摄像头超时 | `sudo reboot` 重启恢复驱动 |
| 舵机不响应 | 检查 GPIO12、GPIO14 接线 |
| 后端不通 | `curl http://<后端IP>:8080/api/v1/edge/ping` |
| `.lgd-*` 残留文件 | `rm ~/.lgd-*`，安全删除 |
