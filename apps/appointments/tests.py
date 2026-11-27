import datetime as dt

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.core.testing import make_broker, make_property, next_business_day
from apps.crm.models import Opportunity

from . import services
from .models import Appointment


class AvailabilityTests(TestCase):
    def setUp(self):
        self.broker = make_broker()
        self.prop = make_property(broker=self.broker)
        self.day = next_business_day()

    def book(self, hour=10, **kw):
        data = dict(property=self.prop, name="Cliente Teste", phone="(19) 99999-1234", email="cli@teste.com",
                    date=self.day, time=dt.time(hour, 0))
        data.update(kw)
        return services.create_appointment(**data)

    def test_creates_client_and_opportunity(self):
        appt = self.book()
        self.assertEqual(appt.status, Appointment.Status.PENDING)
        self.assertEqual(appt.broker, self.broker)
        self.assertIsNotNone(appt.client)
        opp = Opportunity.objects.get(client=appt.client)
        self.assertEqual(opp.stage, Opportunity.Stage.VISIT_SCHEDULED)

    def test_no_double_booking(self):
        self.book(10)
        with self.assertRaises(ValidationError):
            self.book(10, email="outro@teste.com", phone="(19) 98888-0000")

    def test_duplicate_request_same_person(self):
        self.book(10)
        with self.assertRaises(ValidationError):
            self.book(14)  # mesma pessoa, mesmo imóvel, mesma data

    def test_slots_exclude_booked(self):
        before = services.available_slots(self.broker, self.day)
        self.assertIn("10:00", before)
        self.book(10)
        after = services.available_slots(self.broker, self.day)
        self.assertNotIn("10:00", after)
        self.assertIn("11:00", after)

    def test_outside_business_hours(self):
        with self.assertRaises(ValidationError):
            self.book(22)

    def test_time_off(self):
        from django.utils import timezone

        from apps.brokers.models import BrokerTimeOff

        start = timezone.make_aware(dt.datetime.combine(self.day, dt.time(8)))
        BrokerTimeOff.objects.create(broker=self.broker, start=start, end=start + dt.timedelta(hours=10))
        self.assertEqual(services.available_slots(self.broker, self.day), [])

    def test_reschedule_and_cancel_free_slot(self):
        appt = self.book(10)
        services.reschedule(appt, self.day, dt.time(15, 0))
        self.assertEqual(appt.status, Appointment.Status.RESCHEDULED)
        self.assertIn("10:00", services.available_slots(self.broker, self.day))
        services.change_status(appt, Appointment.Status.CANCELED, note="teste")
        self.assertIn("15:00", services.available_slots(self.broker, self.day))

    def test_done_advances_funnel(self):
        appt = self.book(10)
        services.change_status(appt, Appointment.Status.DONE)
        self.assertEqual(Opportunity.objects.get(client=appt.client).stage, Opportunity.Stage.VISIT_DONE)


class PublicScheduleTests(TestCase):
    def test_schedule_flow(self):
        prop = make_property()
        day = next_business_day()
        slots = self.client.get(reverse("website:visit_slots", args=[prop.code]), {"date": day.isoformat()}).json()
        self.assertTrue(slots["slots"])
        response = self.client.post(reverse("website:schedule_visit", args=[prop.code]), {
            "name": "Ana Teste", "phone": "(19) 99999-4321", "email": "ana@teste.com", "date": day.isoformat(),
            "time": slots["slots"][0], "notes": "", "consent": "on", "website": "",
        })
        self.assertRedirects(response, reverse("website:visit_success", args=[prop.code]))
        self.assertEqual(Appointment.objects.filter(property=prop).count(), 1)

    def test_api_create_and_slots(self):
        prop = make_property()
        day = next_business_day()
        r = self.client.get("/api/v1/visitas/horarios/", {"imovel": prop.code, "data": day.isoformat()})
        self.assertEqual(r.status_code, 200)
        r = self.client.post("/api/v1/visitas/", {"property_code": prop.code, "name": "API", "phone": "19999990000",
                                                  "date": day.isoformat(), "time": "09:00", "consent": True},
                             content_type="application/json")
        self.assertEqual(r.status_code, 201, r.content)


class PanelActionTests(TestCase):
    def test_broker_confirms(self):
        broker = make_broker()
        prop = make_property(broker=broker)
        appt = services.create_appointment(property=prop, name="X", phone="(19) 99999-0001", date=next_business_day(),
                                           time=dt.time(9, 0))
        self.client.force_login(broker.user)
        self.client.post(reverse("panel_appointments:action", args=[appt.pk, "confirm"]))
        appt.refresh_from_db()
        self.assertEqual(appt.status, Appointment.Status.CONFIRMED)
        self.assertEqual(self.client.get(reverse("panel_appointments:events")).status_code, 200)

    def test_other_broker_cannot_act(self):
        prop = make_property()
        appt = services.create_appointment(property=prop, name="X", phone="(19) 99999-0001", date=next_business_day(),
                                           time=dt.time(9, 0))
        intruder = make_broker()
        self.client.force_login(intruder.user)
        response = self.client.post(reverse("panel_appointments:action", args=[appt.pk, "confirm"]))
        self.assertEqual(response.status_code, 404)

    def test_reminders(self):
        from django.utils import timezone

        prop = make_property()
        now = timezone.now()
        target = timezone.localtime(now + dt.timedelta(hours=20))
        Appointment.objects.create(property=prop, broker=prop.broker, name="Y", phone="19999990000",
                                   email="y@teste.com", date=target.date(), time=target.time().replace(microsecond=0),
                                   status=Appointment.Status.CONFIRMED)
        self.assertEqual(services.send_reminders(now), 1)
        self.assertEqual(services.send_reminders(now), 0)  # não envia duas vezes
