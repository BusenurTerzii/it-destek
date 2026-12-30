# IT Destek: Arıza Kayıt ve Cihaz Takip Sistemi

Durum: onaylandı (2026-12-30)
Tarih: 2026-12-30

"(Öneri)" ile işaretli kararlar proje sahibinden gelmedi, tasarımı yazarken alındı ve değiştirilebilir.

## 1. Amaç

IT destek / sistem alanında iş ve staj başvurularında CV'ye konacak, canlı bağlantısından denenebilen bir proje.
Uygulama gerçek bir sorunu çözer: çalışan arızayı bildirir, IT ekibi takip edip çözer, hangi cihazın kimde olduğu bilinir.

**Başarı ölçütleri (Öneri)**
- İşe alan kişi bağlantıya tıklayıp hesap açmadan, bir dakika içinde sistemi deneyebilir.
- Proje sahibi mülakatta her ekranı, veri modelini ve süre hesabını kendi cümleleriyle anlatabilir.
- README; ekran görüntüsü, canlı bağlantı ve kurulum adımlarını içerir.

## 2. Kapsam

**İlk sürümde var**
- Üç rolle giriş: çalışan, IT görevlisi, yönetici
- Arıza kaydı açma, üstlenme, öncelik verme, not yazma, çözme, yeniden açma
- Önceliğe göre çözüm süresi (SLA) ve gecikme uyarısı
- Cihaz envanteri, zimmetleme, iade alma ve zimmet geçmişi
- Yönetici panosu
- Tek tıkla demo girişi ve örnek veriler

**İlk sürümde yok (Öneri)**
- E-posta bildirimi, dosya veya fotoğraf yükleme, mobil uygulama
- Birden fazla şirket desteği, herkese açık üye kaydı
- Active Directory bağlantısı, mesai saatine göre süre hesabı

**Kaçınılacaklar**
- Sahibinin anlatamayacağı kadar karmaşık kod
- CV'de, uygulamada olmayan bir özelliği varmış gibi göstermek

## 3. Yaklaşımlar

| Yol | Artısı | Eksisi |
|---|---|---|
| **A. Django ile yeni proje (seçildi)** | Sahibinin daha önce kullandığı teknoloji, hazır yönetim paneli | CV'de ikinci Django projesi |
| B. `operra`'nın içine eklemek | Giriş, roller ve işlem kaydı hazır | Kod karmaşık, testi yok, iki proje teke iner |
| C. `operra`'nın teknolojisiyle ayrı proje | Modern web teknolojileri | En uzun yol, tekrar eden kod |

A, proje sahibi tarafından seçildi. `operra` bu projeden bağımsızdır ve ona dokunulmaz.

## 4. Roller ve yetkiler

| İşlem | Çalışan | IT görevlisi | Yönetici |
|---|---|---|---|
| Kayıt açma | Evet | Evet | Evet |
| Kayıtları görme | Yalnızca kendi açtıkları | Tümü | Tümü |
| Kaydı üstlenme, öncelik değiştirme, çözme | Hayır | Evet | Evet |
| Kaydı başkasına atama | Hayır | Hayır | Evet |
| Herkese görünür not yazma | Kendi kaydına | Evet | Evet |
| Ekip içi not yazma ve görme | Hayır | Evet | Evet |
| Çözülen kaydı yeniden açma | Kendi kaydını | Evet | Evet |
| Cihazları görme | Yalnızca üzerindekileri | Tümü | Tümü |
| Cihaz ekleme, zimmetleme, iade alma | Hayır | Hayır | Evet |
| Pano | Hayır | Hayır | Evet |

Yetki her görünümde sunucu tarafında denetlenir. Düğmeyi gizlemek tek başına yeterli değildir.
Yetkisi olmayan bir kaydın adresini açan kullanıcı "bulunamadı" (404) görür.
Kullanıcıları site sahibi, Django yönetim panelinden ekler.

## 5. Veri modeli

