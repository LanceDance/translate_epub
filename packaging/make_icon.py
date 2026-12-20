"""Generate the app icon (icon.png, icon.icns, icon.ico) in this folder. Needs Pillow; .icns needs macOS."""
import shutil, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
S = 1024


def draw() -> Image.Image:
    img = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    # Rounded-square background with a vertical gradient (macOS icon grid: 824px body, centred).
    body, r, off = 824, 185, (S - 824) // 2
    grad = Image.new('RGBA', (body, body))
    top, bottom = (58, 120, 172), (30, 66, 101)
    gd = ImageDraw.Draw(grad)
    for y in range(body):
        t = y / (body - 1)
        gd.line([(0, y), (body, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)) + (255,))
    mask = Image.new('L', (body, body), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, body - 1, body - 1], r, fill=255)
    shadow = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle([off, off + 14, off + body, off + body + 14], r, fill=(0, 0, 0, 90))
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(18)))
    img.paste(grad, (off, off), mask)

    d = ImageDraw.Draw(img)
    white, ink = (255, 255, 255, 255), (45, 95, 139, 255)
    # Book: pages block, cover and spine.
    x0, y0, x1, y1 = 300, 250, 724, 774
    d.rounded_rectangle([x0 + 28, y0 + 34, x1 + 10, y1 + 20], 36, fill=(214, 228, 240, 255))  # page edges
    d.rounded_rectangle([x0, y0, x1, y1], 40, fill=white)                                    # cover
    d.rounded_rectangle([x0, y0, x0 + 62, y1], 30, fill=(205, 222, 238, 255))                # spine
    # "A -> á": source letter, arrow, translated letter.
    try:
        from PIL import ImageFont
        font = ImageFont.truetype('/System/Library/Fonts/Supplemental/Georgia Bold.ttf', 170)
    except Exception:
        font = None
    if font:
        d.text((440, 410), 'A', font=font, fill=ink, anchor='mm')
        d.text((616, 640), 'á', font=font, fill=ink, anchor='mm')
    # Arrow from the source letter down to the translated one.
    amber = (245, 190, 60, 255)
    d.line([(462, 512), (540, 572)], fill=amber, width=22)
    d.polygon([(578, 602), (520, 596), (556, 548)], fill=amber)
    return img


def main():
    icon = draw()
    icon.save(HERE / 'icon.png')
    icon.save(HERE / 'icon.ico', sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    if sys.platform == 'darwin' and shutil.which('iconutil'):
        iconset = HERE / 'icon.iconset'
        iconset.mkdir(exist_ok=True)
        for size in (16, 32, 128, 256, 512):
            icon.resize((size, size), Image.LANCZOS).save(iconset / f'icon_{size}x{size}.png')
            icon.resize((size * 2, size * 2), Image.LANCZOS).save(iconset / f'icon_{size}x{size}@2x.png')
        subprocess.run(['iconutil', '-c', 'icns', str(iconset), '-o', str(HERE / 'icon.icns')], check=True)
        shutil.rmtree(iconset)
    print('Icons written to', HERE)


if __name__ == '__main__':
    main()
