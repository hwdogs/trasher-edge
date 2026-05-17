import lgpio
from time import sleep

SERVO_DOWN = 14
SERVO_UP   = 12
PULSE_MIN = 500
PULSE_MAX = 2500
CENTER = 90

_h = None               # 全局 GPIO 句柄

def set_angle(pin, angle):
    """内部使用，发送角度到指定引脚"""
    global _h
    angle = max(0, min(180, angle))
    pulse = PULSE_MIN + (PULSE_MAX - PULSE_MIN) * angle / 180.0
    lgpio.tx_servo(_h, pin, int(pulse))

def init():
    """模块初始化：打开 GPIO 并让舵机回中"""
    global _h
    _h = lgpio.gpiochip_open(0)
    lgpio.gpio_claim_output(_h, SERVO_DOWN)
    lgpio.gpio_claim_output(_h, SERVO_UP)
    set_angle(SERVO_DOWN, CENTER)
    set_angle(SERVO_UP, CENTER)
    sleep(0.5)

def classify_and_act(class_id):
    """根据垃圾类别执行对应动作，完成后自动回中"""
    global _h
    if _h is None:
        raise RuntimeError("请先调用 init() 初始化舵机")

    if 0 <= class_id <= 9:                     # 其他垃圾 (9 类)
        set_angle(SERVO_UP, 135)
        sleep(1.0)
        set_angle(SERVO_UP, CENTER)

    elif 10 <= class_id <= 28:                  # 厨余垃圾 (19 类)
        set_angle(SERVO_UP, 60)
        sleep(1.0)
        set_angle(SERVO_UP, CENTER)

    elif 29 <= class_id <= 46:                 # 可回收物 (18 类)
        set_angle(SERVO_DOWN, 0)
        sleep(1.0)
        set_angle(SERVO_UP, 135)
        sleep(1.0)
        set_angle(SERVO_UP, CENTER)
        set_angle(SERVO_DOWN, CENTER)

    elif 47 <= class_id <= 55:                 # 有害垃圾 (9 类)
        set_angle(SERVO_DOWN, 0)
        sleep(1.0)
        set_angle(SERVO_UP, 60)
        sleep(1.0)
        set_angle(SERVO_UP, CENTER)
        set_angle(SERVO_DOWN, CENTER)

def reset():
    """摄像头复位：两个舵机回到中位"""
    global _h
    if _h is None:
        raise RuntimeError("请先调用 init() 初始化舵机")
    set_angle(SERVO_DOWN, CENTER)
    set_angle(SERVO_UP, CENTER)
    sleep(0.5)

def stop():
    """关断 PWM 信号，舵机断电（不释放 GPIO, 可再次 init）"""
    global _h
    if _h is not None:
        lgpio.tx_servo(_h, SERVO_UP, 0)
        lgpio.tx_servo(_h, SERVO_DOWN, 0)

def cleanup():
    """程序退出前调用，释放资源"""
    global _h
    if _h is not None:
        set_angle(SERVO_DOWN, CENTER)
        set_angle(SERVO_UP, CENTER)
        sleep(0.5)
        lgpio.tx_servo(_h, SERVO_UP, 0)
        lgpio.tx_servo(_h, SERVO_DOWN, 0)
        lgpio.gpio_free(_h, SERVO_UP)
        lgpio.gpio_free(_h, SERVO_DOWN)
        lgpio.gpiochip_close(_h)
        _h = None