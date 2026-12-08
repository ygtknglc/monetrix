# MONETRIX

**Monetary intelligence, reimagined.**

[English](README.md) | [Türkçe](README.tr.md)

Küçük işletmeler için bir finansal zekâ platformu. Banka dökümünüzü yükleyin, paranın nereye gittiğini
görün, 90 günlük nakit tahmini alın ve verilerinize Türkçe soru sorun. Her soru ile veritabanı arasında
bir güvenlik katmanı vardır: yapay zekânın yazdığı SQL başka bir işletmenin verisine ulaşamaz.

FastAPI, PostgreSQL 16 (satır düzeyi güvenlik), React, TypeScript ve Claude API ile yazıldı. Kendi
bilgisayarınızda çalıştırmak için hazırlanmış bir portföy projesidir. Ekran görüntülerindeki veriler sentetiktir.

![Sentetik verilerle pano](docs/screenshots/tr/dashboard.jpg)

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

| Özellik | Nasıl çalışır | Anahtar yoksa |
|---|---|---|
| İşlem kategorileme | önce sizin kurallarınız, kalanlar için isteğe bağlı yapay zekâ | yalnız kurallar |
| Doğal dilde soru sorma | yapay zekâ SQL yazar ve sonucu açıklar | kullanılamaz |
| Anomali açıklaması | istek üzerine yapay zekâ | kullanılamaz |
| Belgelerde arama | yerel embedding modeli ve pgvector; hiçbir şey dışarı çıkmaz | çalışır |
| Belgelerden cevap (RAG) | bulunan bölümler maskelenip kaynak gösteren yapay zekâya gider | kullanılamaz |
| Nakit tahmini | istatistik | çalışır |
| Anomali tespiti | istatistik | çalışır |

Otomatik testler sahte model istemcisi kullanır; API anahtarı gerektirmez ve ücret oluşturmaz.

### Belgeler

İşletme sahibi metin içeren PDF'ler (fatura, sözleşme; en fazla 10 MB ve 200 sayfa) yükler. Metin sayfa
sayfa okunur, ~900 karakterlik örtüşen parçalara bölünür ve sunucuda çalışan çok dilli bir modelle vektöre
çevrilip pgvector'da saklanır. "Yalnız ara" anahtarsız çalışır; "Sor" en yakın beş bölümü maskeleyip
yapay zekâya gönderir ve cevabı kaynak sayfalarıyla gösterir. Model (~220 MB) ilk kullanımda indirilir.
Bu özellikten önce oluşturulmuş bir veritabanında `vector` eklentisi yoktur: `docker compose down -v`
(yerel verileri siler) ile yeniden başlatın.

## Güvenlik

- Yapay zekânın yazdığı SQL, sözdizimi ağacı üzerinde izin listesi denetiminden geçer ve yalnız okuyabilen
  ayrı bir veritabanı rolüyle çalışır.
- İşletmeler PostgreSQL satır düzeyi güvenlik ile ayrılır.
- Kişisel veriler modele gönderilmeden önce maskelenir.
- Her soru, değiştirilmesi tespit edilebilen (HMAC zincirli) denetim kaydına yazılır.

Ayrıntılar ve korunmayan durumlar: [tehdit modeli](docs/threat-model.md), [mimari](docs/architecture.md) (İngilizce).

## Sorun giderme

- **Port kullanımda** (çoğunlukla 5432): `.env` dosyasına `DB_PORT=5433`, `API_PORT=8001` veya
  `WEB_PORT=8081` ekleyin. Testler veritabanını 5432'de bekler.
- **Açılışta 502:** API henüz başlıyor; birkaç saniye sonra sayfayı yenileyin.
- **Parola doğrulama hatası:** `.env` veritabanından sonra yeniden oluşturulmuş. `docker compose down -v`
  (yerel verileri siler) ve yeniden başlatın.

> **İnternete açık bir sunucuya kurmayın.** TLS yoktur ve kayıt işlemi hız sınırlı değildir.

## Lisans ve yazar

[MIT](LICENSE). Garanti verilmez; finansal tavsiye değildir.

Yiğit Kangalcı ([@ygtknglc](https://github.com/ygtknglc))
