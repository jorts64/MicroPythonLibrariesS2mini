# MicroPython: TFT ST7789 + encoder EC11

Driver MicroPython para el módulo TFT SPI de 2,4 pulgadas, 320×240, con controlador ST7789 y encoder EC11, usado con una LOLIN S2 mini (ESP32-S2). `st7789_ec11.py` contiene el controlador, el encoder y una capa de dibujo con framebuffer RGB565, fuentes y lectura de PNG.

## Pines del módulo

Usa las etiquetas impresas en el módulo, no el orden físico del conector:

| Etiqueta | Función | GPIO de ejemplo en LOLIN S2 mini |
| --- | --- | --- |
| VCC, GND | Alimentación y masa | 3V3, GND |
| SCL | Reloj SPI (SCK) | GPIO40 |
| SDA | Datos SPI hacia la pantalla (MOSI) | GPIO39 |
| CS | Selección SPI | GPIO36 |
| DC | Datos/comandos | GPIO37 |
| RES | Reset | GPIO38 |
| BLK | Retroiluminación, si admite control externo | Sin conectar en el ejemplo |
| A, B | Canales del encoder EC11 | GPIO34, GPIO21 |
| PUSH | Pulsador integrado en el EC11 | GPIO18 |
| KO | Botón independiente de la placa | GPIO17 |

`PUSH` corresponde al interruptor del EC11. `KO` es un botón separado, no otro nombre para `PUSH`. Los números GPIO son una propuesta de ejemplo: verifica que estén expuestos y libres en tu revisión concreta de la placa. Conecta por función eléctrica. SDA/SCL aquí son MOSI/SCK SPI, no I²C. No se usa MISO.

Alimenta con 3,3 V salvo que la serigrafía o documentación de tu revisión indique claramente otra cosa. Las señales ESP32-S2 son de 3,3 V. BLK puede dejarse sin conectar si la retroiluminación ya está alimentada en la placa.

## Inicialización

Copia `st7789_ec11.py` a la placa. Para fuentes personalizadas, copia también `vga2_fonts_8x8.py` y `vga2_fonts_8x16.py`.

```python
from machine import Pin, SPI
from st7789_ec11 import ST7789, EC11

spi = SPI(1, baudrate=20_000_000, polarity=0, phase=0,
          sck=Pin(40), mosi=Pin(39), miso=None)
lcd = ST7789(spi, cs=36, dc=37, rst=38, rotation=1)
knob = EC11(a=34, b=21, sw=18, key0=17)

```

## Framebuffer RGB565, texto y primitivas

`ST7789Graphics` envuelve la pantalla inicializada y asigna un framebuffer RGB565 de 320×240 (153.600 bytes). Los colores se pasan como enteros RGB565; usa `color565(r, g, b)` para convertir canales de 8 bits. Las operaciones de dibujo actualizan el framebuffer y `show()` lo envía a la pantalla.

```python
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

gfx = ST7789Graphics(lcd, background=BLACK, text_color=WHITE)
gfx.fill()
gfx.draw_text('Hola, S2 mini', 8, 8, font16)
gfx.rect(5, 40, 200, 30, BLUE)
gfx.fill_rect(8, 44, 80, 20, BLUE)
gfx.line(0, 100, 319, 100, WHITE)
gfx.show()
```

La API incluye `fill`, `pixel`, `line`, `hline`, `vline`, `rect`, `fill_rect`, `ellipse`, `poly`, `scroll`, `blit`, `text`, `draw_text`, `charset` y `show(x, y, w, h)` para refrescar una región. `draw_text(text, x, y, font, color, background)` acepta módulos de fuentes que expongan `WIDTH`, `HEIGHT`, `FIRST`, `LAST` y `_FONT`, como las dos fuentes incluidas. Su formato de glifo es compatible con `sh1116_fonts`.

La fuente 8×16 incluye indicadores reutilizables; también se dibujan en el framebuffer y requieren `gfx.show()` para verse:

```python
font16.battery(gfx, 72, 10, 140)
font16.bar_done(gfx, 65, 16, 10, 180)
font16.vumeter(gfx, 80, 8, 300, 70)
gfx.show()
```

