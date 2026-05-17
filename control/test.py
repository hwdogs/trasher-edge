import lgpio
from time import sleep

SERVO_PIN_DOWN = 14          # 你实际使用的引脚
SERVO_PIN_UP = 12
PWM_FREQ = 50
PULSE_MIN = 500
PULSE_MAX = 2500

def pulse_to_duty(pulse_us):
    return pulse_us * PWM_FREQ / 10000.0

def set_angle(h, pin, angle):
    angle = max(0, min(180, angle))
    pulse = PULSE_MIN + (PULSE_MAX - PULSE_MIN) * angle / 180.0
    # lgpio.tx_pwm(h, pin, PWM_FREQ, pulse_to_duty(pulse))
    lgpio.tx_servo(h, pin, int(pulse))

# 一次性打开 GPIO，并保持
h = lgpio.gpiochip_open(0)
lgpio.gpio_claim_output(h, SERVO_PIN_DOWN)
lgpio.gpio_claim_output(h, SERVO_PIN_UP)

try:
    # # # 上
    # set_angle(h, SERVO_PIN_UP, 90)
    # sleep(1.5)
    # set_angle(h, SERVO_PIN_UP, 45)
    # sleep(1.5)
    # set_angle(h, SERVO_PIN_UP, 90)
    # sleep(1.5)
    # set_angle(h, SERVO_PIN_UP, 135)
    # sleep(1.5)
    # set_angle(h, SERVO_PIN_UP, 90)
    # sleep(1.5)

    # 下
    set_angle(h, SERVO_PIN_DOWN, 90)
    sleep(1.5)
    set_angle(h, SERVO_PIN_DOWN, 0)
    sleep(1.5)
    set_angle(h, SERVO_PIN_DOWN, 180)
    sleep(1.5)
    set_angle(h, SERVO_PIN_DOWN, 90)
    sleep(1.5)



    # set_angle(h, SERVO_PIN_DOWN, 90)
    # sleep(1.5)
    # set_angle(h, SERVO_PIN_UP, 45)
    # sleep(1.5)
    # set_angle(h, SERVO_PIN_UP, 90)
    # sleep(1.5)
    # set_angle(h, SERVO_PIN_UP, 135)
    # sleep(1.5)
    # set_angle(h, SERVO_PIN_UP, 90)
    # sleep(1.5)
    # set_angle(h, SERVO_PIN_DOWN, 90)
    # sleep(1.5)

    # set_angle(h, SERVO_PIN_DOWN, 0)
    # sleep(1.5)
    # set_angle(h, SERVO_PIN_UP, 45)
    # sleep(1.5)
    # set_angle(h, SERVO_PIN_UP, 90)
    # sleep(1.5)
    # set_angle(h, SERVO_PIN_UP, 135)
    # sleep(1.5)
    # set_angle(h, SERVO_PIN_UP, 90)
    # sleep(1.5)
    # set_angle(h, SERVO_PIN_DOWN, 90)
    # sleep(1.5)


except KeyboardInterrupt:
    pass
finally:
    # 程序退出时再停止 PWM 并释放资源
    lgpio.tx_pwm(h, SERVO_PIN_UP, 0, 0)
    lgpio.tx_pwm(h, SERVO_PIN_DOWN, 0, 0)
    lgpio.gpio_free(h, SERVO_PIN_UP)
    lgpio.gpio_free(h, SERVO_PIN_DOWN)
    lgpio.gpiochip_close(h)
