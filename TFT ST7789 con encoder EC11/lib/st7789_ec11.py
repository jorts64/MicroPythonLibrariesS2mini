"""Pure-MicroPython ST7789 + EC11 driver and optional RGB565 graphics canvas.

Wire the module's labeled signals to GPIOs and pass those GPIOs to ST7789.
ST7789Graphics adds a full RGB565 framebuffer, bitmap-font and PNG helpers.
"""

from machine import Pin, SPI
import time
import framebuf
from array import array


def color565(r, g, b):
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)


class ST7789:
    WIDTH = 320
    HEIGHT = 240

    def __init__(self, spi, cs, dc, rst, width=320, height=240,
                 rotation=1, x_offset=0, y_offset=0, invert=False, bgr=False,
                 backlight=None):
        self.spi = spi
        self.width, self.height = width, height
        self.cs = Pin(cs, Pin.OUT, value=1) if cs is not None else None
        self.dc = Pin(dc, Pin.OUT, value=1)
        self.rst = Pin(rst, Pin.OUT, value=1) if rst is not None else None
        self.backlight = Pin(backlight, Pin.OUT, value=1) if backlight is not None else None
        self.x_offset, self.y_offset = x_offset, y_offset
        self.bgr = bool(bgr)
        self._buf = bytearray(256)
        self._pixel_buf = bytearray(2)
        if self.rst:
            self.rst(0); time.sleep_ms(50); self.rst(1); time.sleep_ms(120)
        self._command(0x01); time.sleep_ms(150)  # SWRESET
        self._command(0x11); time.sleep_ms(120)  # SLPOUT
        self._command(0x3A, b'\x55')            # RGB565
        self._command(0x36, b'\x00')            # MADCTL, set by rotation()
        # This module renders complemented colors with INVON; default to
        # inversion off, but retain an option for panels that need INVON.
        self._command(0x21 if invert else 0x20)  # INVON / INVOFF
        self._command(0x13)                      # NORON
        self._command(0x29); time.sleep_ms(20)   # DISPON
        self.rotation(rotation)

    def _select(self, active):
        if self.cs:
            self.cs(0 if active else 1)

    def _command(self, command, data=None):
        self._select(True)
        self.dc(0)
        self.spi.write(bytes((command,)))
        if data:
            self.dc(1)
            self.spi.write(data)
        self._select(False)

    def rotation(self, value):
        """Set orientation 0..3. Rotation 1 is 320x240 landscape."""
        value &= 3
        # MY, MX, MV; this module uses RGB order unless bgr=True is requested.
        madctl = (0x00, 0x60, 0xC0, 0xA0)[value]
        if self.bgr:
            madctl |= 0x08
        self._command(0x36, bytes((madctl,)))
        self.rotation_value = value
        if value & 1:
            self.width, self.height = 320, 240
        else:
            self.width, self.height = 240, 320

    def _window(self, x, y, w, h):
        x0, y0 = x + self.x_offset, y + self.y_offset
        x1, y1 = x0 + w - 1, y0 + h - 1
        self._command(0x2A, bytes((x0 >> 8, x0 & 255, x1 >> 8, x1 & 255)))
        self._command(0x2B, bytes((y0 >> 8, y0 & 255, y1 >> 8, y1 & 255)))
        self._select(True)
        self.dc(0); self.spi.write(b'\x2C')
        self.dc(1)

    def fill(self, color):
        self.fill_rect(0, 0, self.width, self.height, color)

    def fill_rect(self, x, y, w, h, color):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.width, x + w), min(self.height, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        self._window(x0, y0, x1 - x0, y1 - y0)
        hi, lo = (color >> 8) & 255, color & 255
        for i in range(0, len(self._buf), 2):
            self._buf[i], self._buf[i + 1] = hi, lo
        remaining = (x1 - x0) * (y1 - y0) * 2
        while remaining:
            count = min(remaining, len(self._buf))
            self.spi.write(memoryview(self._buf)[:count])
            remaining -= count
        self._select(False)

    def pixel(self, x, y, color):
        if 0 <= x < self.width and 0 <= y < self.height:
            self._window(x, y, 1, 1)
            self._pixel_buf[0], self._pixel_buf[1] = color >> 8, color & 255
            self.spi.write(self._pixel_buf)
            self._select(False)

    def hline(self, x, y, w, color):
        self.fill_rect(x, y, w, 1, color)

    def vline(self, x, y, h, color):
        self.fill_rect(x, y, 1, h, color)


class ST7789Graphics:
    """RGB565 framebuffer and font/PNG helpers for an initialized ST7789.

    Drawing calls update RAM only. Call ``show()`` to transfer the framebuffer
    to the display. The buffer uses 2 bytes per pixel (153,600 bytes at 320x240).
    """
    def __init__(self, display, background=0x0000, text_color=0xFFFF):
        self.display = display
        self.width, self.height = display.width, display.height
        self.buffer = bytearray(self.width * self.height * 2)
        self.framebuf = framebuf.FrameBuffer(
            self.buffer, self.width, self.height, framebuf.RGB565
        )
        self.background = background
        self.text_color = text_color
        self._txrow = bytearray(self.width * 2)

    @staticmethod
    def color565(r, g, b):
        return color565(r, g, b)

    def fill(self, color=None):
        self.framebuf.fill(self.background if color is None else color)

    def pixel(self, x, y, color=None):
        if color is None:
            return self.framebuf.pixel(x, y)
        self.framebuf.pixel(x, y, color)

    def line(self, x1, y1, x2, y2, color=None):
        self.framebuf.line(x1, y1, x2, y2,
                           self.text_color if color is None else color)

    def hline(self, x, y, w, color=None):
        self.framebuf.hline(x, y, w,
                            self.text_color if color is None else color)

    def vline(self, x, y, h, color=None):
        self.framebuf.vline(x, y, h,
                            self.text_color if color is None else color)

    def rect(self, x, y, w, h, color=None, fill=False):
        self.framebuf.rect(x, y, w, h,
                           self.text_color if color is None else color, fill)

    def fill_rect(self, x, y, w, h, color=None):
        self.framebuf.fill_rect(x, y, w, h,
                                self.text_color if color is None else color)

    def ellipse(self, x, y, xr, yr, color=None, fill=False, mask=0x0F):
        self.framebuf.ellipse(x, y, xr, yr,
                              self.text_color if color is None else color,
                              fill, mask)

    def poly(self, x, y, coords, color=None, fill=False):
        if not isinstance(coords, array):
            coords = array('h', coords)
        self.framebuf.poly(x, y, coords,
                           self.text_color if color is None else color, fill)

    def scroll(self, dx, dy):
        self.framebuf.scroll(dx, dy)

    def blit(self, source, x, y, key=-1, palette=None):
        self.framebuf.blit(source, x, y, key, palette)

    def text(self, string, x, y, color=None):
        self.framebuf.text(string, x, y,
                           self.text_color if color is None else color)

    def draw_text(self, text, x, y, font, color=None, background=None):
        """Draw a SH1116-font-compatible bitmap font in RGB565 colors."""
        fg = self.text_color if color is None else color
        cx, cy = x, y
        for ch in text:
            if ch == '\n':
                cx, cy = x, cy + font.HEIGHT
                continue
            if background is not None:
                self.framebuf.fill_rect(cx, cy, font.WIDTH, font.HEIGHT,
                                        background)
            glyph = ord(ch)
            if font.FIRST <= glyph <= font.LAST:
                index = (glyph - font.FIRST) * font.HEIGHT
                for row in range(font.HEIGHT):
                    bits = font._FONT[index + row]
                    for col in range(font.WIDTH):
                        if bits & (0x80 >> col):
                            self.framebuf.pixel(cx + col, cy + row, fg)
            cx += font.WIDTH
        return cx, cy

    def charset(self, font, pause=1, color=None, background=None):
        """Show a font's full FIRST..LAST character range page by page."""
        cols = self.width // font.WIDTH
        rows = self.height // font.HEIGHT
        if not cols or not rows:
            return
        per_page = cols * rows
        total = font.LAST - font.FIRST + 1
        start = 0
        while start < total:
            self.fill(self.background if background is None else background)
            for slot in range(min(per_page, total - start)):
                code = font.FIRST + start + slot
                self.draw_text(chr(code), (slot % cols) * font.WIDTH,
                               (slot // cols) * font.HEIGHT, font,
                               color=color)
            self.show()
            start += per_page
            if start < total and pause:
                time.sleep(pause)

    @staticmethod
    def _u32(data, offset):
        return ((data[offset] << 24) | (data[offset + 1] << 16) |
                (data[offset + 2] << 8) | data[offset + 3])

    @staticmethod
    def _paeth(a, b, c):
        p = a + b - c
        pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
        if pa <= pb and pa <= pc:
            return a
        if pb <= pc:
            return b
        return c

    @staticmethod
    def _rgb565(r, g, b):
        return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)

    def _blend_png_pixel(self, x, y, r, g, b, alpha):
        if alpha <= 0 or not (0 <= x < self.width and 0 <= y < self.height):
            return
        if alpha < 255:
            old = self.framebuf.pixel(x, y)
            dr = (((old >> 11) & 31) * 255 + 15) // 31
            dg = (((old >> 5) & 63) * 255 + 31) // 63
            db = ((old & 31) * 255 + 15) // 31
            inv = 255 - alpha
            r = (r * alpha + dr * inv + 127) // 255
            g = (g * alpha + dg * inv + 127) // 255
            b = (b * alpha + db * inv + 127) // 255
        self.framebuf.pixel(x, y, self._rgb565(r, g, b))

    def draw_png(self, path, x=0, y=0):
        """Draw non-interlaced, 8-bit RGB/RGBA/gray/indexed PNG; call show().

        PNG data is decompressed in RAM. Images larger than this framebuffer
        are rejected to keep the memory requirement bounded.
        """
        try:
            import uzlib
        except ImportError:
            import zlib as uzlib

        signature = b'\x89PNG\r\n\x1a\n'
        compressed = bytearray()
        palette = None
        transparency = None
        width = height = bit_depth = color_type = interlace = None
        with open(path, 'rb') as image:
            if image.read(8) != signature:
                raise ValueError('Not a PNG file')
            while True:
                header = image.read(8)
                if len(header) != 8:
                    raise ValueError('Truncated PNG chunk header')
                length = self._u32(header, 0)
                kind = header[4:8]
                chunk = image.read(length)
                if len(chunk) != length:
                    raise ValueError('Truncated PNG chunk')
                if kind == b'IHDR':
                    width = self._u32(chunk, 0)
                    height = self._u32(chunk, 4)
                    bit_depth, color_type = chunk[8], chunk[9]
                    interlace = chunk[12]
                elif kind == b'PLTE':
                    palette = chunk
                elif kind == b'tRNS':
                    transparency = chunk
                elif kind == b'IDAT':
                    compressed.extend(chunk)
                elif kind == b'IEND':
                    image.read(4)  # CRC
                    break
                image.read(4)  # CRC

        if width is None or not width or not height:
            raise ValueError('Missing or invalid PNG dimensions')
        if bit_depth != 8 or interlace != 0:
            raise ValueError('Use an 8-bit, non-interlaced PNG')
        if width > self.width or height > self.height:
            raise ValueError('PNG must fit within the framebuffer dimensions')
        channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(color_type)
        if channels is None:
            raise ValueError('Unsupported PNG color type')
        if color_type == 3 and (not palette or len(palette) % 3):
            raise ValueError('Indexed PNG is missing a valid palette')
        import gc
        gc.collect()
        raw = uzlib.decompress(compressed)
        compressed = None
        gc.collect()
        stride = width * channels
        if len(raw) < height * (stride + 1):
            raise ValueError('Incomplete PNG image data')

        previous = bytearray(stride)
        row = bytearray(stride)
        offset = 0
        for py in range(height):
            filter_type = raw[offset]
            offset += 1
            for i in range(stride):
                value = raw[offset + i]
                left = row[i - channels] if i >= channels else 0
                above = previous[i]
                upper_left = previous[i - channels] if i >= channels else 0
                if filter_type == 1:
                    value += left
                elif filter_type == 2:
                    value += above
                elif filter_type == 3:
                    value += (left + above) >> 1
                elif filter_type == 4:
                    value += self._paeth(left, above, upper_left)
                elif filter_type != 0:
                    raise ValueError('Unsupported PNG row filter')
                row[i] = value & 255
            offset += stride

            for px in range(width):
                i = px * channels
                alpha = 255
                if color_type == 0:
                    r = g = b = row[i]
                elif color_type == 2:
                    r, g, b = row[i], row[i + 1], row[i + 2]
                elif color_type == 3:
                    index = row[i]
                    if index * 3 + 2 >= len(palette):
                        raise ValueError('PNG palette index is out of range')
                    r, g, b = palette[index * 3:index * 3 + 3]
                    if transparency and index < len(transparency):
                        alpha = transparency[index]
                elif color_type == 4:
                    r = g = b = row[i]
                    alpha = row[i + 1]
                else:  # RGBA
                    r, g, b, alpha = row[i], row[i + 1], row[i + 2], row[i + 3]
                self._blend_png_pixel(x + px, y + py, r, g, b, alpha)

            previous, row = row, previous
        return width, height

    image = draw_png

    def show(self, x=0, y=0, w=None, h=None):
        """Transfer the whole buffer or a clipped rectangle to the TFT."""
        if w is None:
            w = self.width
        if h is None:
            h = self.height
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.width, x + w), min(self.height, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        width, height = x1 - x0, y1 - y0
        self.display._window(x0, y0, width, height)
        src = memoryview(self.buffer)
        nbytes = width * 2
        for row in range(y0, y1):
            start = (row * self.width + x0) * 2
            for i in range(0, nbytes, 2):
                # FrameBuffer RGB565 words are native little-endian on ESP32;
                # ST7789 SPI expects the high byte first.
                self._txrow[i] = src[start + i + 1]
                self._txrow[i + 1] = src[start + i]
            self.display.spi.write(memoryview(self._txrow)[:nbytes])
        self.display._select(False)


class EC11:
    """Pollable quadrature encoder with switch debounce.

    ``poll()`` returns (steps, pressed_event); steps may be negative.
    Call frequently (e.g. every 2–5 ms) to avoid missing fast turns.
    """
    _TRANSITIONS = (0, -1, 1, 0, 1, 0, 0, -1,
                    -1, 0, 0, 1, 0, 1, -1, 0)

    def __init__(self, a, b, sw=None, key0=None, pull=Pin.PULL_UP,
                 debounce_ms=30, steps_per_detent=4):
        self.a = Pin(a, Pin.IN, pull)
        self.b = Pin(b, Pin.IN, pull)
        self.sw = Pin(sw, Pin.IN, pull) if sw is not None else None
        self.key0 = Pin(key0, Pin.IN, pull) if key0 is not None else None
        self.debounce_ms = debounce_ms
        self.steps_per_detent = max(1, steps_per_detent)
        self._old = (self.a.value() << 1) | self.b.value()
        self._accum = 0
        self._pressed = 0
        self._last_change = time.ticks_ms()
        self._key0_pressed = self.key0.value() if self.key0 else 1
        self._key0_change = time.ticks_ms()

    def poll(self):
        now = time.ticks_ms()
        current = (self.a.value() << 1) | self.b.value()
        self._accum += self._TRANSITIONS[(self._old << 2) | current]
        self._old = current
        steps = 0
        while self._accum >= self.steps_per_detent:
            steps += 1; self._accum -= self.steps_per_detent
        while self._accum <= -self.steps_per_detent:
            steps -= 1; self._accum += self.steps_per_detent
        pressed_event = False
        if self.sw is not None:
            value = self.sw.value()
            if value != self._pressed and time.ticks_diff(now, self._last_change) >= self.debounce_ms:
                self._pressed = value
                self._last_change = now
                pressed_event = value == 0  # active-low switch press
        return steps, pressed_event

    def poll_key0(self):
        """Return True once when the separate KO/KEY0 button is pressed."""
        if self.key0 is None:
            return False
        now = time.ticks_ms()
        value = self.key0.value()
        if value != self._key0_pressed and time.ticks_diff(now, self._key0_change) >= self.debounce_ms:
            self._key0_pressed = value
            self._key0_change = now
            return value == 0
        return False
