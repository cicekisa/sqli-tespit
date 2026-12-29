"""Uygulamayı tek adımda kurar ve açar. Windows'ta BASLAT.bat dosyasına çift tıklamak yeterlidir."""
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

KOK = Path(__file__).resolve().parent
VENV = KOK / "venv"
PYTHON = VENV / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
GEREKENLER = KOK / "requirements-uygulama.txt"
ISARET = VENV / "kurulum_tamam.txt"          # kurulum bitince yazılır, yarım kalan kurulum tekrarlanır
ADRES = "http://127.0.0.1:8000"


def dur(mesaj):
    sys.exit(f"\n  HATA: {mesaj}\n")


def kur():
    if PYTHON.exists() and ISARET.exists() and ISARET.read_text() == GEREKENLER.read_text():
        return
    print("\n  İlk kurulum yapılıyor. İnternet gerekir, birkaç dakika sürebilir...\n", flush=True)
    if subprocess.run([sys.executable, "-m", "venv", "--clear", str(VENV)]).returncode:
        dur("Sanal ortam oluşturulamadı. Klasörü Masaüstü gibi yazılabilir bir yere taşıyın.")
    if subprocess.run([str(PYTHON), "-m", "pip", "install", "--disable-pip-version-check",
                       "-r", str(GEREKENLER)]).returncode:
        dur("Kütüphaneler kurulamadı. İnternet bağlantısını kontrol edip yeniden deneyin.")
    ISARET.write_text(GEREKENLER.read_text())


def hazir_olunca_ac():
    for _ in range(120):
        try:
            urllib.request.urlopen(ADRES, timeout=1)
            webbrowser.open(ADRES)
            return
        except OSError:
            time.sleep(0.5)


if __name__ == "__main__":
    if sys.version_info < (3, 12):
        dur(f"Python 3.12 veya üstü gerekir (sizdeki {sys.version.split()[0]}). https://www.python.org/downloads/")
    with socket.socket() as s:
        s.settimeout(1)
        if s.connect_ex(("127.0.0.1", 8000)) == 0:
            dur(f"8000 numaralı port kullanımda. Uygulama zaten açık olabilir: {ADRES}")
    kur()
    print(f"\n  Uygulama açılıyor: {ADRES}\n  Bu pencereyi kapatmayın. Durdurmak için Ctrl+C.\n", flush=True)
    threading.Thread(target=hazir_olunca_ac, daemon=True).start()
    try:
        sys.exit(subprocess.run([str(PYTHON), str(KOK / "backend" / "main.py")], cwd=KOK).returncode)
    except KeyboardInterrupt:
        pass
