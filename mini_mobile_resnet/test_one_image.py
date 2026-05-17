"""
树莓派单图测试脚本（无数据集依赖版）
用法:
  python test_one.py --img /path/to/photo.jpg
"""

import argparse
import time
import torch
import torch.nn.functional as F
from PIL import Image
import torchvision.transforms as transforms
from model.model import MiniMobileResNet

# ==================== 配置 ====================
IMG_SIZE = 224
DEVICE = "cpu"   # 树莓派用CPU

DEFAULT_MODEL_PATH = "model_pth/minimobileresnet_best.pth"

# 标准化参数
MEAN = [0.645832, 0.579004, 0.513855]
STD  = [0.294306, 0.299911, 0.329036]

# 类别名称列表（与模型输出顺序一致）
CLASS_NAMES = [
    "其他垃圾_一次性杯",
    "其他垃圾_口罩",
    "其他垃圾_毛巾",
    "其他垃圾_湿纸巾",
    "其他垃圾_百洁布",
    "其他垃圾_眼镜",
    "其他垃圾_胶带",
    "其他垃圾_餐盒",
    "其他垃圾_验孕棒",
    "厨余垃圾_哈密瓜",
    "厨余垃圾_圣女果",
    "厨余垃圾_巴旦木",
    "厨余垃圾_板栗",
    "厨余垃圾_汉堡",
    "厨余垃圾_火龙果",
    "厨余垃圾_炸鸡",
    "厨余垃圾_瓜子",
    "厨余垃圾_生肉",
    "厨余垃圾_白萝卜",
    "厨余垃圾_胡萝卜",
    "厨余垃圾_草莓",
    "厨余垃圾_菠萝",
    "厨余垃圾_薯条",
    "厨余垃圾_蛋",
    "厨余垃圾_蛋挞",
    "厨余垃圾_青菜",
    "厨余垃圾_骨肉相连",
    "厨余垃圾_鸡翅",
    "可回收物_乒乓球拍",
    "可回收物_充电头",
    "可回收物_八宝粥",
    "可回收物_剪刀",
    "可回收物_台灯",
    "可回收物_呼啦圈",
    "可回收物_帽子",
    "可回收物_手提包",
    "可回收物_插线板",
    "可回收物_泡沫盒",
    "可回收物_玻璃球",
    "可回收物_电牙刷",
    "可回收物_茶叶罐",
    "可回收物_袜子",
    "可回收物_裤子",
    "可回收物_计算器",
    "可回收物_路由器",
    "可回收物_鼠标",
    "有害垃圾_LED灯泡",
    "有害垃圾_杀虫剂",
    "有害垃圾_滴眼液瓶",
    "有害垃圾_玻璃灯管",
    "有害垃圾_电池",
    "有害垃圾_红花油",
    "有害垃圾_纽扣电池",
    "有害垃圾_药片",
    "有害垃圾_蓄电池"
]

# ==================== 图像预处理 ====================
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

# ==================== 模型加载 ====================
def load_model(model_path, num_classes):
    model = MiniMobileResNet(num_classes=num_classes).to(DEVICE)
    state_dict = torch.load(model_path, map_location=DEVICE)
    model.load_state_dict(state_dict)
    model.eval()
    return model

# ==================== 主程序 ====================
def main():
    parser = argparse.ArgumentParser(description="树莓派垃圾分类单图测试")
    parser.add_argument('--img', required=True, help='图片路径')
    parser.add_argument('--model_path', default=DEFAULT_MODEL_PATH, help='模型文件路径')
    args = parser.parse_args()

    num_classes = len(CLASS_NAMES)
    print(f"类别数量：{num_classes}")

    model = load_model(args.model_path, num_classes)
    print(f"模型已加载到 {DEVICE}")

    img = Image.open(args.img).convert('RGB')
    img = padding_black(img)
    img_tensor = preprocess(img).unsqueeze(0).to(DEVICE)

    print("推理中...")
    with torch.no_grad():
        t0 = time.time()
        logits = model(img_tensor)
        t1 = time.time()
        probs = F.softmax(logits, dim=1)
        top5_prob, top5_idx = torch.topk(probs, k=5, dim=1)

    print("\n" + "="*50)
    print("          垃圾分类预测结果")
    print("="*50)
    for rank in range(5):
        idx = top5_idx[0, rank].item()
        prob = top5_prob[0, rank].item()
        print(f"Top-{rank+1}: ID:{idx:<3d}  {CLASS_NAMES[idx]:<25s} 置信度: {prob:.4f} ({prob*100:.2f}%)")
    print(f"\n推理耗时: {(t1 - t0) * 1000:.2f} ms")
    print("="*50)

if __name__ == '__main__':
    main()