"""Use the Simplified Chinese face of the system CJK collection for Pillow."""
from functools import lru_cache
from pathlib import Path
import subprocess
from PIL import ImageFont


@lru_cache(2)
def face(bold=False):
    weight = "Bold" if bold else "Regular"
    try:
        result = subprocess.run(
            ["fc-match", "-f", "%{file}\n%{index}", f"Noto Sans CJK SC:lang=zh-cn:style={weight}"],
            capture_output=True, text=True, check=True, timeout=4)
        path, index = result.stdout.splitlines()
        if Path(path).is_file():
            return path, int(index)
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    path = Path("/usr/share/fonts/opentype/noto") / f"NotoSansCJK-{weight}.ttc"
    if path.is_file():
        return str(path), 2
    raise RuntimeError("未找到中文字体，请安装 fontconfig 和 fonts-noto-cjk")


@lru_cache(48)
def font(size, bold=False):
    path, index = face(bold)
    return ImageFont.truetype(path, size, index=index)
