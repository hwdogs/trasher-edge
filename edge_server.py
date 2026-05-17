#!/usr/bin/env python3
"""
Raspberry Pi 5 — HTTP 服务模式
运行后监听 :5000，后端可通过 HTTP 调用拍照/识别/复位。

用法:
  cd /home/pi/trasher
  python edge_server.py --backend http://10.34.75.94:8080 --key edge-key-2026
  --backend     后端服务器地址
  --key         API Key
  --name        设备名称
  --port        本机 HTTP 服务端口
  --heartbeat   心跳间隔
"""

import argparse
import base64
import json
import os
import sys
import subprocess
import time
import threading
import urllib.request
import urllib.error
from datetime import datetime
from io import BytesIO

from flask import Flask, request, jsonify

app = Flask(__name__)

# ============================================================
# 项目路径 & 模型配置
# ============================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE_DIR, "mini_mobile_resnet"))
sys.path.insert(0, os.path.join(BASE_DIR, "control"))

import torch
import torch.nn.functional as F
from PIL import Image
import torchvision.transforms as transforms
from mini_mobile_resnet.model.model import MiniMobileResNet
from control.servo import servo

IMG_SIZE = 224
DEVICE = "cpu"

MEAN = [0.645832, 0.579004, 0.513855]
STD  = [0.294306, 0.299911, 0.329036]

IMAGES_DIR = os.path.join(BASE_DIR, "images")

# ============================================================
# 类别 (与数据库对齐)
# ============================================================
CLASS_NAMES = [
    "其他垃圾_一次性杯", "其他垃圾_口罩", "其他垃圾_毛巾", "其他垃圾_湿纸巾",
    "其他垃圾_百洁布", "其他垃圾_眼镜", "其他垃圾_胶带", "其他垃圾_餐盒",
    "其他垃圾_验孕棒",
    "厨余垃圾_哈密瓜", "厨余垃圾_圣女果", "厨余垃圾_巴旦木", "厨余垃圾_板栗",
    "厨余垃圾_汉堡", "厨余垃圾_火龙果", "厨余垃圾_炸鸡", "厨余垃圾_瓜子",
    "厨余垃圾_生肉", "厨余垃圾_白萝卜", "厨余垃圾_胡萝卜", "厨余垃圾_草莓",
    "厨余垃圾_菠萝", "厨余垃圾_薯条", "厨余垃圾_蛋", "厨余垃圾_蛋挞",
    "厨余垃圾_青菜", "厨余垃圾_骨肉相连", "厨余垃圾_鸡翅",
    "可回收物_乒乓球拍", "可回收物_充电头", "可回收物_八宝粥", "可回收物_剪刀",
    "可回收物_台灯", "可回收物_呼啦圈", "可回收物_帽子", "可回收物_手提包",
    "可回收物_插线板", "可回收物_泡沫盒", "可回收物_玻璃球", "可回收物_电牙刷",
    "可回收物_茶叶罐", "可回收物_袜子", "可回收物_裤子", "可回收物_计算器",
    "可回收物_路由器", "可回收物_鼠标",
    "有害垃圾_LED灯泡", "有害垃圾_杀虫剂", "有害垃圾_滴眼液瓶", "有害垃圾_玻璃灯管",
    "有害垃圾_电池", "有害垃圾_红花油", "有害垃圾_纽扣电池", "有害垃圾_药片",
    "有害垃圾_蓄电池"
]

# 全局
model = None
BACKEND_URL = "http://localhost:8080"
REPORT_API = "/api/v1/edge/report"
API_KEY = "edge-key-2026"
DEVICE_NAME = "raspberry-pi-5"


