from pathlib import Path
import os

from PIL import Image, ImageDraw, ImageFont


stage = Path(__file__).resolve().parent
font_file = Path(os.environ["WINDIR"]) / "Fonts/georgiab.ttf"
gold = "#E8CA84"
shadow = "#3E240F"

icon = Image.new("RGBA", (256, 256))
draw = ImageDraw.Draw(icon)
draw.polygon([(128, 7), (235, 56), (235, 141), (208, 202), (128, 249),
              (48, 202), (21, 141), (21, 56)], fill="#211810", outline="#D4A95F", width=12)
draw.line([(39, 65), (128, 24), (217, 65)], fill="#F2D594", width=4)
draw.text((127, 122), "M2", font=ImageFont.truetype(str(font_file), 93),
          anchor="mm", fill=gold, stroke_width=3, stroke_fill=shadow)
draw.line([(83, 172), (173, 172)], fill="#AA743A", width=5)
icon.save(stage / "Origins.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])

logo = Image.new("RGBA", (646, 208))
logo.paste(icon.resize((176, 176), Image.Resampling.LANCZOS), (10, 16))
draw = ImageDraw.Draw(logo)
draw.text((192, 91), "METIN2 ORIGINS", anchor="lm", font=ImageFont.truetype(str(font_file), 44),
          fill=gold, stroke_width=3, stroke_fill=shadow)
draw.text((195, 147), "GOLDEN AGE  /  2009", anchor="lm", font=ImageFont.truetype(str(font_file), 27),
          fill="#F6E1AD", stroke_width=2, stroke_fill=shadow)
logo.resize((323, 104), Image.Resampling.LANCZOS).save(stage / "origins-logo.tga")
