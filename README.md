# IT Destek: Arıza Kayıt ve Cihaz Takip Sistemi

Çalışanların arıza bildirdiği, IT ekibinin bu arızaları süresi içinde çözdüğü ve hangi cihazın kimde olduğunun takip edildiği bir web uygulaması. Django ile geliştirildi.

**[Canlı demoyu dene](https://it-destek.onrender.com)**: Hesap açmadan, giriş sayfasındaki "olarak dene" düğmeleriyle üç rolden birini seç. Site uykudaysa ilk açılış bir dakikaya kadar sürebilir.

![Yönetici panosu](docs/screenshots/pano.png)

## Neler yapıyor?

- **Arıza kaydı:** Çalışan arızayı bildirir. IT görevlisi kaydı üstlenir, öncelik verir, not yazar ve çözer. Çözülen kayıt yeniden açılabilir.
- **Çözüm süresi (SLA):** Önceliğe göre süre işler: Kritik 4, Yüksek 8, Orta 24, Düşük 72 saat. Süresi yaklaşan ve geciken kayıtlar listede öne çıkar.
- **Cihaz envanteri:** Cihazlar kişilere zimmetlenir, iade alınır. Eski zimmetler geçmişte kalır.
- **Pano:** Açık ve geciken kayıtlar, süreye uyum yüzdesi, ortalama çözüm süresi ve son 30 günün grafiği.
- **Geçmiş:** Her atama, öncelik ve durum değişikliği kimin yaptığıyla birlikte saklanır.

| | Çalışan | IT görevlisi | Yönetici |
|---|---|---|---|
| Gördüğü kayıtlar | Kendi açtıkları | Tümü | Tümü |
| Kayıt üstlenme ve çözme | Hayır | Evet | Evet |
| Başkasına atama, zimmet işlemleri, pano | Hayır | Hayır | Evet |

## Ekran görüntüleri

| Kayıt listesi | Kayıt detayı |
|---|---|
| ![Kayıt listesi](docs/screenshots/liste.png) | ![Kayıt detayı](docs/screenshots/detay.png) |

<img src="docs/screenshots/telefon.png" alt="Kayıt listesinin telefondaki görünümü" width="240">

Görüntülerdeki kişiler ve kayıtlar uydurmadır.

## Bilgisayarında çalıştır

Python 3.14 gerekir. Veritabanı kurmak gerekmez, SQLite kullanılır. Depoyu indirdikten sonra klasörünün içinde:

```bash
python -m venv .venv
.venv\Scripts\activate          # macOS ve Linux: source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

http://127.0.0.1:8000 adresini aç ve giriş sayfasındaki "olarak dene" düğmelerinden birine bas. Örnek veriler ilk girişte oluşur.

Kendi yönetici hesabın için `python manage.py createsuperuser` çalıştır. Yeni kullanıcılar `/admin/` sayfasından eklenir, rolleri de oradan seçilir.

Testler: `python manage.py test`

## Veri modeli

```mermaid
erDiagram
    User ||--o{ Ticket : "açar"
    User |o--o{ Ticket : "üstlenir"
    Device |o--o{ Ticket : "ilgilidir"
    Ticket ||--o{ TicketComment : "notlar"
    Ticket ||--o{ TicketEvent : "geçmiş"
    Device ||--o{ DeviceAssignment : "zimmetlenir"
    User ||--o{ DeviceAssignment : "teslim alır"
```

## Teknik kararlar

- **Yetki sunucuda denetlenir.** Düğmeyi gizlemek yetmez: çalışan, başkasının kaydının adresini elle yazarsa 404 görür.
- **Aynı anda yapılan işlemler düşünüldü.** İki görevli aynı kaydı üstlenmeye çalışırsa yalnızca ilki başarılı olur. Bir cihazın iki kişiye birden zimmetlenmesini veritabanı kısıtı engeller.
- **İş kuralları tek yerde.** Kurallar `services.py` dosyalarında, sayfalardan ayrı durur ve ayrıca test edilir.
- **Testler gerçek veritabanıyla çalışır.** GitHub Actions her gönderimde testleri PostgreSQL üzerinde çalıştırır. Eşzamanlı erişim testi SQLite'ta atlanır.
- **Türkçe arama.** "IŞIK", "ışık" ve "isik" aynı sonucu bulur.

**Kullanılanlar:** Python 3.14, Django 5.2 LTS, PostgreSQL, Bootstrap 5, Chart.js, WhiteNoise, Gunicorn

## Yayınlama

`render.yaml`, uygulamayı [Render](https://render.com)'da çalıştırır. Veritabanı için [Neon](https://neon.com)'da bir PostgreSQL açılır ve bağlantı adresi Render'a `DATABASE_URL` olarak girilir. Diğer değişkenler [.env.example](.env.example) dosyasındadır.

Ücretsiz sunucu 15 dakika ziyaret almazsa uyur. Bu yüzden ilk açılış bir dakikaya kadar sürebilir.

> **Uyarı:** `DEMO_MODE=1` iken herkes parolasız olarak yönetici rolüyle girebilir ve bütün kayıtları görebilir. Bu ayarı yalnızca demoya ayrılmış bir veritabanıyla kullan, gerçek verili sitede kapalı tut.

## Bilinen sınırlar

- E-posta bildirimi ve dosya yükleme yok.
- Süreler 7/24 işler, mesai saatleri hesaba katılmaz.
- Demo verisi ile gerçek veri aynı sitede birbirinden ayrılmaz.

## Geliştirme süreci

Bu projeyi yapay zekâ yardımıyla (Claude Code) geliştirdim. Tasarım kararları ve uygulama planı [docs/superpowers](docs/superpowers) klasöründedir.
