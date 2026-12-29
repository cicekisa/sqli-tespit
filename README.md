# Makine Öğrenmesiyle SQL Injection Tespiti

Bir metnin SQL Injection içerip içermediğini tespit eden web uygulaması. Kullanıcı yazarken anlık uyarı verir; tam analizde sonucu, modelin güvenini, tehlike seviyesini ve metindeki şüpheli yerleri gösterir.

**Hazırlayan:** İsa Çiçek (Proje 8)

## Hızlı başlangıç (Windows)

1. Bilgisayarda [Python](https://www.python.org/downloads/) 3.12 veya üstü kurulu olmalı. Kurarken **Add python.exe to PATH** kutusunu işaretleyin.
2. Projeyi zip olarak indirdiyseniz önce zip'e sağ tıklayıp **Tümünü ayıkla** deyin. Zip'in içinden açılırsa çalışmaz.
3. Proje klasöründeki **`BASLAT.bat`** dosyasına çift tıklayın.

İlk açılışta gereken kütüphaneler internetten kurulur, birkaç dakika sürebilir. Uygulama hazır olunca tarayıcıda <http://127.0.0.1:8000> kendiliğinden açılır. Windows güvenlik uyarısı verirse aşağıdaki komutları kullanabilirsiniz.

## Komutlarla kurulum

Python 3.13 ile geliştirildi. Aşağıdaki yol, notebook'lar için gereken kütüphaneleri de kurar. Eğitilmiş model repoda hazır geldiği için uygulamayı açmadan önce notebook çalıştırmak gerekmez.

**Windows (PowerShell):**

```powershell
git clone https://github.com/cicekisa/sqli-tespit.git
cd sqli-tespit
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe backend\main.py
```

**macOS / Linux:**

```bash
git clone https://github.com/cicekisa/sqli-tespit.git
cd sqli-tespit
python3 -m venv venv
./venv/bin/python -m pip install -r requirements.txt
./venv/bin/python backend/main.py
```

Ardından tarayıcıda <http://127.0.0.1:8000> adresini açın. Durdurmak için `Ctrl+C`.

## Ekranlar

| Ekran | İçerik |
|---|---|
| Analiz | Metin girişi, yazarken anlık kontrol, tehlikede renk değişimi, titreme ve alarm ikonu |
| Sonuç | Saldırı var/yok, modelin güveni, tehlike seviyesi, işaretlenmiş şüpheli yerler |
| Modeller | Üç modelin tablosu ve grafikleri, seçilen model ve nedeni |
| Geçmiş | Önceki analizler, arama, sonuç türüne göre filtre, tamamen temizleme |

## Nasıl çalışır?

1. **Standartlaştırma:** URL kodları çözülür, harfler küçültülür, fazla boşluklar ve araya konan yorumlar kaldırılır.
2. **Model:** Metin 1-4 karakterlik parçalara ayrılıp TF-IDF ile sayıya çevrilir. Logistic Regression saldırı olasılığını hesaplar.
3. **Kural katmanı:** `DROP TABLE`, `UNION SELECT`, `1=1` gibi bilinen kalıplar aranır. Hem şüpheli yerleri açıklar hem de modelin kaçırabildiği açık saldırıları yakalar.

## Model sonuçları

Test verisi 6.161 kayıttır. Yalnızca sayıları farklı olan benzer kayıtlar eğitim ve test arasında bölünmemiştir. Sonuçlar kural katmanı olmadan, yalnızca modellere aittir.

| Model | Accuracy | Precision | Recall | F1 | Kaçan saldırı | Yanlış alarm |
|---|---|---|---|---|---|---|
| **Logistic Regression** | 0,996 | 1,000 | 0,988 | 0,994 | 26 | 0 |
| Random Forest | 0,994 | 0,996 | 0,988 | 0,992 | 26 | 10 |
| Naive Bayes | 0,831 | 0,688 | 0,986 | 0,811 | 31 | 1.010 |

Logistic Regression, çapraz doğrulamada Random Forest ile pratikte eşit başarı gösterdiği ve daha hızlı olduğu için seçildi.

## API

| Uç nokta | Görev |
|---|---|
| `POST /api/analiz` | Tam analiz yapar, geçmişe kaydeder |
| `POST /api/hizli-kontrol` | Yazarken anlık kontrol, kayıt tutmaz |
| `GET /api/gecmis?ara=&sonuc=` | Geçmişi listeler, arar, filtreler (`hepsi`, `saldiri`, `normal`) |
| `DELETE /api/gecmis` | Geçmişi temizler |
| `GET /api/metrikler` | Bütün modellerin performans ölçütleri |

Deneme sayfası: <http://127.0.0.1:8000/docs>

## Klasörler

```
data/        ham ve temizlenmiş veri seti
notebooks/   01_veri_analizi, 02_model_gelistirme
models/      seçilen model ve metrikler
backend/     FastAPI servisi, kural katmanı, metin standartlaştırma
frontend/    HTML, CSS ve JavaScript arayüzü
rapor/       grafikler ve proje raporu
```

Analizi ve eğitimi baştan yapmak için notebook'ları sırayla çalıştırın:

```powershell
.\venv\Scripts\python.exe -m notebook notebooks
```

## Karşılaşılan sorunlar ve çözümler

| Sorun | İlk yaklaşım | Yerine kullanılan |
|---|---|---|
| Saldırıların %94,8'inde yapay çift boşluk vardı, model bunu ezberleyebilirdi | Ham metin | `normallestir` ile standart hale getirilmiş metin |
| Benzer kayıtlar eğitim ve teste dağılabilirdi | Rastgele ayrım | Şablona göre gruplu ayrım (`StratifiedGroupKFold`) |
| Naive Bayes düz sayılara yanlış alarm verdi (1.010 hata) | En hızlı model | Logistic Regression |
| Model `DROP TABLE` saldırısını kaçırdı | Yalnız model | Model ve kural katmanı birlikte |
| Kurallar zararsız `UNION` sorgularına takıldı (50 yanlış alarm) | Her metinde kesin kural | Eksiksiz SQL sorgularında kararı modele bırakan kural |
| `BASLAT.bat` zip'in içinden açılınca kapanıyordu | Uyarısız başlatma | Ne yapılacağını söyleyen uyarı |

Ayrıntılar proje raporunun 8. bölümündedir.

## Sınırlılıklar

- `x > 5 or y < 3` gibi masum ifadelerde yanlış alarm verebilir.
- Veri setinde Türkçe metin azdır ve bazı etiketler tartışmalıdır.
- Bu bir tespit aracıdır. Gerçek uygulamalarda asıl koruma parametreli sorgulardır.

## Veri seti

Sajid576. *SQL Injection Dataset* [Veri seti]. Kaggle. <https://www.kaggle.com/datasets/sajid576/sql-injection-dataset>
