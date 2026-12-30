"""Demo verisi: uydurma kişiler, cihazlar ve son 30 güne yayılmış arızalar.

Demo hesaplarına, demo cihazlarına ve demo kişilerinin açtığı kayıtlara dokunur,
gerçek kullanıcıların verisini değiştirmez.
"""

import random
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from devices.models import Device, DeviceAssignment
from tickets import sla
from tickets.models import Ticket, TicketComment, TicketEvent

from .models import User

MAX_AGE = timedelta(hours=24)

# Giriş sayfasındaki düğmelerin açtığı hesaplar
LOGIN_USERS = {"EMPLOYEE": "demo.calisan", "AGENT": "demo.gorevli", "MANAGER": "demo.yonetici"}

PEOPLE = [  # kullanıcı adı, ad, soyad, rol, departman
    ("demo.calisan", "Elif", "Demir", "EMPLOYEE", "Muhasebe"),
    ("demo.gorevli", "Mert", "Aydın", "AGENT", "Bilgi İşlem"),
    ("demo.yonetici", "Selin", "Koç", "MANAGER", "Bilgi İşlem"),
    ("demo.agent2", "Burak", "Şen", "AGENT", "Bilgi İşlem"),
    ("demo.agent3", "Zeynep", "Arslan", "AGENT", "Bilgi İşlem"),
    ("demo.kisi1", "Emre", "Çelik", "EMPLOYEE", "Satış"),
    ("demo.kisi2", "Derya", "Öztürk", "EMPLOYEE", "Satış"),
    ("demo.kisi3", "Kerem", "Yalçın", "EMPLOYEE", "İnsan Kaynakları"),
    ("demo.kisi4", "Gamze", "Polat", "EMPLOYEE", "Pazarlama"),
    ("demo.kisi5", "Onur", "Kılıç", "EMPLOYEE", "Depo"),
    ("demo.kisi6", "İrem", "Güneş", "EMPLOYEE", "Muhasebe"),
    ("demo.kisi7", "Tolga", "Erdem", "EMPLOYEE", "Pazarlama"),
]

PROBLEMS = [  # kategori, öncelik, cihaz türü, başlık, açıklama, çözüm
    ("HARDWARE", "MEDIUM", "LAPTOP", "Dizüstü çok ısınıyor", "Yarım saat sonra fan sesi artıyor ve bilgisayar yavaşlıyor.", "Fan temizlendi, termal macun yenilendi."),
    ("HARDWARE", "HIGH", "LAPTOP", "Bilgisayar açılmıyor", "Güç düğmesine basınca ışık yanıyor ama ekran gelmiyor.", "Bellek modülü yerinden oynamış, yeniden takıldı."),
    ("HARDWARE", "LOW", "LAPTOP", "Klavyede bazı tuşlar basmıyor", "E ve R tuşlarına birkaç kez basmam gerekiyor.", "Klavye değiştirildi."),
    ("HARDWARE", "MEDIUM", "MONITOR", "Monitörde çizgiler var", "Ekranın sağ tarafında dikey çizgiler görünüyor.", "Görüntü kablosu değiştirildi, sorun düzeldi."),
    ("HARDWARE", "MEDIUM", None, "2. kattaki yazıcı kâğıt sıkıştırıyor", "Çift taraflı yazdırırken sürekli sıkışıyor.", "Kâğıt alma silindiri temizlendi."),
    ("HARDWARE", "LOW", None, "Yeni fare talebi", "Farenin sol tuşu çift tıklıyor.", "Yeni fare teslim edildi."),
    ("SOFTWARE", "HIGH", "LAPTOP", "Outlook açılmıyor", "Açılış ekranında kalıyor, sonra kapanıyor.", "Outlook profili yeniden oluşturuldu."),
    ("SOFTWARE", "MEDIUM", "LAPTOP", "Excel dosyası kaydedilmiyor", "Ortak klasördeki dosyayı kaydederken hata alıyorum.", "Dosya başka kullanıcıda açık kalmıştı, oturum kapatıldı."),
    ("SOFTWARE", "LOW", "LAPTOP", "PDF düzenleme programı gerekiyor", "Sözleşmelere not eklemem gerekiyor.", "Lisans tanımlandı ve program kuruldu."),
    ("SOFTWARE", "CRITICAL", None, "Muhasebe programı hiç kimsede açılmıyor", "Tüm departman aynı hatayı alıyor, fatura kesemiyoruz.", "Sunucudaki lisans servisi durmuştu, yeniden başlatıldı."),
    ("NETWORK", "HIGH", "LAPTOP", "VPN bağlanmıyor", "Evden çalışırken bağlantı kurulamıyor.", "VPN istemcisi güncellendi."),
    ("NETWORK", "MEDIUM", None, "Toplantı odasında Wi-Fi kopuyor", "Görüntülü görüşmelerde birkaç dakikada bir kopuyor.", "Erişim noktasının kanalı değiştirildi."),
    ("NETWORK", "CRITICAL", None, "Depoda internet yok", "El terminalleri sisteme bağlanamıyor.", "Arızalı ağ anahtarı yedeğiyle değiştirildi."),
    ("NETWORK", "MEDIUM", "LAPTOP", "Ortak klasöre erişemiyorum", "Dün açılıyordu, bugün bulunamadı diyor.", "Ağ sürücüsü yeniden tanımlandı."),
    ("ACCESS", "HIGH", None, "Hesabım kilitlendi", "Parolayı birkaç kez yanlış girdim.", "Kimlik doğrulandı, hesabın kilidi açıldı."),
    ("ACCESS", "MEDIUM", None, "Satış raporlarına yetki", "Aylık raporu görüntülemem gerekiyor.", "Yöneticinin onayıyla okuma yetkisi verildi."),
    ("ACCESS", "MEDIUM", None, "Yeni başlayan için hesap", "Pazartesi yeni bir ekip arkadaşımız başlıyor.", "E-posta ve sistem hesapları açıldı."),
    ("OTHER", "LOW", None, "Toplantı odasına uzatma kablosu", "Projeksiyon için priz yetişmiyor.", "Kablo teslim edildi."),
]

