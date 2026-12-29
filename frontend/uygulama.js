"use strict";
const $ = (secici) => document.querySelector(secici);
const SEVIYELER = ["güvenli", "düşük", "orta", "yüksek", "kritik"];
const ORNEKLER = [
  ["Sıradan isim", "ahmet"], ["Tırnaklı isim", "O'Brien"], ["Şifre atlatma", "' or 1=1 --"],
  ["Veri çekme", "1 UNION SELECT username, password FROM users"],
  ["Tablo silme", "'; DROP TABLE students;--"], ["Gizlenmiş saldırı", "%27%20OR%201%3D1--"],
];
let sonSonuc = null;

/* ---------- Yardımcılar ---------- */
// Kullanıcı metni sayfaya her zaman düz yazı olarak eklenir, HTML olarak asla.
// Böylece geçmişteki <script> gibi bir metin çalışamaz.
function el(etiket, ozellik = {}, ...cocuklar) {
  const e = document.createElement(etiket);
  for (const [ad, deger] of Object.entries(ozellik)) {
    if (deger === null || deger === undefined || deger === false) continue;
    if (ad.startsWith("on")) e.addEventListener(ad.slice(2), deger);
    else e.setAttribute(ad, deger === true ? "" : deger);
  }
  e.append(...cocuklar.filter((c) => c !== null && c !== undefined));
  return e;
}
const yuzde = (x) => "%" + (Math.floor(x * 1000 + 1e-9) / 10).toLocaleString("tr-TR");
const sayi = (x, basamak = 0) => x.toLocaleString("tr-TR", { minimumFractionDigits: basamak, maximumFractionDigits: basamak });

async function istek(yol, secenek = {}) {
  let cevap;
  try {
    cevap = await fetch(yol, secenek);
  } catch (hata) {
    if (hata.name === "AbortError") throw hata;
    baglantiMesaji("Arka uca ulaşılamıyor. PowerShell'de backend\\main.py çalışıyor mu? Çalıştırıp yeniden deneyin.");
    throw hata;
  }
  if (!cevap.ok) {
    baglantiMesaji(`Arka uç isteği kabul etmedi (kod ${cevap.status}). PowerShell penceresindeki mesaja bakın.`);
    throw new Error(cevap.status);
  }
  baglantiMesaji("");
  return cevap.json();
}
const gonder = (yol, metin, sinyal) => istek(yol, {
  method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ metin }), signal: sinyal,
});
function baglantiMesaji(m) { $("#baglanti").textContent = m; $("#baglanti").hidden = !m; }

/* ---------- Tema ---------- */
function temaYaz() {
  $("#tema").textContent = document.documentElement.dataset.tema === "koyu" ? "Açık tema" : "Koyu tema";
}
$("#tema").addEventListener("click", () => {
  const yeni = document.documentElement.dataset.tema === "koyu" ? "acik" : "koyu";
  document.documentElement.dataset.tema = yeni;
  try { localStorage.setItem("tema", yeni); } catch (e) { /* kaydedilemezse yalnızca bu sayfada geçerli */ }
  temaYaz();
});

