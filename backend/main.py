"""SQL Injection tespit servisi.

Çalıştırma (proje ana klasöründen):  python backend/main.py
Deneme sayfası:                      http://127.0.0.1:8000/docs
"""
import json
import sqlite3
import sys
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import Literal

import joblib
import uvicorn
from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

BURASI = Path(__file__).resolve().parent
KOK = BURASI.parent
sys.path.insert(0, str(BURASI))
from kurallar import SIRA, coz, kesin_kural_var, supheli_unsurlar  # noqa: E402
from metin import normallestir  # noqa: E402

MODEL_DOSYASI = KOK / "models" / "en_iyi_model.joblib"
METRIK_DOSYASI = KOK / "models" / "metrikler.json"
VERITABANI = BURASI / "gecmis.db"
ESIK = 0.5

if not MODEL_DOSYASI.exists():
    sys.exit("Model bulunamadı. Önce notebooks/02_model_gelistirme.ipynb dosyasını çalıştırın.")
model = joblib.load(MODEL_DOSYASI)


# ---------- Veritabanı ----------
def baglan() -> sqlite3.Connection:
    b = sqlite3.connect(VERITABANI)
    b.row_factory = sqlite3.Row
    return b


with closing(baglan()) as b, b:
    b.execute("""CREATE TABLE IF NOT EXISTS gecmis (
        id INTEGER PRIMARY KEY AUTOINCREMENT, zaman TEXT NOT NULL, metin TEXT NOT NULL,
        saldiri INTEGER NOT NULL, guven REAL NOT NULL, seviye TEXT NOT NULL,
        karar_kaynagi TEXT NOT NULL, unsurlar TEXT NOT NULL)""")


# ---------- Analiz ----------
def saldiri_olasiligi(cozulmus: str) -> float:
    return float(model.predict_proba([normallestir(cozulmus)])[0, 1])


def tehlike_seviyesi(saldiri: bool, olasilik: float, unsurlar: list[dict]) -> str:
    if not saldiri:
        return "güvenli"
    if unsurlar:
        return max((u["seviye"] for u in unsurlar), key=SIRA.get)
    return "orta" if olasilik >= 0.9 else "düşük"     # model şüpheli buldu, bilinen kalıp yok


def modelin_ipuclari(cozulmus: str, adet: int = 6) -> list[str]:
    """Modelin saldırı yönünde en çok ağırlık verdiği karakter parçaları (doğrusal modellerde)."""
    siniflandirici = model.named_steps["model"]
    if not hasattr(siniflandirici, "coef_"):
        return []
    tfidf = model.named_steps["tfidf"]
    satir = tfidf.transform([normallestir(cozulmus)]).tocoo()
    adlar = tfidf.get_feature_names_out()
    katki = sorted(((v * siniflandirici.coef_[0][i], adlar[i]) for i, v in zip(satir.col, satir.data)),
                   reverse=True)
    return [ad for puan, ad in katki if puan > 0 and len(ad.strip()) > 1][:adet]


# ---------- İstek ve cevap biçimleri ----------
class Girdi(BaseModel):
    metin: str = Field(min_length=1, max_length=5000, examples=["' or 1=1 --"])


class HizliSonuc(BaseModel):
    saldiri: bool
    olasilik: float
    seviye: str


class Unsur(BaseModel):
    ad: str
    parca: str
    seviye: str
    kesin: bool
    aciklama: str
    baslangic: int
    bitis: int


class Sonuc(BaseModel):
    id: int
    zaman: str
    metin: str
    cozulmus_metin: str
    saldiri: bool
    guven: float
    model_olasiligi: float
    seviye: str
    karar_kaynagi: Literal["model", "kural", "model ve kural"]
    aciklama: str
    unsurlar: list[Unsur]
    model_ipuclari: list[str]


app = FastAPI(title="SQL Injection Tespit Servisi", version="1.0")


def bos_degil(metin: str) -> None:
    if not metin.strip():
        raise HTTPException(422, "Lütfen analiz edilecek bir metin yazın.")


