#!/usr/bin/env python3
"""Create per-user Linux menu and desktop launchers for this project location."""
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parent
FILENAME = "touch-what-matters.desktop"


def exec_arg(path):
    # Desktop Entry Exec is tokenized by the desktop, without a shell.
    value = str(path).replace("%","%%")
    value = "".join("\\" + ch if ch in '\\"$`' else ch for ch in value)
    return '"' + value.replace("\\","\\\\") + '"'


def main():
    desktop = Path.home()/"Desktop"
    if shutil.which("xdg-user-dir"):
        path = subprocess.check_output(["xdg-user-dir","DESKTOP"], text=True).strip()
        if path:
            desktop = Path(path)
    menu = Path(os.environ.get("XDG_DATA_HOME") or (Path.home()/".local/share"))/"applications"
    icon = str(ROOT/"software"/"tactile.svg").replace("\\","\\\\")
    entry = f"""[Desktop Entry]
Version=1.0
Type=Application
Name=触觉实验台
Name[zh_CN]=触觉实验台
Comment=Touch What Matters · 触觉采集、回放与三循环联动
Keywords=Tactile;Touch;UR;触觉;采集;回放;
Exec=/bin/bash {exec_arg(ROOT/'launch-desktop.sh')}
Icon={icon}
Terminal=false
StartupNotify=false
Categories=Science;Engineering;
X-Touch-What-Matters=true
"""
    player_icon = str(ROOT/"software"/"player.svg").replace("\\","\\\\")
    player = f"""[Desktop Entry]
Version=1.0
Type=Application
Name=实验播放器
Comment=播放 MP4 并追记触觉实验说明
Keywords=Tactile;MP4;录像;实验说明;回放;
Exec=/bin/bash {exec_arg(ROOT/'launch-desktop.sh')} player %f
Icon={player_icon}
Terminal=false
StartupNotify=false
Categories=AudioVideo;Video;Player;
MimeType=video/mp4;
X-Touch-What-Matters=true
"""
    folders = [menu] if desktop == Path.home() else [menu,desktop]
    entries = [(folder/name,content) for folder in folders for name,content in
               ((FILENAME,entry),("touch-what-matters-player.desktop",player))]
    for target,_ in entries:
        if target.is_symlink() or (target.exists() and "X-Touch-What-Matters=true" not in target.read_text()):
            raise SystemExit(f"已有同名快捷方式，未覆盖 {target}")
    for target,content in entries:
        target.parent.mkdir(parents=True,exist_ok=True)
        if not target.is_file() or target.read_text(encoding="utf8") != content:
            target.write_text(content,encoding="utf8")
        target.chmod(0o755)
        if shutil.which("desktop-file-validate"):
            subprocess.run(["desktop-file-validate",str(target)],check=True)
        if target.parent == desktop:
            if not shutil.which("gio") or subprocess.run([
                    "gio","set",str(target),"metadata::trusted","true"]).returncode:
                print("如桌面要求确认，请右键快捷方式并选择“允许启动”。")
        print(target)
    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database",str(menu)],check=False)
    if desktop == Path.home():
        print("系统已禁用桌面目录，请在应用菜单中搜索“触觉实验台”。")


if __name__ == "__main__":
    main()
