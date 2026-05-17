import os
import sys
import subprocess
import time
import socket
import json
from datetime import datetime

# ---- 项目路径 ----
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE_DIR, "mini_mobile_resnet"))
sys.path.insert(0, os.path.join(BASE_DIR, "control"))

import torch
import torch.nn.functional as F
from PIL import Image
import torchvision.transforms as transforms
from mini_mobile_resnet.model.model import MiniMobileResNet
from control import servo

# ==================== 配置 ====================
IMG_SIZE = 224
DEVICE = "cpu"
MODEL_PATH = os.path.join(BASE_DIR, "mini_mobile_resnet", "model_pth", "minimobileresnet_best.pth")
IMAGES_DIR = os.path.join(BASE_DIR, "images")

MEAN = [0.645832, 0.579004, 0.513855]
STD  = [0.294306, 0.299911, 0.329036]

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

SOCKET_NAME = "\0trash_result"

def send_result(label, prob, ms):
    """发送分类结果到 OLED 显示进程"""
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        sock.connect(SOCKET_NAME)
        msg = {
            "label": label,
            "prob": prob,
            "ms": ms,
            "timestamp": time.time()
        }
        sock.send(json.dumps(msg).encode('utf-8'))
    except Exception as e:
        print(f"发送失败: {e}")
    finally:
        sock.close()


def padding_black(img, img_size=IMG_SIZE):
    w, h = img.size
    scale = img_size / max(w, h)
    new_w, new_h = int(w * scale), int(h * scale)
    img = img.resize((new_w, new_h), Image.BICUBIC)
    bg = Image.new("RGB", (img_size, img_size), (0, 0, 0))
    bg.paste(img, ((img_size - new_w) // 2, (img_size - new_h) // 2))
    return bg


preprocess = transforms.Compose([
    transforms.Resize(IMG_SIZE),
    transforms.ToTensor(),
    transforms.Normalize(mean=MEAN, std=STD)
])


def capture_image():
    """rpicam-still 拍照，无预览，保存到 images/ 目录"""
    os.makedirs(IMAGES_DIR, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(IMAGES_DIR, f"trash_{timestamp}.jpg")

    subprocess.run([
        "rpicam-still",
        "-o", path,
        "--width", "640",
        "--height", "480",
        "-t", "1",           # 1ms 延迟
        "--nopreview"
    ], check=True)

    return path


def load_model(model_path, num_classes):
    """实例化模型、加载.pth权重"""
    model = MiniMobileResNet(num_classes=num_classes).to(DEVICE)
    state_dict = torch.load(model_path, map_location=DEVICE, weights_only=True)
    model.load_state_dict(state_dict)
    model.eval()
    return model


def classify(image_path, model):
    img = Image.open(image_path).convert("RGB")
    img = padding_black(img)
    img_tensor = preprocess(img).unsqueeze(0).to(DEVICE)
    with torch.no_grad():
        logits = model(img_tensor)
        probs = F.softmax(logits, dim=1)
        top1_idx = torch.argmax(probs, dim=1).item()
        top1_prob = probs[0, top1_idx].item()
    return top1_idx, top1_prob


def main():
    print("=" * 50)
    print("  垃圾分类识别 + 舵机分拣 + oled显示")
    print("=" * 50)

    # 1. 拍照
    print("\n[1/4] 拍摄照片...")
    img_path = capture_image()
    print(f"  已保存: {img_path}")

    # 2. 加载模型并识别
    print("\n[2/4] 加载模型并识别...")
    t0 = time.time()
    num_classes = len(CLASS_NAMES)
    model = load_model(MODEL_PATH, num_classes)
    class_id, prob = classify(img_path, model)
    label = CLASS_NAMES[class_id]
    ms = int((time.time() - t0) * 1000)
    print(f"  识别结果: {label}")
    print(f"  置信度:   {prob:.4f} ({prob*100:.2f}%)")
    print(f"  推理时间: {ms}")

    # 3. 舵机分拣
    print(f"\n[3/4] 执行舵机分拣...")
    servo.init()
    servo.classify_and_act(class_id)
    servo.cleanup()
    print("  分拣完成")

    # 4. 发送信息到oled
    print(f"\n[4/4] 发送信息到oled...")
    send_result(label, prob, ms)
    print("  发送完成")

    print("\n" + "=" * 50)
    print(f"  完成! {img_path} -> {label}")
    print("=" * 50)


if __name__ == "__main__":
    main()