- **User**: Django'nun `AbstractUser` modeli. Ek alanlar: `role` (EMPLOYEE, AGENT, MANAGER), `department` (metin), `is_demo`.
- **Device**: `asset_tag` (benzersiz demirbaş no), `name`, `type` (dizüstü, masaüstü, monitör, yazıcı, telefon, diğer), `serial_number` (isteğe bağlı), `status` (AVAILABLE, ASSIGNED, IN_REPAIR, RETIRED).
- **DeviceAssignment**: `device`, `user`, `assigned_at`, `returned_at` (boşsa hâlâ zimmetli), `assigned_by`, `returned_to` (iadeyi alan).
- **Ticket**: `title`, `description`, `category` (donanım, yazılım, ağ, hesap/erişim, diğer), `priority`, `status`, `requester`, `assignee` (boş olabilir), `device` (boş olabilir), `created_at`, `due_at`, `resolved_at`, `resolution`.
- **TicketComment**: `ticket`, `author`, `body`, `is_internal`, `created_at`.
- **TicketEvent**: `ticket`, `actor`, `action`, `old_value`, `new_value`, `created_at`. Yalnızca eklenir, arayüzden değiştirilemez.

Kurallar
- Bir cihazın aynı anda en fazla bir açık zimmeti olur. Bu, veritabanında koşullu benzersizlik kısıtıyla garanti edilir.
- Zimmetleme ve iade; zimmet kaydını ve cihaz durumunu tek işlemde (transaction) günceller.
- Yalnızca AVAILABLE durumundaki cihaz zimmetlenir. İade edilen cihaz AVAILABLE olur.
- Çalışan kayıt açarken yalnızca üzerindeki cihazlardan birini seçebilir.
- Kaydı veya zimmeti olan kullanıcı silinmez, pasif yapılır.

## 6. Kayıt akışı

```
NEW (Yeni) --üstlen/ata--> IN_PROGRESS (İşlemde) --çöz--> RESOLVED (Çözüldü)
                                   ^                             |
                                   +--------- yeniden aç --------+
```

- Çözmek için çözüm açıklaması zorunludur.
- İki görevli aynı kaydı aynı anda üstlenmeye çalışırsa ilki başarılı olur, ikincisi "Bu kayıt zaten üstlenildi" mesajını görür.
- Her durum, öncelik ve atama değişikliği `TicketEvent` olarak yazılır.

## 7. Çözüm süresi (SLA)

Süreler (Öneri): Kritik 4 saat, Yüksek 8 saat, Orta 24 saat, Düşük 72 saat.

- `due_at` = `created_at` + önceliğin süresi. 7/24 hesaplanır.
- Çalışan öncelik seçmez, kayıt Orta öncelikle açılır. Öncelik değişince `due_at`, `created_at` üzerinden yeniden hesaplanır.
- Çözülmemiş ve `due_at` geçmişse kayıt "Gecikti" görünür. Kalan süre ilk sürenin dörtte birinin altındaysa "Yaklaşıyor" görünür.
- Çözülen kayıtta `resolved_at <= due_at` ise süreye uyulmuştur.
- Yeniden açılan kayıtta `resolved_at` temizlenir ve `due_at`, yeniden açılma anından itibaren tekrar hesaplanır. Yeniden açılan bir kayıtta öncelik değişirse süre de aynı andan hesaplanır; bunun için `Ticket` üzerinde `sla_started_at` tutulur.

## 8. Ekranlar

1. **Giriş**: kullanıcı adı ve parola, ayrıca üç demo düğmesi (Çalışan, IT görevlisi, Yönetici olarak dene).
2. **Kayıt listesi**: durum, öncelik ve "bana atanan" süzgeçleri, arama. Geciken kayıtlar üstte.
3. **Kayıt detayı**: açıklama, cihaz, kalan süre, notlar, geçmiş ve role uygun işlemler.
4. **Yeni kayıt**: başlık, açıklama, kategori, cihaz.
5. **Cihazlar**: liste ve arama. Cihaz detayında kimde olduğu, zimmet geçmişi ve bağlı arızalar.
6. **Pano (yönetici)**: açık kayıt, geciken kayıt, süreye uyum yüzdesi, ortalama çözüm süresi, kategoriye göre dağılım, son 30 günün grafiği.