@app.post("/api/analiz", response_model=Sonuc, summary="Tam analiz yapar ve geçmişe kaydeder")
def analiz(girdi: Girdi):
    bos_degil(girdi.metin)
    cozulmus = coz(girdi.metin)
    olasilik = saldiri_olasiligi(cozulmus)
    unsurlar = supheli_unsurlar(cozulmus)
    model_diyor, kural_diyor = olasilik >= ESIK, any(u["kesin"] for u in unsurlar)
    saldiri = model_diyor or kural_diyor
    seviye = tehlike_seviyesi(saldiri, olasilik, unsurlar)
    guven = olasilik if model_diyor else 1 - olasilik

    if model_diyor and kural_diyor:
        kaynak, aciklama = "model ve kural", "Model saldırı olarak değerlendirdi, bilinen bir saldırı kalıbı da bulundu."
    elif kural_diyor:
        # Model saldırı demedi; güven olarak modelin saldırıya verdiği (düşük) olasılık gösterilir.
        kaynak, guven = "kural", olasilik
        aciklama = "Model emin olamadı ama bilinen bir saldırı kalıbı bulunduğu için saldırı sayıldı."
    elif model_diyor:
        kaynak = "model"
        aciklama = ("Model saldırı olarak değerlendirdi." if unsurlar else
                    "Model şüpheli buldu ama bilinen bir saldırı kalıbı yok. Yanlış alarm olabilir.")
    else:
        kaynak = "model"
        aciklama = ("Saldırı sayılmadı, ama dikkat edilmesi gereken unsurlar var." if unsurlar else
                    "Saldırı belirtisi bulunmadı.")

    zaman = datetime.now().isoformat(timespec="seconds")
    with closing(baglan()) as b, b:
        # Değerler ? ile ayrı gönderilir; bu servisin kendisi SQL Injection'a karşı böyle korunur.
        kimlik = b.execute(
            "INSERT INTO gecmis (zaman, metin, saldiri, guven, seviye, karar_kaynagi, unsurlar) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (zaman, girdi.metin, int(saldiri), guven, seviye, kaynak,
             json.dumps([u["ad"] for u in unsurlar], ensure_ascii=False))).lastrowid
    return {"id": kimlik, "zaman": zaman, "metin": girdi.metin, "cozulmus_metin": cozulmus,
            "saldiri": saldiri, "guven": round(guven, 4), "model_olasiligi": round(olasilik, 4),
            "seviye": seviye, "karar_kaynagi": kaynak, "aciklama": aciklama, "unsurlar": unsurlar,
            "model_ipuclari": modelin_ipuclari(cozulmus) if saldiri else []}


@app.post("/api/hizli-kontrol", response_model=HizliSonuc,
          summary="Yazarken anlık kontrol: hafif, geçmişe kaydetmez")
def hizli_kontrol(girdi: Girdi):
    if not girdi.metin.strip():
        return {"saldiri": False, "olasilik": 0.0, "seviye": "güvenli"}
    cozulmus = coz(girdi.metin)
    olasilik = saldiri_olasiligi(cozulmus)
    saldiri = olasilik >= ESIK or kesin_kural_var(cozulmus)
    unsurlar = supheli_unsurlar(cozulmus) if saldiri else []
    return {"saldiri": saldiri, "olasilik": round(olasilik, 4),
            "seviye": tehlike_seviyesi(saldiri, olasilik, unsurlar)}


@app.get("/api/gecmis", summary="Geçmiş analizleri listeler, arar ve filtreler")
def gecmis_listele(ara: str = Query("", max_length=200),
                   sonuc: Literal["hepsi", "saldiri", "normal"] = "hepsi"):
    with closing(baglan()) as b:
        satirlar = [dict(s) for s in b.execute("SELECT * FROM gecmis ORDER BY id DESC")]
    toplam, saldiri_sayisi = len(satirlar), sum(s["saldiri"] for s in satirlar)
    if sonuc != "hepsi":
        satirlar = [s for s in satirlar if bool(s["saldiri"]) == (sonuc == "saldiri")]
    if ara.strip():
        aranan = ara.strip().casefold()
        satirlar = [s for s in satirlar if aranan in s["metin"].casefold()]
    for s in satirlar:
        s["saldiri"] = bool(s["saldiri"])
        s["unsurlar"] = json.loads(s["unsurlar"])
    return {"toplam": toplam, "saldiri": saldiri_sayisi, "normal": toplam - saldiri_sayisi,
            "kayitlar": satirlar}


@app.delete("/api/gecmis", summary="Geçmişi tamamen temizler")
def gecmis_temizle():
    with closing(baglan()) as b, b:
        silinen = b.execute("DELETE FROM gecmis").rowcount
    return {"silinen": silinen}


@app.get("/api/metrikler", summary="Karşılaştırılan tüm modellerin performansı")
def metrikler():
    if not METRIK_DOSYASI.exists():
        raise HTTPException(404, "metrikler.json bulunamadı. Model notebook'unu çalıştırın.")
    return json.loads(METRIK_DOSYASI.read_text(encoding="utf-8"))


# Web arayüzü hazır olunca aynı adresten açılır: http://127.0.0.1:8000
if (KOK / "frontend" / "index.html").exists():
    app.mount("/", StaticFiles(directory=KOK / "frontend", html=True), name="arayuz")

if __name__ == "__main__":
    print("\n  Deneme sayfası: http://127.0.0.1:8000/docs\n  Durdurmak için: Ctrl+C\n")
    uvicorn.run(app, host="127.0.0.1", port=8000)
