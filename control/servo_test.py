import lgpio
from time import sleep

SERVO_DOWN = 14
SERVO_UP   = 12
PULSE_MIN = 500
PULSE_MAX = 2500
CENTER = 90                     # 默认中间位置

def set_angle(h, pin, angle):
    angle = max(0, min(180, angle))
    pulse = PULSE_MIN + (PULSE_MAX - PULSE_MIN) * angle / 180.0
    lgpio.tx_servo(h, pin, int(pulse))

def init_servos(h):
    """系统初始化：两个舵机都回中"""
    set_angle(h, SERVO_DOWN, CENTER)
    set_angle(h, SERVO_UP, CENTER)
    sleep(0.5)                  # 等待到位

def classify_and_act(h, class_id):
    """
    根据垃圾分类 id 执行对应动作，动作完成后恢复中位。
    class_id : 0~55 的整数
    """
    if 0 <= class_id <= 9:                     # 其他垃圾
        set_angle(h, SERVO_UP, 45)
        sleep(1.0)                             # 根据实际需要调整
        set_angle(h, SERVO_UP, CENTER)         # 恢复

    elif 10 <= class_id <= 28:                 # 厨余垃圾
        set_angle(h, SERVO_UP, 135)
        sleep(1.0)
        set_angle(h, SERVO_UP, CENTER)

    elif 29 <= class_id <= 46:                 # 可回收物
        set_angle(h, SERVO_DOWN, 0)
        sleep(1.0)
        set_angle(h, SERVO_UP, 45)
        sleep(1.0)
        set_angle(h, SERVO_UP, CENTER)         # UP 先恢复
        set_angle(h, SERVO_DOWN, CENTER)       # DOWN 再恢复

    elif 47 <= class_id <= 55:                 # 有害垃圾
        set_angle(h, SERVO_DOWN, 0)
        sleep(1.0)
        set_angle(h, SERVO_UP, 45)
        sleep(1.0)
        set_angle(h, SERVO_UP, CENTER)
        set_angle(h, SERVO_DOWN, CENTER)

    # class_id 不在上述范围不动作


if __name__ == '__main__':
    h = lgpio.gpiochip_open(0)
    lgpio.gpio_claim_output(h, SERVO_DOWN)
    lgpio.gpio_claim_output(h, SERVO_UP)

    try:
        init_servos(h)

        # 测试只运行一次
        class_id = 30
        if class_id >= 0:
            classify_and_act(h, class_id)
            sleep(0.5)

        # 如果以后要循环识别，再用 while True + get_class_id()

    except KeyboardInterrupt:
        pass
    finally:
        set_angle(h, SERVO_DOWN, CENTER)
        set_angle(h, SERVO_UP, CENTER)
        sleep(0.5)
        lgpio.tx_servo(h, SERVO_UP, 0)
        lgpio.tx_servo(h, SERVO_DOWN, 0)
        lgpio.gpio_free(h, SERVO_UP)
        lgpio.gpio_free(h, SERVO_DOWN)
        lgpio.gpiochip_close(h)