QUESTIONS = ["Bugün yerinizde olacağınız bir saat var mı?", "Sorun her zaman mı oluyor, ara sıra mı?",
             "Hata ekranının tam metnini yazabilir misiniz?"]
INTERNAL = ["Garanti süresine baktım, devam ediyor.", "Geçen ay da benzer bir kayıt vardı.",
            "Yedek parça stokta var."]

# Açık kayıtlarda sürenin ne kadarı geçmiş: 1'den büyükse gecikmiş
OPEN_PROGRESS = [1.4, 1.1, 0.9, 0.8, 0.65, 0.5, 0.45, 0.35, 0.3, 0.2, 0.12, 0.05]


def refresh_if_old():
    """Demo verisi yoksa veya bir günden eskiyse yeniler."""
    try:
        with transaction.atomic():
            # Kilit: aynı anda gelen ikinci ziyaretçi, birincinin yenilemesini bekler
            manager = User.objects.select_for_update().filter(
                username=LOGIN_USERS["MANAGER"], is_demo=True).first()
            if manager is None or timezone.now() - manager.date_joined > MAX_AGE:
                seed()
    except IntegrityError:
        pass  # ilk kurulumda kilitlenecek satır yoktur, diğer ziyaretçi veriyi oluşturdu


@transaction.atomic
def seed():
    now = timezone.now()
    rng = random.Random(42)  # sabit tohum: her seferinde aynı veri
    _delete_old()
    people = _create_people(now)
    _create_devices(people, now)
    _create_tickets(people, now, rng)


def _delete_old():
    demo_devices = Device.objects.filter(is_demo=True)
    Ticket.objects.filter(requester__is_demo=True).delete()
    Ticket.objects.filter(device__in=demo_devices).update(device=None)  # gerçek kayıt kalır
    DeviceAssignment.objects.filter(device__in=demo_devices).delete()
    demo_devices.delete()


def _create_people(now):
    """Hesaplar silinmez, ilk hâline döndürülür. date_joined, verinin yaşını tutar."""
    people = []
    for username, first, last, role, department in PEOPLE:
        user, _ = User.objects.update_or_create(username=username, defaults={
            "first_name": first, "last_name": last, "role": role, "department": department,
            "is_demo": True, "is_active": True, "is_staff": False, "is_superuser": False,
            "date_joined": now, "password": "!",  # "!": bu hesapla parola yazarak girilemez
        })
        people.append(user)
    return people


