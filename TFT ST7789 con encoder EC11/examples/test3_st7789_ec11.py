from machine import Pin, SPI
from st7789_ec11 import ST7789, EC11, ST7789Graphics, color565
import vga2_fonts_8x8 as font
import vga2_fonts_8x16 as font16

spi = SPI(1, baudrate=20_000_000, polarity=0, phase=0,
          sck=Pin(40), mosi=Pin(39), miso=None)
lcd = ST7789(spi, cs=36, dc=37, rst=38, rotation=1)
knob = EC11(a=34, b=21, sw=18, key0=17)

BLACK = color565(0, 0, 0)
WHITE = color565(255, 255, 255)
BLUE = color565(20, 90, 240)

gfx = ST7789Graphics(lcd, background=BLACK, text_color=BLUE)

gfx.fill(BLACK)
gfx.draw_png('/salida.png', 0, 0)
gfx.show()

