"""C++ çekirdeğini derler: python -m skysearcher.build

Linux ve macOS'ta sistemdeki g++ veya clang++ kullanılır. Windows'ta derleyici pip ile gelir:
pip install ziglang
"""
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .native import LIBRARY, SOURCE, fingerprint

# -march=native: bu bilgisayarın işlemcisindeki bütün vektör komutlarını kullan.
# -ffast-math : toplama sırasını değiştirme izni. Vektör toplamaları bunu gerektirir.
FLAGS = ["-std=c++17", "-O3", "-march=native", "-ffast-math", "-shared"]


def compiler():
    if os.environ.get("CXX"):
        return [os.environ["CXX"]]
    # Windows'ta g++ kullanılmaz: 32 baytlık vektörleri yığında yanlış hizalayan bilinen bir hatası var.
    if sys.platform != "win32":
        for name in ("g++", "clang++"):
            if shutil.which(name):
                return [name]
    if importlib.util.find_spec("ziglang"):
        return [sys.executable, "-m", "ziglang", "c++"]
    raise SystemExit("C++ derleyicisi bulunamadı. Şunu çalıştırıp yeniden dene: pip install ziglang")


def build(output=LIBRARY):
    position = [] if sys.platform == "win32" else ["-fPIC", "-fvisibility=hidden"]
    sources = sorted(str(path) for path in SOURCE.glob("*.cpp"))
    note = fingerprint()
    command = [*compiler(), *FLAGS, *position, *sources, "-o", output.name]
    with tempfile.TemporaryDirectory() as folder:  # derleyicinin yan dosyaları klasörde kalmasın
        subprocess.run(command, cwd=folder, check=True)
        shutil.copyfile(Path(folder) / output.name, output)
    output.with_suffix(".sha256").write_text(note)
    return output


if __name__ == "__main__":
    print("Derleniyor, ilk seferinde bir iki dakika sürebilir...")
    print(f"Derlendi: {build()}")
