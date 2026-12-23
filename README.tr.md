<h1 align="center">MONETRIX</h1>

<p align="center"><i>Monetary intelligence, reimagined.</i></p>

<p align="center">
  <b>Küçük işletmeye parasının nereye gittiğini gösterir.</b><br>
  Banka dökümünüzü yükleyin; harcamalarınızı, önümüzdeki 90 gün için bakiye tahminini<br>
  ve olağan dışı ödemeleri görün. İsterseniz günlük dille soru da sorun.
</p>

<p align="center"><a href="README.md">English</a> · <b>Türkçe</b></p>

![Gelir, gider ve bakiyeyi gösteren pano](docs/screenshots/tr/dashboard.jpg)

<p align="center"><sub>Ekran görüntülerindeki veriler sentetiktir. Kendi bilgisayarınızda çalıştırmak için hazırlanmış bir portföy projesidir.</sub></p>

## Neler yapabilirsiniz?

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/tr/spending-detail.jpg" alt="Kategorilere göre harcamalar"></td>
    <td><b>Paranın nereye gittiğini görün</b><br>Ödemeleriniz kira, maaş, tedarikçi gibi kategorilere ayrılır. Birini düzeltin, benzerlerine de uygulayın.</td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/tr/forecast-detail.jpg" alt="30, 60 ve 90 gün sonrası için beklenen bakiye"></td>
    <td><b>90 gün sonrasına bakın</b><br>Monetrix düzenli ödemelerinizi bulur ve bakiyenizi tahmin eder. Bakiye sıfırın altına düşebilecekse uyarır. Bu bir tahmindir, garanti değildir.</td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/tr/anomalies-detail.jpg" alt="Olağandan yüksek fatura ve olası çift ödeme"></td>
    <td><b>Olağan dışı ödemeleri yakalayın</b><br>Her zamankinden çok yüksek faturaları ve iki kez yapılmış olabilecek ödemeleri gösterir. Sorun olup olmadığına siz karar verirsiniz.</td>
  </tr>
</table>

- **Kendi cümlelerinizle sorun:** Örneğin "Bu yıl kiraya ne kadar ödedim?" (API anahtarı gerekir)
- **Belgelerinizde arayın:** Fatura ve sözleşmeleri PDF olarak yükleyin, aradığınız bölümü bulun.
- **Ödenmemiş faturaları görün:** gelen faturaları girin; MONETRIX eşleşen banka ödemesini bulur ([nasıl karar verir](docs/invoice-matching.md)).
- **Türkçe veya İngilizce kullanın.**

## Verilerim güvende mi?

- **Kendi bilgisayarınızda çalışır.** Yapay zekâ özelliklerini açmadığınız sürece verileriniz yerel veritabanınızda kalır.
- **Yapay zekâya bir şey gitmeden önce hassas bilgiler gizlenir:** hesap, kimlik, kart ve telefon numaraları, e-posta adresleri ve bilinen firma adları. Yalnızca ödeme açıklamasında geçen adlar gözden kaçabilir.
- **İşletmeler birbirinden ayrıdır.** Bir işletmenin başka bir işletmenin kayıtlarını okumasını veritabanı engeller.
- **Her soru kaydedilir.** Kayıt sonradan değiştirilirse bu anlaşılır.

## Hızlı başlangıç