def _create_devices(people, now):
    manager = people[2]
    models = [("LAPTOP", "Lenovo ThinkPad T14", p) for p in people]
    models += [("MONITOR", "Dell 27 inç monitör", p) for p in people[:6]]
    models += [("PHONE", "Samsung Galaxy A55", p) for p in people[5:7]]
    models += [("PRINTER", "HP LaserJet Pro", None), ("PRINTER", "Brother renkli yazıcı", None),
               ("LAPTOP", "HP EliteBook 840", None)]
    assignments = []
    for number, (type_, name, holder) in enumerate(models, start=1):
        device = Device.objects.create(
            asset_tag=f"DEMO-{number:03}", name=name, type=type_, serial_number=f"SN{number * 7919:07}",
            status=Device.Status.ASSIGNED if holder else Device.Status.AVAILABLE, is_demo=True,
        )
        given = now - timedelta(days=60 + number * 9)
        if holder:
            assignments.append(DeviceAssignment(device=device, user=holder, assigned_by=manager, assigned_at=given))
        if number % 4 == 0:  # bazı cihazların önceki sahibi de olsun
            assignments.append(DeviceAssignment(
                device=device, user=people[number % 5 + 5], assigned_by=manager, returned_to=manager,
                assigned_at=given - timedelta(days=300), returned_at=given - timedelta(days=3)))
    DeviceAssignment.objects.bulk_create(assignments)
    Device.objects.create(asset_tag="DEMO-024", name="HP LaserJet 1020", type="PRINTER",
                          status=Device.Status.IN_REPAIR, is_demo=True)
    Device.objects.create(asset_tag="DEMO-025", name="Dell Latitude 5400", type="LAPTOP",
                          status=Device.Status.RETIRED, is_demo=True)


def _workday(now, rng):
    """Son 30 günden rastgele bir hafta içi günü, mesai saatinde."""
    while True:
        day = timezone.localtime(now) - timedelta(days=rng.randint(3, 29))
        if day.weekday() < 5:
            return day.replace(hour=rng.randint(8, 17), minute=rng.randint(0, 59))


def _create_tickets(people, now, rng):
    agents = [p for p in people if p.role == User.Role.AGENT]
    employees = [p for p in people if p.role == User.Role.EMPLOYEE]
    devices = {(a.user_id, a.device.type): a.device for a in
               DeviceAssignment.objects.filter(device__is_demo=True, returned_at=None).select_related("device")}
    # Son 12 kayıt açık, öncekiler çözülmüş
    resolved_dates = sorted(_workday(now, rng) for _ in range(60 - len(OPEN_PROGRESS)))
    plan = [(date, None) for date in resolved_dates] + [(None, progress) for progress in OPEN_PROGRESS]
    events, comments = [], []

    for index, (created, progress) in enumerate(plan):
        category, priority, device_type, title, description, solution = PROBLEMS[(index * 5) % len(PROBLEMS)]
        # Demo çalışanının listesi boş kalmasın: her beş kayıttan biri onun
        requester = employees[0] if index % 5 == 0 else rng.choice(employees[1:])
        limit = timedelta(hours=sla.SLA_HOURS[priority])
        if created is None:
            created = now - limit * progress
        ticket = Ticket(
            title=title, description=description, category=category, priority=priority, requester=requester,
            device=devices.get((requester.pk, device_type)), created_at=created, sla_started_at=created,
            due_at=sla.due_at(created, priority),
        )
        is_open = progress is not None
        if is_open and index % 2 == 0:  # açık kayıtların yarısını henüz kimse almamış
            ticket.save()
            continue

        # Çoğu kayıt süresinde, sekizde biri geç çözülür
        used = progress if is_open else (rng.uniform(1.1, 1.5) if index % 8 == 3 else rng.uniform(0.1, 0.9))
        end = min(created + limit * used, now - timedelta(minutes=5))
        agent = agents[index % len(agents)]
        ticket.assignee = agent
        ticket.status = Ticket.Status.IN_PROGRESS
        if not is_open:
            ticket.status, ticket.resolved_at, ticket.resolution = Ticket.Status.RESOLVED, end, solution
        ticket.save()

        def at(share):
            return created + (end - created) * share

        events.append(TicketEvent(ticket=ticket, actor=agent, action="CLAIMED", new_value=str(agent), created_at=at(0.1)))
        if priority != Ticket.Priority.MEDIUM:
            events.append(TicketEvent(ticket=ticket, actor=agent, action="PRIORITY", old_value="Orta",
                                      new_value=ticket.get_priority_display(), created_at=at(0.15)))
        if index % 3 == 0:
            comments.append(TicketComment(ticket=ticket, author=agent, body=QUESTIONS[index % 9 // 3], created_at=at(0.3)))
        if index % 4 == 1:
            comments.append(TicketComment(ticket=ticket, author=agent, body=INTERNAL[index % 3], is_internal=True, created_at=at(0.5)))
        if not is_open:
            events.append(TicketEvent(ticket=ticket, actor=agent, action="RESOLVED", new_value=solution, created_at=end))

    TicketEvent.objects.bulk_create(events)
    TicketComment.objects.bulk_create(comments)