```
#104  Yazıcı çalışmıyor    YÜKSEK   İşlemde    2 saat kaldı
#103  VPN bağlanmıyor      ORTA     Yeni       6 saat kaldı
#101  Ekran titriyor       DÜŞÜK    Çözüldü    -
```

Arayüz Türkçedir ve telefonda da kullanılabilir. Durumlar yalnızca renkle değil, yazıyla da gösterilir.

## 9. Teknik kararlar (Öneri)

- Django 5.2 LTS ve Python 3.14. En yeni sürüm yerine uzun süre desteklenen sürüm seçildi.
- Sunucuda üretilen HTML ve Bootstrap. Pano grafikleri için Chart.js. İkisi de önceki projede kullanıldı.
- Geliştirmede SQLite, canlıda PostgreSQL.
- İş kuralları görünümlerde değil, `services.py` içindeki kısa işlevlerde.
- Uygulamalar: `accounts`, `tickets`, `devices`, `dashboard`.
- Saat dilimi Europe/Istanbul, veritabanında UTC.
- Gizli bilgiler ortam değişkenlerinde. Gizli değer içermeyen bir `.env.example` bulunur.
- Sanal ortam OneDrive dışında tutulur (`%USERPROFILE%\.venvs\it-destek`), çünkü binlerce dosyanın eşitlenmesi yavaşlatır.

## 10. Yayınlama

- Uygulama Render'ın ücretsiz planında, veritabanı Neon'un ücretsiz planında (Öneri).
- Render'ın ücretsiz PostgreSQL'i 30 gün sonra kapandığı için kullanılmaz. SQLite da kullanılmaz: ücretsiz sunucu her uyuduğunda yerel dosyalar silinir.
- Ücretsiz sunucu 15 dakika ziyaret almazsa uyur, ilk açılış bir dakikaya kadar sürebilir. Bu, README'de belirtilir.
- Hesapları proje sahibi açar. Yayınlama onun onayıyla yapılır.

## 11. Demo güvenliği

- `seed_demo` komutu uydurma kişilerle yaklaşık 12 kullanıcı, 25 cihaz ve 60 kayıt oluşturur. Yeniden çalıştırılınca demo verisini sıfırlar.
- Demo düğmesine basıldığında veri yoksa veya 24 saatten eskiyse kendiliğinden yenilenir. Böylece "son 30 gün" grafikleri boşalmaz, ziyaretçilerin yazdıkları kalıcı olmaz.
- Demo cihazları `Device.is_demo` ile işaretlenir. Demo ziyaretçisinin eklediği cihaz da işaretlenir ve yenilemede silinir.
- Demo yöneticisi sistemdeki bütün kayıtları görür. Bu yüzden `DEMO_MODE=1` olan bir siteye gerçek veri girilmez.
- Demo düğmeleri yalnızca `DEMO_MODE=1` iken görünür ve yalnızca `is_demo` kullanıcılarıyla giriş yapar.
- Demo hesapları Django yönetim paneline giremez, parola değiştiremez.
- Demo oturumu en fazla 24 saat sürer. Demo modu kapatılınca açık demo oturumları da sona erer.
- Giriş sayfasında "Bu bir demodur, gerçek bilgi girmeyin" uyarısı bulunur.

## 12. Testler

Otomatik testler en az şunları kapsar:
- Rol tablosundaki her yasak, doğrudan adres denenerek
- Süre hesabı, gecikme, öncelik değişikliği ve yeniden açma
- Aynı kaydı iki kez üstlenme, aynı cihazı iki kez zimmetleme
- Ekip içi notların çalışana görünmemesi
- Demo hesaplarının yönetim paneline girememesi

Testler GitHub'a her gönderimde otomatik çalışır.

## 13. Geliştiriciye bırakılanlar

Renkler ve sayfa düzeni, adres yapısı, dosyaların iç düzeni, örnek verilerin içeriği.
