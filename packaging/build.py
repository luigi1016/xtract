"""Builds the double-clickable app into dist/: xtract.app on Mac, xtract.exe on Windows.

    uv run python packaging/build.py
"""
import sys
from pathlib import Path

import PyInstaller.__main__

ROOT = Path(__file__).parent.parent
CLIENTS = ROOT / "test_data" / "clients"

# files the app reads at run time: source -> folder inside the app
data = {
    ROOT / "src" / "xtract" / "web": "xtract/web",
    ROOT / "src" / "xtract" / "defaults": "xtract/defaults",
    # the sample packets and their answer keys, for the samples list and practice mode
    CLIENTS / "client_001" / "packet.pdf": "samples/client_001",
    CLIENTS / "client_001" / "answer_key.json": "samples/client_001",
    CLIENTS / "client_002" / "packet.pdf": "samples/client_002",
    CLIENTS / "client_002" / "packet_heavy.pdf": "samples/client_002",
    CLIENTS / "client_002" / "answer_key.json": "samples/client_002",
}

args = [str(ROOT / "packaging" / "xtract_app.py"), "--name", "xtract", "--windowed", "--noconfirm", "--clean",
        "--paths", str(ROOT / "src"), "--distpath", str(ROOT / "dist"), "--workpath", str(ROOT / "build"),
        "--specpath", str(ROOT / "build")]
for source, folder in data.items():
    args += ["--add-data", f"{source}:{folder}"]
if sys.platform == "win32":
    args.append("--onefile")  # a single xtract.exe; on Mac the .app is already one thing to double-click

PyInstaller.__main__.run(args)