Gerekenler: [Docker Desktop](https://www.docker.com/products/docker-desktop/) (açık olmalı), Git ve
Python 3. API anahtarı gerekmez.

```bash
git clone https://github.com/ygtknglc/monetrix.git
```

```bash
cd monetrix
```

```bash
python3 scripts/make_env.py
```

```bash
docker compose up -d --build
```

Windows'ta `python3` yerine `python` yazın. İlk kurulum imajları indirdiği için birkaç dakika sürer.

Ardından http://localhost:8080 adresini açın. Arayüz Türkçe ve İngilizcedir: dil tarayıcınıza göre seçilir,
**TR / EN** düğmesiyle değiştirilir. Yapay zekâ cevapları seçili dilde gelir; tutarlar Türk lirasıdır.

1. "Yeni hesap oluştur" ile kayıt olun (herhangi bir e-posta, en az 12 karakterlik parola). Bilgiler
   yalnız sizin bilgisayarınızdaki veritabanında kalır.
2. **Hesaplar** sayfasında açılış bakiyesi `150000` olan bir hesap ekleyin.
3. **Yükle** sayfasında [`docs/sample/demo.csv`](docs/sample/demo.csv) dosyasını (sentetik veri) seçin,
   "Sütunları oku", sonra "İçe aktar" düğmesine basın.
4. **Pano**, **Tahmin** ve **Anomaliler** sayfalarını inceleyin.

Örnek veri kategorisiz gelir: **İşlemler** sayfasında bir satıra kategori verip benzerlerine uygulayabilirsiniz.

Uygulamayı `docker compose down` ile durdurun. `docker compose down -v` tüm verileri de siler.

### Yapay zekâ özellikleri (isteğe bağlı)

`.env` dosyasındaki `ANTHROPIC_API_KEY` alanına kendi Anthropic API anahtarınızı yazın ve
`docker compose up -d` çalıştırın. Kullanım sizin anahtarınıza ücretlendirilir. `.env` dosyasını paylaşmayın.

### Sorun giderme

- **Port kullanımda** (çoğunlukla 5432): `.env` dosyasına `DB_PORT=5433`, `API_PORT=8001` veya
  `WEB_PORT=8081` ekleyin. Testler veritabanını 5432'de bekler.
- **Açılışta 502:** API henüz başlıyor; birkaç saniye sonra sayfayı yenileyin.
- **Parola doğrulama hatası:** `.env` veritabanından sonra yeniden oluşturulmuş. `docker compose down -v`
  (yerel verileri siler) ve yeniden başlatın.

> **İnternete açık bir sunucuya kurmayın.** TLS yoktur ve kayıt işlemi hız sınırlı değildir.

## Hangi özellik yapay zekâ kullanır?

| Özellik | Nasıl çalışır | Anahtar yoksa |
|---|---|---|
| İşlem kategorileme | önce sizin kurallarınız, kalanlar için isteğe bağlı yapay zekâ | yalnız kurallar |
| Doğal dilde soru sorma | yapay zekâ SQL yazar ve sonucu açıklar | kullanılamaz |
| Anomali açıklaması | istek üzerine yapay zekâ | kullanılamaz |
| Belgelerde arama | yerel embedding modeli ve pgvector; hiçbir şey dışarı çıkmaz | çalışır |
| Belgelerden cevap (RAG) | bulunan bölümler maskelenip kaynak gösteren yapay zekâya gider | kullanılamaz |
| Faturayı okuma | istek üzerine yapay zekâ PDF'ten alanları önerir, siz onaylarsınız | elle girilir |
| Nakit tahmini | istatistik | çalışır |
| Anomali tespiti | istatistik | çalışır |

Otomatik testler sahte model istemcisi kullanır; API anahtarı gerektirmez ve ücret oluşturmaz.

---

## Teknik ayrıntılar

Her soru ile veritabanı arasında bir güvenlik katmanı vardır: yapay zekânın yazdığı SQL başka bir
işletmenin verisine ulaşamaz. FastAPI, PostgreSQL 16 (satır düzeyi güvenlik, pgvector), React, TypeScript ve
Claude API ile yazıldı. Tahmin yöntemi, anomali kuralları, testler ve bilinen sınırlar için
[İngilizce README](README.md#technical-details).

### Belgeler

İşletme sahibi PDF'ler (fatura, sözleşme; en fazla 10 MB ve 200 sayfa) yükler. Metin içermeyen taranmış sayfalar sunucuda Tesseract ile okunur (ilk 10 sayfa); gerçek taramalardaki doğruluğu ölçülmedi. Metin sayfa
sayfa okunur, ~900 karakterlik örtüşen parçalara bölünür ve sunucuda çalışan çok dilli bir modelle vektöre
çevrilip pgvector'da saklanır. "Yalnız ara" anahtarsız çalışır; "Sor" en yakın beş bölümü maskeleyip
yapay zekâya gönderir ve cevabı kaynak sayfalarıyla gösterir. Model (~220 MB) ilk kullanımda indirilir.
Bu özellikten önce oluşturulmuş bir veritabanında `vector` eklentisi yoktur: `docker compose down -v`
(yerel verileri siler) ile yeniden başlatın.

### Güvenlik

- Yapay zekânın yazdığı SQL, sözdizimi ağacı üzerinde izin listesi denetiminden geçer ve yalnız okuyabilen
  ayrı bir veritabanı rolüyle çalışır.
- İşletmeler PostgreSQL satır düzeyi güvenlik ile ayrılır.
- Kişisel veriler modele gönderilmeden önce maskelenir.
- Her soru, değiştirilmesi tespit edilebilen (HMAC zincirli) denetim kaydına yazılır.

Ayrıntılar ve korunmayan durumlar: [tehdit modeli](docs/threat-model.md), [mimari](docs/architecture.md) (İngilizce).

## Kendi asistanınızdan sorun (MCP)

Claude ya da başka bir MCP istemcisi "hangi faturalar ödenmedi?" sorusunu sizin verinizden yanıtlayabilir. Altı araç vardır, hepsi salt okunurdur ve sizin hesabınızla giriş yapar. IBAN, kart ve kimlik numaraları yanıtlardan çıkarılır; firma adları ve tutarlar bağladığınız asistana gider. Kurulum: [İngilizce README](README.md#ask-from-your-own-assistant-mcp).

## Lisans ve yazar

[MIT](LICENSE). Garanti verilmez; finansal tavsiye değildir.

Yiğit Kangalcı ([@ygtknglc](https://github.com/ygtknglc))