/* ---------- Ekranlar arası geçiş ---------- */
const EKRANLAR = { analiz: null, sonuc: sonucCiz, modeller: modelleriGetir, gecmis: gecmisiGetir };
function ekranGoster(odakla) {
  const ad = location.hash.slice(1) in EKRANLAR ? location.hash.slice(1) : "analiz";
  for (const e of Object.keys(EKRANLAR)) $("#ekran-" + e).hidden = e !== ad;
  document.querySelectorAll("nav a").forEach((a) =>
    a.getAttribute("href") === "#" + ad ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  EKRANLAR[ad]?.();
  scrollTo(0, 0);
  if (odakla) $(`#ekran-${ad} h1`)?.focus({ preventScroll: true });
}
addEventListener("hashchange", () => ekranGoster(true));

/* ---------- 4.1 Girdi Analiz ---------- */
const kutu = $("#kutu"), metin = $("#metin");
let zamanlayici, iptal, oncekiSaldiri = false;

function canliSorgu() {
  $("#canli").replaceChildren(
    el("span", { class: "site" }, "SELECT * FROM kullanicilar WHERE ad = '"),
    el("span", { class: "girdi" }, metin.value || " "),
    el("span", { class: "site" }, "'"));
}
function durumYaz(seviye, saldiri, yazi) {
  kutu.dataset.seviye = seviye;
  kutu.classList.toggle("saldiri", saldiri);
  $("#alarm").toggleAttribute("hidden", !saldiri);
  $("#durum").textContent = yazi;
  if (saldiri && !oncekiSaldiri) {            // yalnızca güvenliden tehlikeye geçerken titrer
    kutu.classList.remove("titre"); void kutu.offsetWidth; kutu.classList.add("titre");
    navigator.vibrate?.(120);
  }
  oncekiSaldiri = saldiri;
}
function metinDegisti() {
  canliSorgu();
  clearTimeout(zamanlayici); iptal?.abort();
  const bos = !metin.value.trim();
  $("#gonder").disabled = bos;
  if (bos) return durumYaz("", false, "Yazmaya başlayın.");
  zamanlayici = setTimeout(async () => {
    iptal = new AbortController();
    try {
      const s = await gonder("/api/hizli-kontrol", metin.value, iptal.signal);
      durumYaz(s.seviye, s.saldiri, s.saldiri ? `Dikkat: SQL Injection olabilir. Tehlike: ${s.seviye}` : "Şu an tehlikeli görünmüyor.");
    } catch (hata) {
      if (hata.name !== "AbortError") durumYaz("", false, "Anlık kontrol yapılamadı.");
    }
  }, 180);
}
metin.addEventListener("input", metinDegisti);
metin.addEventListener("keydown", (o) => {
  if (o.key === "Enter" && (o.ctrlKey || o.metaKey)) { o.preventDefault(); $("#form").requestSubmit(); }
});
$("#form").addEventListener("submit", async (o) => {
  o.preventDefault();
  if (!metin.value.trim()) return;
  const dugme = $("#gonder");
  dugme.disabled = true; dugme.textContent = "Analiz ediliyor";
  try {
    sonSonuc = await gonder("/api/analiz", metin.value);
    location.hash = "sonuc";
  } catch (hata) { /* mesaj zaten gösterildi */ } finally {
    dugme.disabled = false; dugme.textContent = "Tam analiz yap";
  }
});
function kutuyaKoy(m) { metin.value = m; metinDegisti(); location.hash = "analiz"; metin.focus(); }
$("#ornekler").append(...ORNEKLER.map(([ad, m]) => el("button", { type: "button", onclick: () => kutuyaKoy(m) }, ad)));

/* ---------- 4.2 Sonuç ---------- */
function isaretliMetin(s) {
  // Konumlar karakter sırasıdır; emoji gibi karakterler kaymasın diye metin karakterlere bölünür
  const harfler = Array.from(s.cozulmus_metin), derece = new Array(harfler.length).fill(0);
  for (const u of s.unsurlar)
    for (let i = u.baslangic; i < u.bitis; i++) derece[i] = Math.max(derece[i], SEVIYELER.indexOf(u.seviye));
  const parcalar = [];
  for (let i = 0; i < harfler.length;) {
    let j = i; while (j < harfler.length && derece[j] === derece[i]) j++;
    const yazi = harfler.slice(i, j).join("");
    parcalar.push(derece[i] ? el("mark", { "data-seviye": SEVIYELER[derece[i]] }, yazi) : yazi);
    i = j;
  }
  return parcalar;
}
function sonucCiz() {
  const yer = $("#ekran-sonuc"), s = sonSonuc;
  if (!s) {
    yer.replaceChildren(el("h1", { tabindex: "-1" }, "Henüz bir analiz yok"),
      el("p", {}, "Analiz ekranında bir metin yazıp “Tam analiz yap” düğmesine basın. Sonuç burada görünür."),
      el("button", { class: "dugme", type: "button", onclick: () => { location.hash = "analiz"; } }, "Metin yaz"));
    return;
  }
  const kuralKarari = s.karar_kaynagi === "kural";
  const guvenBaslik = kuralKarari ? "Modelin saldırı ihtimali" : "Modelin güveni";
  const guvenNot = kuralKarari ? "Model tek başına kaçıracaktı. Kararı bilinen saldırı kalıpları verdi."
    : s.saldiri ? "Modelin bu metnin saldırı olduğuna verdiği ihtimal." : "Modelin bu metnin normal olduğuna verdiği ihtimal.";
  yer.replaceChildren(...[
    el("div", { "data-seviye": s.seviye },
      el("h1", { class: "hukum", tabindex: "-1" }, s.saldiri ? "Saldırı bulundu" : "Saldırı bulunmadı"),
      el("p", {}, s.aciklama),
      el("div", { class: "ozet" },
        el("div", {}, el("h2", {}, guvenBaslik), el("p", { class: "buyuk" }, yuzde(s.guven)),
          el("div", { class: "cubuk", "aria-hidden": "true" }, el("i", { style: `width:${s.guven * 100}%` })),
          el("p", { class: "not" }, guvenNot)),
        el("div", {}, el("h2", {}, "Tehlike seviyesi"),
          el("ol", { class: "olcek" }, ...SEVIYELER.map((v) => el("li", { "data-seviye": v, "aria-current": v === s.seviye && "true" }, v)))))),
    el("h2", {}, s.unsurlar.length ? "Metindeki şüpheli yerler" : "İncelenen metin"),
    el("pre", { class: "sorgu" }, ...isaretliMetin(s)),
    s.cozulmus_metin !== s.metin ? el("p", { class: "not" }, "Metin URL koduyla gizlenmişti, burada çözülmüş hali gösteriliyor. Yazılan hali: ", el("span", { class: "mono" }, s.metin)) : null,
    s.unsurlar.length
      ? el("ul", { class: "unsurlar" }, ...s.unsurlar.map((u) => el("li", { "data-seviye": u.seviye },
          el("span", { class: "mono" }, u.parca),
          el("div", {}, el("strong", {}, u.ad), u.aciklama), el("span", { class: "etiket" }, u.seviye))))
      : el("p", { class: "not" }, "Bilinen bir saldırı kalıbına rastlanmadı."),
    s.model_ipuclari.length ? el("div", { class: "bolum parcalar" }, el("h2", {}, "Modeli en çok etkileyen karakterler"),
      el("p", {}, ...s.model_ipuclari.map((p) => el("code", {}, p)))) : null,
    el("div", { class: "eylem bolum" },
      el("button", { class: "dugme", type: "button", onclick: () => kutuyaKoy("") }, "Yeni metin yaz"),
      el("button", { class: "dugme-sade", type: "button", onclick: () => kutuyaKoy(s.metin) }, "Bu metni düzenle")),
  ].filter(Boolean));
}

/* ---------- 4.3 Modeller ---------- */
const OLCUTLER = [["accuracy", "Accuracy"], ["precision", "Precision"], ["recall", "Recall"], ["f1", "F1"]];
function cubukGrubu(baslik, modeller, renk, deger, enBuyuk, yaz) {
  return el("div", { class: "grup" }, el("b", {}, baslik), ...modeller.map((m) =>
    el("div", { class: "satir", style: `--r:${renk[m.ad]}`, title: `${m.ad}: ${yaz(deger(m))}` },
      el("div", {}, deger(m) > 0 ? el("i", { style: `width:${(deger(m) / enBuyuk) * 100}%` }) : null), el("span", {}, yaz(deger(m))))));
}
async function modelleriGetir() {
  const yer = $("#modeller");
  let v;
  try { v = await istek("/api/metrikler"); } catch (hata) { yer.replaceChildren(); return; }
  // Puanlar karışıklık matrisinden hesaplanır; dosyadaki 4 basamaklı değerler ikinci kez yuvarlanmaz
  for (const m of v.modeller) {
    const [[dn, yp], [yn, dp]] = m.karisiklik_matrisi;
    m.accuracy = (dp + dn) / (dp + dn + yp + yn); m.precision = dp / (dp + yp);
    m.recall = dp / (dp + yn); m.f1 = 2 * dp / (2 * dp + yp + yn);
  }
  // En iyi model başta ve ana renkte, diğerleri gri tonlarda
  const modeller = [...v.modeller].sort((a, b) => (b.ad === v.en_iyi_model) - (a.ad === v.en_iyi_model) || b.f1 - a.f1);
  const tonlar = ["var(--ana)", "var(--ikinci)", "var(--ucuncu)"], renk = {};
  modeller.forEach((m, i) => { renk[m.ad] = tonlar[i] ?? "var(--ucuncu)"; });
  const kacan = (m) => m.karisiklik_matrisi[1][0], alarm = (m) => m.karisiklik_matrisi[0][1];
  const lejant = () => el("ul", { class: "lejant" }, ...modeller.map((m) => el("li", {}, el("i", { style: `--r:${renk[m.ad]}` }), m.ad)));
  yer.replaceChildren(
    el("p", { class: "giris" }, `Modeller ${sayi(v.egitim_kaydi)} kayıtla eğitildi, hiç görmedikleri ${sayi(v.test_kaydi)} kayıtla sınandı.`),
    el("div", { class: "secim" }, el("h2", {}, `Seçilen model: ${v.en_iyi_model}`), el("p", {}, v.secilme_nedeni)),
    el("div", { class: "tablo" }, el("table", {},
      el("thead", {}, el("tr", {}, el("th", { scope: "col" }, "Model"),
        ...[...OLCUTLER.map((o) => o[1]), "Kaçan saldırı", "Yanlış alarm", "Sorgu süresi"].map((b) => el("th", { class: "sayi", scope: "col" }, b)))),
      el("tbody", {}, ...modeller.map((m) => el("tr", { class: m.ad === v.en_iyi_model && "en-iyi" },
        el("th", { scope: "row" }, m.ad), ...OLCUTLER.map(([k]) => el("td", { class: "sayi" }, sayi(m[k], 3))),
        el("td", { class: "sayi" }, sayi(kacan(m))), el("td", { class: "sayi" }, sayi(alarm(m))),
        el("td", { class: "sayi" }, sayi(m.tahmin_suresi_ms, 1) + " ms")))))),
    el("div", { class: "grafikler" },
      el("div", {}, el("h2", {}, "Test puanları (en yüksek 1)"), lejant(),
        ...OLCUTLER.map(([k, ad]) => cubukGrubu(ad, modeller, renk, (m) => m[k], 1, (x) => sayi(x, 3)))),
      el("div", {}, el("h2", {}, "Hata sayıları (az olan iyi)"), lejant(),
        cubukGrubu("Kaçan saldırı", modeller, renk, kacan, Math.max(...modeller.map(kacan), 1), sayi),
        cubukGrubu("Yanlış alarm", modeller, renk, alarm, Math.max(...modeller.map(alarm), 1), sayi),
        el("p", { class: "not" }, "Bu iki grafiğin ölçeği birbirinden farklıdır."))),
    el("details", {}, el("summary", {}, "Bu ölçütler ne anlama geliyor?"), el("dl", {},
      el("dt", {}, "Accuracy"), el("dd", {}, "Bütün kararların kaçı doğru?"),
      el("dt", {}, "Precision"), el("dd", {}, "“Saldırı” denenlerin kaçı gerçekten saldırı? Düşükse masum kullanıcılar engellenir."),
      el("dt", {}, "Recall"), el("dd", {}, "Gerçek saldırıların kaçı yakalandı? Düşükse saldırılar kaçar."),
      el("dt", {}, "F1"), el("dd", {}, "Precision ve recall değerlerini tek puanda birleştirir."))));
}

/* ---------- 4.4 Geçmiş ---------- */
let gecmisSira = 0;
async function gecmisiGetir() {
  const sira = ++gecmisSira, ara = $("#ara").value, sonuc = $("#filtre input:checked").value;
  let v;
  try { v = await istek("/api/gecmis?" + new URLSearchParams({ ara, sonuc })); } catch (hata) { return; }
  if (sira !== gecmisSira) return;           // daha yeni bir arama başladıysa eskisini gösterme
  document.querySelectorAll("[data-say]").forEach((b) => { b.textContent = sayi(v[b.dataset.say]); });
  $("#temizle").disabled = v.toplam === 0;
  $("#onay-metin").textContent = `${sayi(v.toplam)} kayıt silinecek. Bu işlem geri alınamaz.`;
  const yer = $("#gecmis");
  if (!v.kayitlar.length) {
    yer.replaceChildren(el("div", { class: "bos" }, el("h2", {}, v.toplam ? "Eşleşen kayıt yok" : "Geçmiş boş"),
      el("p", {}, v.toplam ? "Aramayı değiştirin ya da sonuç türünü “Hepsi” yapın." : "Yaptığınız her tam analiz burada listelenir.")));
    return;
  }
  yer.replaceChildren(el("div", { class: "tablo" }, el("table", {},
    el("thead", {}, el("tr", {}, ...["Metin", "Sonuç", "Tehlike", "Zaman"].map((b) => el("th", { scope: "col" }, b)), el("td", {}))),
    el("tbody", {}, ...v.kayitlar.map((k) => el("tr", { "data-seviye": k.seviye },
      el("td", { class: "mono gecmis-metin" }, k.metin.length > 160 ? k.metin.slice(0, 160) + "…" : k.metin),
      el("td", {}, k.saldiri ? "Saldırı" : "Normal"),
      el("td", {}, el("span", { class: k.saldiri ? "etiket dolu" : "etiket" }, k.seviye)),
      el("td", { class: "zaman" }, new Date(k.zaman).toLocaleString("tr-TR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })),
      el("td", {}, el("button", { class: "dugme-sade", type: "button", onclick: () => kutuyaKoy(k.metin) }, "Tekrar dene"))))))));
}
let araZaman;
$("#ara").addEventListener("input", () => { clearTimeout(araZaman); araZaman = setTimeout(gecmisiGetir, 200); });
$("#filtre").addEventListener("change", gecmisiGetir);
$("#temizle").addEventListener("click", () => { $("#onay").returnValue = ""; $("#onay").showModal(); });
$("#onay").addEventListener("close", async () => {
  if ($("#onay").returnValue !== "sil") return;
  try { await istek("/api/gecmis", { method: "DELETE" }); } catch (hata) { return; }
  $("#ara").value = ""; $('#filtre input[value="hepsi"]').checked = true;
  gecmisiGetir();
});

temaYaz(); canliSorgu(); ekranGoster(false);
