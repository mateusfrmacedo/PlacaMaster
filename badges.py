from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageTk


@lru_cache(maxsize=2)
def template(modern):
    file = "placa-mercosul.png" if modern else "placa-antiga.png"
    return (
        Image.open(Path(__file__).with_name(file))
        .convert("RGBA")
        .resize((600, 200), Image.Resampling.LANCZOS)
    )


@lru_cache(maxsize=256)
def badge(plate):
    modern = plate[4].isalpha()
    image = template(modern).copy()
    text = plate if modern else plate[:3] + "-" + plate[3:]
    try:
        font = ImageFont.truetype("arialbd.ttf", 130)
    except OSError:
        try:
            font = ImageFont.truetype("Arial Bold.ttf", 130)
        except OSError:
            font = ImageFont.load_default(size=130)
    mask = Image.new("L", (1000, 200))
    ImageDraw.Draw(mask).text((0, 0), text, font=font, fill=255)
    mask = mask.crop(mask.getbbox()).resize((496 if modern else 540, 108))
    image.paste((8, 11, 15, 255), (62 if modern else 30, 70), mask)
    return ImageTk.PhotoImage(image.resize((120, 40), Image.Resampling.LANCZOS))
