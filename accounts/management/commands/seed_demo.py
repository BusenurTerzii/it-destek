from django.core.management.base import BaseCommand

from accounts import demo


class Command(BaseCommand):
    help = "Demo verisini siler ve baştan oluşturur. Gerçek kullanıcıların verisine dokunmaz."

    def handle(self, *args, **options):
        demo.seed()
        if options["verbosity"]:
            self.stdout.write("Demo verisi hazır.")
