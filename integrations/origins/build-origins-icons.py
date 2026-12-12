from pathlib import Path
from shutil import copyfile

from PIL import Image, ImageOps


stage = Path(__file__).resolve().parent
wordmark = Image.open(stage / "origins-wordmark.png").convert("RGBA")
wordmark = wordmark.crop(wordmark.getbbox())

icon = ImageOps.pad(wordmark, (256, 256), Image.Resampling.LANCZOS)
icon.save(stage / "Launcher.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])

copyfile(stage / "Launcher.ico", stage.parents[1] / "src" / "UserInterface" / "metin2.ico")

game_logo = ImageOps.pad(wordmark, (323, 104), Image.Resampling.LANCZOS)
for language in ("en", "tr"):
    game_logo.save(stage / "runtime" / "locale" / "locale" / language / "ui" / "logo.tga")
