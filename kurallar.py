"""Kural katmanı: bilinen SQL Injection kalıplarını arar.

İki görevi var:
1. Sorgudaki hangi unsurların şüpheli olduğunu kullanıcıya göstermek.
2. Modelin kaçırabildiği açık saldırıları (örneğin DROP TABLE) yakalamak.

"kesin" kurallar tek başına saldırı kararı verdirir. Diğerleri yalnızca ipucudur.
Metin baştan sona normal bir SQL sorgusuysa (SELECT ... UNION SELECT ... gibi),
"yalniz_parcada" kurallar kesin sayılmaz; o durumda kararı model verir.

Neden böyle? İlk sürümde bu ayrım yoktu ve test verisinde 50 yanlış alarm çıkıyordu.
Bunlara zararsız UNION sorguları yol açıyordu; ayrım eklenince yanlış alarm 1'e indi.
"""
import re
from dataclasses import dataclass
from urllib.parse import unquote

SIRA = {"güvenli": 0, "düşük": 1, "orta": 2, "yüksek": 3, "kritik": 4}

# SQL kelimeleri arasındaki boşluk: boşluk, + veya araya sokulmuş /* yorum */
_B = r"(?:[\s+]|/\*[^*]{0,100}\*/)+"


@dataclass(frozen=True)
class Kural:
    ad: str
    kalip: re.Pattern
    seviye: str
    kesin: bool
    aciklama: str
    yalniz_parcada: bool = False


def _k(ad, kalip, seviye, kesin, aciklama, yalniz_parcada=False):
    return Kural(ad, re.compile(kalip, re.IGNORECASE), seviye, kesin, aciklama, yalniz_parcada)


_TAM_SORGU = re.compile(r"\s*(?:select|with|insert|update|delete|create|alter)\b", re.IGNORECASE)


KURALLAR = [
    _k("İkinci komut ekleme",
       r";\s*(?:drop|delete|truncate|update|insert|alter|create|exec|execute|shutdown)\b",
       "kritik", True, "Noktalı virgülden sonra yeni bir SQL komutu çalıştırmaya çalışıyor.", yalniz_parcada=True),
    _k("Tablo veya veritabanı silme",
       rf"\b(?:drop|truncate){_B}(?:table|database|schema)\b",
       "kritik", True, "Veritabanındaki verileri tamamen silebilir."),
    _k("Sunucuda dosya veya komut erişimi",
       rf"\bxp_cmdshell\b|\binto{_B}(?:out|dump)file\b|\bload_file\s*\(",
       "kritik", True, "Veritabanından çıkıp sunucunun kendisine erişmeye çalışıyor."),
    _k("UNION ile veri çekme",
       rf"\bunion{_B}(?:(?:all|distinct){_B})?\(?\s*select\b",
       "yüksek", True, "Asıl sorguya ikinci bir sorgu ekleyip başka tablolardan veri çekiyor.", yalniz_parcada=True),
    _k("Bekletme saldırısı",
       rf"(?<![.\w])(?:sleep|pg_sleep|benchmark)\s*\(|\bwaitfor{_B}delay\b|\bdbms_pipe\.receive_message\b",
       "yüksek", True, "Sunucuyu bekleterek cevap süresinden bilgi sızdırıyor."),
    _k("Her zaman doğru koşul",
       r"(?:\bor\b|\band\b|\|\||&&)[\s('\"+]*(\w+)['\"]?\s*(?:=|\blike\b)\s*['\"]?\1\b",
       "yüksek", True, "1=1 gibi hep doğru olan bir koşulla kontrolü (örneğin şifreyi) atlatıyor."),
    _k("Gizlenmiş MySQL komutu",
       r"/\*!", "yüksek", True, "Komutu yorum gibi göstererek filtrelerden kaçırmaya çalışıyor."),
    _k("Sistem tablolarına erişim",
       r"\b(?:information_schema|sysobjects|sqlite_master|pg_catalog|all_tables|mysql\.user)\b",
       "yüksek", False, "Veritabanının yapısını (tablo ve sütun adlarını) öğrenmeye çalışıyor."),
    _k("Tırnakla sorgudan kaçış",
       r"['\"]\s*\)*\s*(?:\bor\b|\band\b|\bunion\b|\bhaving\b|\border\s+by\b|\|\||;)",
       "orta", False, "Tırnağı kapatıp ardından kendi SQL kodunu ekliyor."),
    _k("Yorum ile sorguyu kesme",
       r"(?<!-)--(?!-)\s*(?:$|['\"])|['\")]\s*(?:--|#|/\*)|\s#\s*$",
       "orta", False, "Sorgunun geri kalanını yorum satırına çevirip devre dışı bırakıyor."),
    _k("SQL fonksiyonu",
       r"\b(?:char|chr|concat|extractvalue|updatexml|ascii|substring|version)\s*\(",
       "orta", False, "Metin gizlemek veya veriyi parça parça okumak için kullanılabilir."),
    _k("Hex ile gizlenmiş metin",
       r"\b0x[0-9a-f]{4,}", "orta", False, "Metni sayısal koda çevirerek filtrelerden kaçırıyor olabilir."),
]


def coz(metin: str) -> str:
    """URL kodlamasını açar (%27 -> '). Çift kodlamaya karşı en fazla 3 kez dener."""
    for _ in range(3):
        yeni = unquote(metin)
        if yeni == metin:
            break
        metin = yeni
    return metin


def _kesin_mi(k: Kural, tam_sorgu: bool) -> bool:
    return k.kesin and not (k.yalniz_parcada and tam_sorgu)


def supheli_unsurlar(cozulmus: str) -> list[dict]:
    bulunan = []
    tam_sorgu = bool(_TAM_SORGU.match(cozulmus))
    for k in KURALLAR:
        m = k.kalip.search(cozulmus)
        if m:
            bulunan.append({"ad": k.ad, "parca": m.group(0).strip(), "seviye": k.seviye,
                            "kesin": _kesin_mi(k, tam_sorgu), "aciklama": k.aciklama,
                            "baslangic": m.start(), "bitis": m.end()})
    return sorted(bulunan, key=lambda u: -SIRA[u["seviye"]])


def kesin_kural_var(cozulmus: str) -> bool:
    tam_sorgu = bool(_TAM_SORGU.match(cozulmus))
    return any(_kesin_mi(k, tam_sorgu) and k.kalip.search(cozulmus) for k in KURALLAR)