def padding_black(img, img_size=IMG_SIZE):
    w, h = img.size
    scale = img_size / max(w, h)
    nw, nh = int(w * scale), int(h * scale)
    img = img.resize((nw, nh), Image.BICUBIC)
    bg = Image.new("RGB", (img_size, img_size), (0, 0, 0))
    bg.paste(img, ((img_size - nw) // 2, (img_size - nh) // 2))
    return bg


preprocess = transforms.Compose([
    transforms.Resize(IMG_SIZE),
    transforms.ToTensor(),
    transforms.Normalize(mean=MEAN, std=STD)
])


def load_model():
    global model
    model_weight_path = os.path.join(BASE_DIR, "mini_mobile_resnet", "model_pth", "minimobileresnet_best.pth")
    if not os.path.exists(model_weight_path):
        print(f"[MODEL] 模型不存在: {model_weight_path}")
        return False
    model = MiniMobileResNet(num_classes=len(CLASS_NAMES)).to(DEVICE)
    state_dict = torch.load(model_weight_path, map_location=DEVICE, weights_only=True)
    model.load_state_dict(state_dict)
    model.eval()
    print(f"[MODEL] 加载成功 ({len(CLASS_NAMES)} 类)")
    return True


def capture_image():
    """rpicam-still 拍照"""
    os.makedirs(IMAGES_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(IMAGES_DIR, f"trash_{ts}.jpg")
    for attempt in range(3):
        try:
            subprocess.run([
                "rpicam-still", "-o", path,
                "--width", "640", "--height", "480",
                "-t", "1", "--nopreview"
            ], check=True, stdout=subprocess.DEVNULL, timeout=15)
            print(f"[CAM] {path}")
            return path
        except subprocess.TimeoutExpired:
            print(f"[CAM] 超时 (尝试 {attempt+1}/3)")
        except subprocess.CalledProcessError as e:
            print(f"[CAM] 失败: {e}")
    raise RuntimeError("拍照失败")


def predict(image_path):
    """PyTorch 推理"""
    t0 = time.time()
    img = Image.open(image_path).convert("RGB")
    img = padding_black(img)
    tensor = preprocess(img).unsqueeze(0).to(DEVICE)
    with torch.no_grad():
        logits = model(tensor)
        probs = F.softmax(logits, dim=1)
        idx = torch.argmax(probs, dim=1).item()
        prob = probs[0, idx].item()
    ms = int((time.time() - t0) * 1000)
    return idx, round(prob, 4), ms


def report_to_backend(class_id, confidence, duration_ms, image_path):
    """上报到后端 /api/v1/edge/report"""
    payload = {
        "deviceName": DEVICE_NAME,
        "classId": class_id,
        "className": CLASS_NAMES[class_id],
        "confidence": confidence,
        "durationMs": duration_ms,
        "mode": "FULL",
    }
    if image_path and os.path.exists(image_path):
        with open(image_path, "rb") as f:
            payload["imageBase64"] = base64.b64encode(f.read()).decode()

    url = f"{BACKEND_URL}{REPORT_API}"
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={
        "Content-Type": "application/json",
        "X-API-Key": API_KEY,
    })
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode())
    except Exception as e:
        print(f"[REPORT] 失败: {e}")
        return None


# ============================================================
# Flask API
# ============================================================

@app.route("/capture", methods=["POST"])
def api_capture():
    """拍照 + 推理 + 上报 → 返回结果给后端"""
    try:
        path = capture_image()
        class_id, conf, ms = predict(path)
        name = CLASS_NAMES[class_id]
        print(f"[RESULT] {name} id={class_id} conf={conf:.2%} time={ms}ms")

        # 舵机分拣
        try:
            servo.init()
            servo.classify_and_act(class_id)
            servo.cleanup()
        except Exception as e:
            print(f"[SERVO] {e}")

        # 上报
        resp = report_to_backend(class_id, conf, ms, path)

        return jsonify({
            "success": True,
            "classId": class_id,
            "className": name,
            "confidence": conf,
            "durationMs": ms,
            "imagePath": path,
            "recordId": resp.get("data", {}).get("recordId") if resp else None,
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/reset", methods=["POST"])
def api_reset():
    """摄像头复位"""
    try:
        servo.init()
        servo.reset()
        servo.cleanup()
    except Exception:
        pass
    print("[RESET] 摄像头已复位")
    return jsonify({"success": True, "message": "摄像头已复位"})


@app.route("/status", methods=["GET"])
def api_status():
    try:
        cpu = _cpu_usage()
        mem = _mem_usage()
        disk = _disk_usage()
    except Exception:
        cpu = mem = disk = 0
    return jsonify({"cpuUsage": cpu, "memoryUsage": mem, "diskUsage": disk})


@app.route("/ping", methods=["GET"])
def api_ping():
    return jsonify({"status": "ok", "device": DEVICE_NAME})


# ============================================================
# 系统资源
# ============================================================
def _cpu_usage():
    with open("/proc/stat", "r") as f:
        fld = f.readline().split()
    idle1, total1 = int(fld[4]), sum(int(x) for x in fld[1:])
    time.sleep(0.1)
    with open("/proc/stat", "r") as f:
        fld = f.readline().split()
    idle2, total2 = int(fld[4]), sum(int(x) for x in fld[1:])
    return round((1 - (idle2 - idle1) / (total2 - total1)) * 100, 1)


def _mem_usage():
    with open("/proc/meminfo", "r") as f:
        total = int(f.readline().split()[1])
        avail = int(f.readline().split()[1])
    return round((1 - avail / total) * 100, 1)


def _disk_usage():
    stat = os.statvfs("/")
    return round((1 - stat.f_bavail / stat.f_blocks) * 100, 1)


# ============================================================
# 心跳线程
# ============================================================
def heartbeat_loop(interval=30):
    while True:
        time.sleep(interval)
        try:
            cpu = _cpu_usage()
            mem = _mem_usage()
            disk = _disk_usage()
            payload = {"deviceName": DEVICE_NAME, "cpuUsage": cpu,
                       "memoryUsage": mem, "diskUsage": disk}
            url = f"{BACKEND_URL}/api/v1/edge/heartbeat"
            body = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(url, data=body, headers={
                "Content-Type": "application/json", "X-API-Key": API_KEY})
            urllib.request.urlopen(req, timeout=5)
            print(f"[HEARTBEAT] cpu={cpu}% mem={mem}% disk={disk}%")
        except Exception as e:
            print(f"[HEARTBEAT] {e}")


# ============================================================
# 启动
# ============================================================
def main():
    global BACKEND_URL, API_KEY, DEVICE_NAME

    parser = argparse.ArgumentParser(description="Trasher Edge HTTP Server")
    parser.add_argument("--backend", default="http://localhost:8080")
    parser.add_argument("--key", default="edge-key-2026")
    parser.add_argument("--name", default="raspberry-pi-5")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--heartbeat", type=int, default=30)
    args = parser.parse_args()

    BACKEND_URL = args.backend.rstrip("/")
    API_KEY = args.key
    DEVICE_NAME = args.name

    print(f"[INIT] 后端: {BACKEND_URL}")
    if not load_model():
        print("[INIT] 模型加载失败，仅提供复位/状态接口")

    if args.heartbeat > 0:
        t = threading.Thread(target=heartbeat_loop, args=(args.heartbeat,), daemon=True)
        t.start()
        print(f"[INIT] 心跳: {args.heartbeat}s")

    print(f"[INIT] HTTP 服务: 0.0.0.0:{args.port}")
    app.run(host="0.0.0.0", port=args.port, debug=False)


if __name__ == "__main__":
    main()
