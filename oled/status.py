'''
    中文字体文泉驿微米黑：sudo apt install fonts-wqy-microhei
    
    服务：/etc/systemd/system/oled-status.service
    sudo systemctl restart oled-status.service
'''
import os
import time
import busio
import board
import adafruit_ssd1306

from PIL import Image, ImageDraw, ImageFont
import subprocess

import json
import threading
import socket

# ========== 进程间通讯设置 ==========
# LISTENER_ADDRESS = ('localhost', 6000)   # localhost TCP
SOCKET_NAME = "\0trash_result"   # Linux 抽象套接字，以 \0 开头表示抽象地址
RESULT_TTL = 30  # 秒

latest_result = None
result_timestamp = 0.0
lock = threading.Lock()

def server_thread():
    """后台监听域套接字"""
    global latest_result, result_timestamp
    
    # 创建 Unix 域套接字（数据报或流均可，这里用流式）
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        # 绑定抽象地址（Linux）
        sock.bind(SOCKET_NAME)
        sock.listen(1)
        print("[IPC] 监听抽象套接字: \\0trash_result")
    except Exception as e:
        print(f"[IPC] 套接字创建失败: {e}")
        return
    while True:
        try:
            conn, _ = sock.accept()
            # 接收数据（假设一次发送不超过 4096 字节）
            data = conn.recv(4096)
            conn.close()
            if not data:
                continue
            # 解析 JSON：格式 {"label": "可回收", "prob": 0.95, "timestamp": 1734567890.0}
            msg = json.loads(data.decode('utf-8'))
            with lock:
                latest_result = msg
                result_timestamp = time.time()
        except json.JSONDecodeError:
            print("[IPC] JSON 解析错误")
        except Exception as e:
            print(f"[IPC] 错误: {e}")

# 启动监听守护线程，主程序退出时自动结束
threading.Thread(target=server_thread, daemon=True).start()

def get_font(font_size=9):
    """获取中文字体，优先使用微米黑，否则回退到内置字体"""
    font_paths = [
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",    # 文泉驿微米黑路径
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", # 原始英文字体作为fallback
    ]
    for font_path in font_paths:
        if os.path.exists(font_path):
            try:
                return ImageFont.truetype(font_path, font_size)
            except Exception as e:
                print(f"加载字体失败 {font_path}: {e}")
    # 如果都失败，使用默认字体（不支持中文）
    return ImageFont.load_default()

def get_system_info():
     # 获取系统信息（这部分完全不用改）
    cmd = "hostname -I | cut -d\' \' -f1"
    IP = subprocess.check_output(cmd, shell=True).decode().strip()
    cmd = "top -bn1 | grep load | awk '{printf \"CPU Load: %.2f\", $(NF-2)}'"
    CPU = subprocess.check_output(cmd, shell=True).decode().strip()
    cmd = "free -m | awk 'NR==2{printf \"Mem: %s/%sMB %.2f%%\", $3,$2,$3*100/$2 }'"
    Mem = subprocess.check_output(cmd, shell=True).decode().strip()
    cmd = "df -h | awk '$NF==\"/\"{printf \"Disk: %d/%dGB %s\", $3,$2,$5}'"
    Disk = subprocess.check_output(cmd, shell=True).decode().strip()
    return IP, CPU, Mem, Disk


def main():
    # I2C 初始化
    i2c = busio.I2C(board.SCL, board.SDA)               # 使用硬件 I2C
    oled = adafruit_ssd1306.SSD1306_I2C(128, 32, i2c)   # 128x32 屏幕
    # oled = adafruit_ssd1306.SSD1306_I2C(128, 32, i2c, addr=0x3D)

    # 清屏
    oled.fill(0)   # 填充黑色
    oled.show()

    # 创建图像与绘图对象
    width = oled.width
    height = oled.height
    image = Image.new("1", (width, height))
    draw = ImageDraw.Draw(image)

    # 加载默认字体
    font = get_font(9)

    # 一些布局参数
    padding = -2
    top = padding
    bottom = height - padding
    x = 0

    # 主循环
    while True:
        # 清空图像
        draw.rectangle((0, 0, width, height), outline=0, fill=0)

        IP, CPU, Mem, Disk = get_system_info()

        # 获取进程间传来的最新结果
        with lock:
            result = latest_result
            ts = result_timestamp

        # 检查结果是否过期
        show_trash = False

        if result is not None and (time.time() - ts) < RESULT_TTL:
            label = result.get('label', '???')
            prob = result.get('prob', 0.0)
            ms = result.get('ms', 0)
            show_trash = True

        # 显示
        draw.text((x, top), "IP: " + IP, font=font, fill=255)

        if show_trash:
            if len(label) > 12:
                label = label[:11] + "..."
            oled_label = f"Class: {label}"
            oled_conf = f"Conf: {prob:.1%}"
            oled_ms = f"Time Taken: {ms}ms"
            draw.text((x, top+9), oled_label, font=font, fill=255)
            draw.text((x, top+17), oled_conf, font=font, fill=255)
            draw.text((x, top+25), oled_ms, font=font, fill=255)
        else:
            draw.text((x, top+8), CPU, font=font, fill=255)
            draw.text((x, top+16), Mem, font=font, fill=255)
            draw.text((x, top+25), Disk, font=font, fill=255)

        # 将图像推送到 OLED
        oled.image(image)
        oled.show()

        time.sleep(1)

if __name__ == "__main__":
    main()