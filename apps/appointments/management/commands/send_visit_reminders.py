from django.core.management.base import BaseCommand

from apps.appointments.services import send_reminders


class Command(BaseCommand):
    help = "Envia lembretes (e-mail/WhatsApp) das visitas confirmadas nas próximas horas. Agende a cada hora."

    def handle(self, *args, **options):
        sent = send_reminders()
        self.stdout.write(self.style.SUCCESS(f"{sent} lembrete(s) enviado(s)."))