## Cargar PNG

`draw_png(path, x, y)` dibuja en el framebuffer y devuelve `(ancho, alto)`. Después llama a `show()`. Admite PNG no entrelazados de 8 bits con color RGB, RGBA, escala de grises, gris con alfa o paleta indexada; respeta filtros PNG y transparencia. Requiere `uzlib`, incluido habitualmente en MicroPython. Las imágenes deben caber dentro del tamaño del framebuffer; convierte o reduce las mayores antes de copiarlas a la placa.

```python
gfx.fill(BLACK)
gfx.draw_png('/logo.png', 10, 20)
gfx.show()
```

El framebuffer ocupa 153.600 bytes. La S2 mini especifica 2 MB de PSRAM, pero el firmware debe habilitar su uso. La decodificación PNG descomprime el contenido en memoria y puede requerir varios cientos de KB adicionales; si aparece `MemoryError`, usa imágenes más pequeñas o una compilación de MicroPython con PSRAM disponible.

La librería ofrece `fill`, `fill_rect`, `pixel`, `hline`, `vline`, `rotation`, `color565`, `EC11.poll()` y `EC11.poll_key0()`. `poll()` devuelve `(pasos, pulsación_PUSH)`; los pasos pueden ser negativos. Llama a `poll()` con frecuencia, aproximadamente cada 2–5 ms, para no perder transiciones rápidas.

## Compatibilidad y ajustes

- El controlador se anuncia para 320×240; `rotation=1` configura orientación apaisada. Algunas placas ST7789 necesitan desplazamientos de ventana distintos: ajusta `x_offset`/`y_offset` si la imagen aparece corrida o con bandas.
- Este módulo necesita la inversión lógica desactivada: el driver envía `INVOFF` por defecto. La prueba mostró que `INVON` complementaba los colores (el blanco salía negro). La orientación de color observada en esta placa es RGB; el driver ya usa RGB por defecto. Si otra revisión intercambia rojo y azul, inicializa con `bgr=True`.
- SPI empieza a 20 MHz en modo 0. Si aparecen errores, reduce `baudrate`; la velocidad máxima depende del cableado y del módulo.
- La referencia de producto aportada corresponde a una familia con variantes. Comprueba en tu unidad las etiquetas, la alimentación y si CS/BLK están conectados como entradas. No se ha validado con hardware físico.
- Las llamadas directas a `ST7789.fill_rect()` y `ST7789.pixel()` siguen enviando al panel inmediatamente. La capa `ST7789Graphics` es la que mantiene dibujo en framebuffer hasta llamar a `show()`.

## Fuentes incluidas y referencia

`vga2_fonts_8x8.py` y `vga2_fonts_8x16.py` se basan en las fuentes y API de [jorts64/MicroPythonLibrariesS2mini, carpeta sh1116_fonts](https://github.com/jorts64/MicroPythonLibrariesS2mini/tree/main/sh1116_fonts). Se conserva la licencia MIT del repositorio en `LICENSE`. Para crear fuentes propias, usa el mismo esquema de glifos bitmap: `WIDTH`, `HEIGHT`, `FIRST`, `LAST` y `_FONT`.


## Conversion de imágenes

Con esta orden en un PC con Debian 13 que tenga ImageMagick 7 se puede convertir una imagen (entrada.jpg) a un archivo PNG (salida.png) que cumple los requisitos de gfx.draw_png. La imagen resultante tendrá un tamaño 320x240, con fondo negro y centrada en caso necesario:

~~~
magick entrada.jpg \
  -auto-orient \
  -background black -alpha remove -alpha off \
  -resize 320x240 \
  -gravity center -extent 320x240 \
  -depth 8 -interlace none \
  PNG24:salida.png
~~~

|![TFT 1.8" anterior](img/TFTa.png)|![TFT 2.4" anterior](img/TFTb.png)|
| --- | --- |
|![TFT 1.8" posterior](img/TFTc.png)|![TFT 2.4" posterior](img/TFTd.png)|

