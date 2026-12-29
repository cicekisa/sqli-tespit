"""Metni modele vermeden önce standart hale getirir.

Eğitimde de (notebook) kullanımda da (arka uç) aynı fonksiyon çağrılır;
böylece model her iki yerde de metni aynı biçimde görür.
"""
import re
from urllib.parse import unquote


def normallestir(metin: str) -> str:
    metin = unquote(str(metin))                         # %27 -> '
    metin = metin.lower()                               # UNION -> union
    metin = re.sub(r"/\*!\d*(.*?)\*/", r" \1 ", metin)   # /*!50000union*/ -> union (MySQL bunu çalıştırır)
    metin = re.sub(r"/\*.*?\*/", " ", metin)            # union/**/select -> union select
    metin = re.sub(r"\s+", " ", metin).strip()          # fazla boşluklar
    metin = re.sub(r"\s*([=()<>,;|+*\"'#-])\s*", r"\1", metin)  # 1 = 1 -> 1=1
    return metin
