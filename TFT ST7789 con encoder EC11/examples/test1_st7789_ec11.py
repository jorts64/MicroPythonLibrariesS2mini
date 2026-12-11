from machine import Pin, SPI
from st7789_ec11 import ST7789, ST7789Graphics, EC11, color565
import time

spi = SPI(
    1,
    baudrate=20_000_000,
    polarity=0,
    phase=0,
    sck=Pin(40),
    mosi=Pin(39),
    miso=None,
)

lcd = ST7789(spi, cs=36, dc=37, rst=38, rotation=1)
gfx = ST7789Graphics(lcd, background=color565(0, 0, 0))
knob = EC11(a=34, b=21, sw=18, key0=17)

BLACK = color565(0, 0, 0)
WHITE = color565(255, 255, 255)
BLUE = color565(20, 90, 240)
DARK_GRAY = color565(45, 45, 45)

BAR_X = 60
BAR_Y = 110
BAR_W = 200
BAR_H = 24

value = 0


def draw_screen():
    gfx.fill(BLACK)
    gfx.text("ENCODER", 8, 8, WHITE)
    gfx.rect(BAR_X - 1, BAR_Y - 1, BAR_W + 2, BAR_H + 2, WHITE)
    gfx.fill_rect(BAR_X, BAR_Y, BAR_W, BAR_H, DARK_GRAY)
    gfx.fill_rect(BAR_X, BAR_Y, BAR_W * value // 100, BAR_H, BLUE)
    gfx.text("{:3d}%".format(value), BAR_X, BAR_Y + 36, WHITE)
    gfx.show()


draw_screen()

while True:
    steps, push_pressed = knob.poll()
    changed = False

    if steps:
        value = max(0, min(100, value + steps))
        changed = True

    if push_pressed:
        value = 0
        changed = True

    if knob.poll_key0():
        value = 50
        changed = True

    if changed:
        # Redibuja solo la barra y el porcentaje.
        gfx.fill_rect(BAR_X, BAR_Y, BAR_W, BAR_H, DARK_GRAY)
        gfx.fill_rect(BAR_X, BAR_Y, BAR_W * value // 100, BAR_H, BLUE)
        gfx.fill_rect(BAR_X, BAR_Y + 36, 40, 8, BLACK)
        gfx.text("{:3d}%".format(value), BAR_X, BAR_Y + 36, WHITE)

        gfx.show(BAR_X - 1, BAR_Y - 1, BAR_W + 2, BAR_H + 2)
        gfx.show(BAR_X, BAR_Y + 36, 40, 8)

    time.sleep_ms(3)
