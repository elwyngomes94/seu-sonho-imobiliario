"""Popula o sistema com dados de demonstração realistas.

    python manage.py seed_demo            # cria os dados (se ainda não existirem)
    python manage.py seed_demo --reset    # APAGA imóveis, clientes, visitas etc. e recria (pede confirmação)

As fotografias são ilustrações geradas automaticamente — substitua por fotos reais.
"""
from __future__ import annotations

import datetime as dt
import io
import random
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from PIL import Image, ImageDraw, ImageFilter

from apps.appointments.models import Appointment, AppointmentEvent
from apps.brokers.models import Broker, BrokerTimeOff
from apps.clients.models import Client, Favorite
from apps.core.models import SiteSettings, Testimonial
from apps.crm.models import Interaction, Opportunity
from apps.leads.models import BuyIntent, ContactRequest, SellRequest, SellRequestEvent, SellRequestPhoto
from apps.notifications.models import Notification
from apps.properties.models import Feature, Owner, Property, PropertyPhoto
from apps.proposals.models import Proposal, ProposalEvent

User = get_user_model()
DEMO_DOMAIN = "seusonhoimobiliario.com.br"

FEATURES = [
    ("Churrasqueira", "fire"), ("Academia", "bicycle"), ("Portaria 24h", "shield-check"), ("Elevador", "arrow-down-up"),
    ("Varanda gourmet", "cup-hot"), ("Ar-condicionado", "snow"), ("Playground", "balloon"), ("Salão de festas", "music-note-beamed"),
    ("Jardim", "flower1"), ("Aceita pet", "heart"), ("Energia solar", "sun"), ("Closet", "handbag"), ("Home office", "laptop"),
    ("Lareira", "fire"), ("Quadra esportiva", "trophy"), ("Espaço gourmet", "egg-fried"),
]

LOCATIONS = [
    ("Campinas", "SP", ["Cambuí", "Taquaral", "Nova Campinas", "Barão Geraldo", "Gramado", "Jardim Chapadão", "Centro"]),
    ("Valinhos", "SP", ["Centro", "Vila Capuava", "Jardim Paiquerê"]),
    ("Vinhedo", "SP", ["Centro", "Santa Cândida"]),
]

BROKERS = [
    ("Ana Paula Ribeiro", "123456-F", "Alto padrão, Condomínios fechados", "Campinas — Nova Campinas, Gramado e Barão Geraldo"),
    ("Carlos Eduardo Mendes", "234567-F", "Lançamentos, Investimento", "Campinas — Cambuí, Centro e Taquaral"),
    ("Juliana Costa Lima", "345678-F", "Locação, Apartamentos compactos", "Campinas e Valinhos"),
    ("Rafael Almeida Souza", "456789-F", "Imóveis comerciais, Terrenos, Galpões", "Região Metropolitana de Campinas"),
]

FIRST = ["Mariana", "Pedro", "Fernanda", "Lucas", "Beatriz", "Gustavo", "Camila", "Rodrigo", "Patrícia", "Thiago",
         "Larissa", "Bruno", "Aline", "Felipe", "Renata", "Diego", "Vanessa", "Marcelo"]
LAST = ["Oliveira", "Santos", "Pereira", "Carvalho", "Gomes", "Martins", "Araújo", "Barbosa", "Rocha", "Dias", "Moreira",
        "Teixeira", "Correia", "Nunes"]

PALETTES = [
    {"sky": ((24, 52, 92), (214, 178, 106)), "wall": (236, 230, 220), "accent": (107, 74, 46)},
    {"sky": ((120, 170, 215), (225, 238, 248)), "wall": (245, 245, 240), "accent": (60, 66, 76)},
    {"sky": ((250, 196, 140), (255, 236, 210)), "wall": (226, 216, 200), "accent": (138, 100, 64)},
    {"sky": ((92, 140, 190), (200, 222, 240)), "wall": (210, 214, 220), "accent": (32, 44, 60)},
]


# ----------------------------------------------------------------------------- imagens
def _gradient(img, top, bottom, y0=0, y1=None):
    draw = ImageDraw.Draw(img)
    w, h = img.size
    y1 = y1 or h
    for y in range(y0, y1):
        t = (y - y0) / max(1, (y1 - y0))
        color = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        draw.line([(0, y), (w, y)], fill=color)


def exterior_image(seed: int, w=1600, h=1067) -> bytes:
    rnd = random.Random(seed)
    pal = PALETTES[seed % len(PALETTES)]
    img = Image.new("RGB", (w, h))
    _gradient(img, *pal["sky"], 0, int(h * .7))
    d = ImageDraw.Draw(img)
    d.rectangle([0, int(h * .7), w, h], fill=(70, 110, 70))
    d.rectangle([0, int(h * .86), w, h], fill=(150, 150, 150))
    base_y = int(h * .72)
    x0 = rnd.randint(int(w * .12), int(w * .25))
    width = rnd.randint(int(w * .5), int(w * .66))
    floors = rnd.choice([1, 2, 2])
    fh = int(h * .2)
    glow = (255, 214, 140) if seed % 4 == 0 else (190, 214, 230)
    for f in range(floors):
        top = base_y - fh * (f + 1)
        inset = 0 if f == 0 else rnd.randint(0, int(w * .08))
        d.rectangle([x0 + inset, top, x0 + width - inset // 2, base_y - fh * f], fill=pal["wall"])
        for i in range(rnd.randint(2, 4)):
            wx = x0 + inset + 40 + i * (width // 4)
            d.rectangle([wx, top + 35, wx + width // 6, top + fh - 30], fill=glow)
    roof_top = base_y - fh * floors
    if rnd.random() < .45:
        d.polygon([(x0 - 30, roof_top), (x0 + width // 2, roof_top - int(h * .14)), (x0 + width + 30, roof_top)],
                  fill=pal["accent"])
    else:
        d.rectangle([x0 - 40, roof_top - 18, x0 + width + 40, roof_top], fill=(30, 36, 46))
    d.rectangle([x0 + width - 170, base_y - 170, x0 + width - 90, base_y], fill=pal["accent"])
    for tx in (x0 - 120, x0 + width + 110):
        d.ellipse([tx - 70, base_y - 260, tx + 70, base_y - 40], fill=(40, 90, 60))
        d.rectangle([tx - 8, base_y - 60, tx + 8, base_y], fill=(80, 60, 40))
    if rnd.random() < .4:
        d.rectangle([x0 + 40, int(h * .76), x0 + width - 60, int(h * .84)], fill=(60, 150, 200))
    img = img.filter(ImageFilter.SMOOTH)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=88)
    return buf.getvalue()


def interior_image(seed: int, w=1600, h=1067) -> bytes:
    rnd = random.Random(seed * 7)
    wall = rnd.choice([(238, 234, 226), (226, 230, 236), (240, 232, 220)])
    img = Image.new("RGB", (w, h), wall)
    d = ImageDraw.Draw(img)
    floor = rnd.choice([(150, 112, 78), (190, 170, 150), (120, 120, 125)])
    d.polygon([(0, int(h * .68)), (w, int(h * .68)), (w, h), (0, h)], fill=floor)
    wx = rnd.randint(int(w * .45), int(w * .6))
    d.rectangle([wx, int(h * .14), wx + int(w * .32), int(h * .58)], fill=(170, 205, 232))
    d.line([wx + int(w * .16), int(h * .14), wx + int(w * .16), int(h * .58)], fill=(255, 255, 255), width=10)
    sofa = rnd.choice([(11, 31, 58), (90, 90, 96), (184, 137, 58)])
    d.rounded_rectangle([int(w * .08), int(h * .5), int(w * .42), int(h * .74)], radius=30, fill=sofa)
    d.rectangle([int(w * .2), int(h * .76), int(w * .36), int(h * .8)], fill=(60, 50, 44))
    d.ellipse([int(w * .78), int(h * .4), int(w * .9), int(h * .7)], fill=(60, 110, 70))
    d.rectangle([int(w * .1), int(h * .2), int(w * .3), int(h * .38)], outline=(201, 162, 75), width=8)
    img = img.filter(ImageFilter.SMOOTH)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=86)
    return buf.getvalue()


def avatar_image(name: str, color) -> bytes:
    img = Image.new("RGB", (600, 600), color)
    d = ImageDraw.Draw(img)
    d.ellipse([180, 110, 420, 350], fill=(236, 220, 200))
    d.ellipse([90, 360, 510, 760], fill=(236, 220, 200))
    d.rectangle([0, 520, 600, 600], fill=(201, 162, 75))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=88)
    return buf.getvalue()


# ----------------------------------------------------------------------------- comando
class Command(BaseCommand):
    help = "Cria dados de demonstração (imóveis, corretores, clientes, visitas, propostas...)."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true",
                            help="Apaga TODOS os imóveis, clientes, visitas, propostas e leads antes de criar.")
        parser.add_argument("--yes", action="store_true", help="Não pedir confirmação no --reset.")
        parser.add_argument("--password", default=None, help="Senha dos usuários de demonstração.")

    def handle(self, *args, **opts):
        password = opts["password"] or getattr(settings, "DEMO_PASSWORD", None) or "Sonho@2026"
        if opts["reset"]:
            if not opts["yes"]:
                answer = input("Isto apagará TODOS os imóveis, clientes, visitas, propostas e leads. Digite SIM: ")
                if answer.strip().upper() != "SIM":
                    self.stdout.write("Cancelado.")
                    return
            self._reset()
        elif User.objects.filter(email=f"admin@{DEMO_DOMAIN}").exists():
            self.stdout.write(self.style.WARNING("Dados de demonstração já existem. Use --reset para recriar."))
            return
        rnd = random.Random(2026)
        with transaction.atomic():
            self._site()
            features = self._features()
            admin = self._user(f"admin@{DEMO_DOMAIN}", "Administrador", "Sonho", User.Role.ADMIN, password,
                               superuser=True)
            brokers = self._brokers(password)
            owners = [Owner.objects.create(name=f"{rnd.choice(FIRST)} {rnd.choice(LAST)}",
                                           phone=f"(19) 9{rnd.randint(8000, 9999)}-{rnd.randint(1000, 9999)}",
                                           email=f"proprietario{i}@exemplo.com.br") for i in range(10)]
            props = self._properties(rnd, brokers, owners, features, admin)
            clients = self._clients(rnd, brokers, password)
            self._pipeline(rnd, clients, props, brokers, admin)
            self._leads(rnd, brokers, features)
            self._testimonials()
            BrokerTimeOff.objects.create(broker=brokers[0], start=timezone.now() + dt.timedelta(days=20),
                                         end=timezone.now() + dt.timedelta(days=27), reason="Férias")
        self.stdout.write(self.style.SUCCESS("Dados de demonstração criados!"))
        self.stdout.write(f"  Administrador: admin@{DEMO_DOMAIN}  /  senha: {password}")
        for b in brokers:
            self.stdout.write(f"  Corretor(a):   {b.email}  /  senha: {password}")
        self.stdout.write(f"  Cliente:       cliente@exemplo.com.br  /  senha: {password}")

    # ------------------------------------------------------------------ partes
    def _reset(self):
        self.stdout.write("Removendo dados de demonstração...")
        Notification.objects.all().delete()
        ProposalEvent.objects.all().delete()
        Proposal.objects.all().delete()
        Interaction.objects.all().delete()
        Opportunity.objects.all().delete()
        AppointmentEvent.objects.all().delete()
        Appointment.objects.all().delete()
        Favorite.objects.all().delete()
        BuyIntent.objects.all().delete()
        SellRequest.objects.all().delete()
        ContactRequest.objects.all().delete()
        Client.objects.all().delete()
        for p in PropertyPhoto.objects.all():
            p.delete()
        Property.objects.all().delete()
        Owner.objects.all().delete()
        Broker.objects.all().delete()
        Testimonial.objects.all().delete()
        User.objects.filter(email__endswith=DEMO_DOMAIN).delete()
        User.objects.filter(email="cliente@exemplo.com.br").delete()

    def _site(self):
        s, _ = SiteSettings.objects.get_or_create(pk=1)
        s.company_name = "SEU SONHO IMOBILIÁRIO"
        s.slogan = "Encontre seu lugar. Realize seu sonho."
        s.creci = "J-30.123"
        s.cnpj = "12.345.678/0001-90"
        s.phone = "(19) 3333-4444"
        s.whatsapp = "5519999990000"
        s.email = f"contato@{DEMO_DOMAIN}"
        s.address = "Av. Norte-Sul, 1500 — Sala 801, Cambuí"
        s.city, s.state = "Campinas", "SP"
        s.instagram = "https://instagram.com/seusonhoimobiliario"
        s.facebook = "https://facebook.com/seusonhoimobiliario"
        s.linkedin = "https://linkedin.com/company/seusonhoimobiliario"
        s.about_text = ("Há mais de 15 anos ajudamos famílias e investidores a encontrar o imóvel certo na região de "
                        "Campinas. Unimos corretores especialistas em cada bairro, avaliação criteriosa, fotos "
                        "profissionais e acompanhamento jurídico do primeiro contato à entrega das chaves.")
        s.dpo_name = "Encarregado de Dados"
        s.dpo_email = f"privacidade@{DEMO_DOMAIN}"
        s.save()

    def _features(self):
        return [Feature.objects.get_or_create(name=n, defaults={"icon": i})[0] for n, i in FEATURES]

    def _user(self, email, first, last, role, password, superuser=False):
        user = User.objects.create_user(email=email, password=password, first_name=first, last_name=last, role=role,
                                        is_staff=role == User.Role.ADMIN, is_superuser=superuser,
                                        privacy_accepted_at=timezone.now())
        return user

    def _brokers(self, password):
        colors = [(11, 31, 58), (18, 48, 90), (28, 63, 112), (184, 137, 58)]
        brokers = []
        for i, (name, creci, spec, region) in enumerate(BROKERS):
            first, *rest = name.split()
            email = f"{first.lower()}.{rest[-1].lower()}@{DEMO_DOMAIN}"
            user = self._user(email, first, " ".join(rest), User.Role.BROKER, password)
            b = Broker(user=user, full_name=name, creci=creci, phone=f"(19) 9{9100 + i}-{1000 + i * 111}",
                       whatsapp=f"5519991{i}0{i}{i}00", email=email, specialties=spec, region=region, order=i,
                       can_create_properties=True, can_publish_properties=i == 0,
                       bio=(f"{first} atua há {6 + i * 3} anos no mercado imobiliário da região, com foco em "
                            f"{spec.lower()}. Atendimento próximo, transparente e ágil — do primeiro contato à "
                            "entrega das chaves."))
            b.photo = ContentFile(avatar_image(name, colors[i]), name=f"{first.lower()}.jpg")
            b.save()
            brokers.append(b)
        return brokers

    def _properties(self, rnd, brokers, owners, features, admin):
        templates = [
            ("casa_condominio", "venda", "Casa térrea em condomínio com piscina e área gourmet", (1_250_000, 2_400_000), 4, 3),
            ("apartamento", "venda", "Apartamento com varanda gourmet e vista livre", (520_000, 980_000), 3, 1),
            ("apartamento", "aluguel", "Apartamento mobiliado perto do centro", (2_400, 4_800), 2, 1),
            ("casa", "venda", "Casa ampla com quintal e churrasqueira", (690_000, 1_150_000), 3, 1),
            ("cobertura", "venda", "Cobertura duplex com terraço e piscina privativa", (1_800_000, 3_200_000), 4, 3),
            ("sobrado", "venda", "Sobrado moderno com 3 suítes", (980_000, 1_490_000), 3, 3),
            ("terreno", "venda", "Terreno plano em condomínio fechado", (310_000, 690_000), 0, 0),
            ("sala", "aluguel", "Sala comercial pronta para uso", (2_200, 5_500), 0, 0),
            ("comercial", "venda", "Imóvel comercial em avenida movimentada", (850_000, 1_900_000), 0, 0),
            ("galpao", "aluguel", "Galpão logístico com doca e pé-direito alto", (18_000, 42_000), 0, 0),
            ("casa", "aluguel", "Casa com jardim e espaço pet", (3_800, 7_500), 3, 1),
            ("apartamento", "venda", "Studio compacto ideal para investidor", (290_000, 420_000), 1, 0),
        ]
        statuses = ([Property.Status.PUBLISHED] * 18 + [Property.Status.RESERVED, Property.Status.SOLD,
                    Property.Status.SOLD, Property.Status.RENTED, Property.Status.PENDING, Property.Status.DRAFT])
        props = []
        now = timezone.now()
        for i, status in enumerate(statuses):
            t = templates[i % len(templates)]
            ptype, purpose, title, (lo, hi), beds, suites = t
            city, state, hoods = LOCATIONS[i % 3 if i % 4 else 0]
            hood = rnd.choice(hoods)
            price = Decimal(rnd.randrange(lo, hi, 1000 if purpose == "venda" else 100))
            is_land = ptype in ("terreno",)
            is_comm = ptype in ("sala", "comercial", "galpao")
            total = Decimal(rnd.randint(300, 1200) if is_land or ptype == "galpao" else
                            rnd.randint(45, 140) if ptype in ("apartamento", "sala") else rnd.randint(180, 650))
            built = Decimal(0) if is_land else (total if ptype in ("apartamento", "sala", "cobertura")
                                                else (total * Decimal("0.6")).quantize(Decimal("1")))
            broker = brokers[3] if is_comm or is_land else brokers[i % 3]
            p = Property(
                title=f"{title} — {hood}", property_type=ptype, purpose=purpose, price=price,
                condo_fee=Decimal(rnd.randint(380, 1800)) if ptype in ("apartamento", "cobertura", "casa_condominio") else None,
                iptu=Decimal(rnd.randint(900, 6500)) if purpose == "venda" else None,
                accepts_financing=purpose == "venda" and not is_comm, accepts_exchange=rnd.random() < .25,
                address=rnd.choice(["Rua das Palmeiras", "Av. José de Souza Campos", "Rua Coronel Quirino",
                                    "Rua Barão de Jaguara", "Alameda dos Ipês", "Rua Sampaio Ferraz"]),
                number=str(rnd.randint(10, 2500)), neighborhood=hood, city=city, state=state,
                zipcode=f"13{rnd.randint(0, 999):03d}-{rnd.randint(0, 999):03d}", total_area=total, built_area=built,
                bedrooms=beds, suites=suites, bathrooms=max(1, suites + 1) if beds else (1 if is_comm else 0),
                parking_spaces=0 if is_land else rnd.randint(1, 4), has_pool=ptype in ("casa_condominio", "cobertura") or rnd.random() < .15,
                is_furnished=purpose == "aluguel" and rnd.random() < .5,
                description=(f"{title} no bairro {hood}, em {city}. Imóvel muito bem localizado, próximo a comércio, "
                             "escolas e vias de acesso rápido.\n\nAmbientes amplos e bem iluminados, acabamento de "
                             "qualidade e excelente custo-benefício. Agende sua visita e venha conhecer pessoalmente!"),
                broker=broker, owner=owners[i % len(owners)], status=status, is_featured=i in (0, 4, 5, 1, 8, 10),
                created_by=admin, views_count=rnd.randint(15, 900),
                video_url="https://www.youtube.com/watch?v=ysz5S6PUM-U" if i in (0, 4) else "",
            )
            p.save()
            if not is_land:
                p.features.set(rnd.sample(features, rnd.randint(3, 8)))
            n_photos = 2 if is_land else rnd.randint(4, 6)
            for k in range(n_photos):
                data = exterior_image(i * 10 + k) if k % 2 == 0 else interior_image(i * 10 + k)
                PropertyPhoto.objects.create(property=p, image=ContentFile(data, name=f"foto-{k}.jpg"), order=k,
                                             is_cover=k == 0, caption="Fachada" if k == 0 else "")
            created = now - dt.timedelta(days=rnd.randint(3, 330))
            Property.objects.filter(pk=p.pk).update(created_at=created,
                                                    published_at=created if p.published_at else None)
            props.append(p)
        return props

    def _clients(self, rnd, brokers, password):
        user = self._user("cliente@exemplo.com.br", "Marina", "Duarte", User.Role.CLIENT, password)
        clients = [Client.objects.create(user=user, name="Marina Duarte", email=user.email, phone="(19) 98888-1234",
                                         whatsapp="(19) 98888-1234", broker=brokers[0], consent_at=timezone.now())]
        sources = [s for s, _ in Client.Source.choices]
        for i in range(17):
            name = f"{FIRST[i % len(FIRST)]} {LAST[(i * 3) % len(LAST)]}"
            c = Client.objects.create(
                name=name, email=f"{name.split()[0].lower()}.{i}@exemplo.com.br",
                phone=f"(19) 9{rnd.randint(7000, 9999)}-{rnd.randint(1000, 9999)}",
                interest_type=rnd.choice([Client.Interest.COMPRA, Client.Interest.COMPRA, Client.Interest.ALUGUEL,
                                          Client.Interest.INVESTIMENTO]),
                source=rnd.choice(sources), broker=brokers[i % len(brokers)], city="Campinas",
                consent_at=timezone.now())
            c.whatsapp = c.phone
            c.save()
            Client.objects.filter(pk=c.pk).update(created_at=timezone.now() - dt.timedelta(days=rnd.randint(0, 200)))
            clients.append(c)
        return clients

    def _pipeline(self, rnd, clients, props, brokers, admin):
        public = [p for p in props if p.status in (Property.Status.PUBLISHED, Property.Status.RESERVED)]
        stage_plan = ["new", "new", "first_contact", "first_contact", "interested", "interested", "visit_scheduled",
                      "visit_scheduled", "visit_done", "visit_done", "proposal_sent", "negotiating", "won", "won",
                      "won", "lost", "lost", "interested"]
        today = timezone.localdate()
        used_slots = set()
        for i, c in enumerate(clients):
            prop = public[i % len(public)]
            stage = stage_plan[i % len(stage_plan)]
            opp = Opportunity.objects.create(client=c, broker=c.broker or prop.broker, property=prop, stage=stage,
                                             source=c.source, expected_value=prop.price,
                                             title=f"{c.name} — {prop.code}",
                                             lost_reason="Optou por outro imóvel" if stage == "lost" else "")
            closed = timezone.now() - dt.timedelta(days=rnd.randint(5, 300))
            if stage in ("won", "lost"):
                Opportunity.objects.filter(pk=opp.pk).update(closed_at=closed)
            Interaction.objects.create(client=c, opportunity=opp, broker=opp.broker, kind=Interaction.Kind.WHATSAPP,
                                       description="Primeiro contato pelo WhatsApp. Cliente busca imóvel com 3 quartos.",
                                       created_by=admin)
            if stage in ("visit_scheduled", "visit_done", "proposal_sent", "negotiating", "won"):
                future = stage == "visit_scheduled"
                for _ in range(10):
                    day = today + dt.timedelta(days=rnd.randint(1, 12)) if future else \
                        today - dt.timedelta(days=rnd.randint(2, 60))
                    if day.weekday() == 6:
                        day += dt.timedelta(days=1)
                    hour = rnd.choice([9, 10, 11, 14, 15, 16])
                    key = (prop.broker_id, day, hour)
                    if key not in used_slots:
                        used_slots.add(key)
                        break
                status = Appointment.Status.CONFIRMED if future else Appointment.Status.DONE
                if future and i % 2:
                    status = Appointment.Status.PENDING
                appt = Appointment.objects.create(
                    property=prop, client=c, broker=prop.broker, name=c.name, phone=c.phone, email=c.email,
                    date=day, time=dt.time(hour, 0), status=status,
                    feedback="Gostou da planta e da localização; quer rever com a família." if status == "done" else "")
                AppointmentEvent.objects.create(appointment=appt, status=status, note="Registro de demonstração")
            if stage in ("proposal_sent", "negotiating", "won"):
                offered = (prop.price * Decimal(rnd.choice(["0.9", "0.93", "0.95"]))).quantize(Decimal("1000"))
                status = {"proposal_sent": Proposal.Status.SENT, "negotiating": Proposal.Status.COUNTER,
                          "won": Proposal.Status.ACCEPTED}[stage]
                pr = Proposal.objects.create(
                    property=prop, client=c, broker=prop.broker, opportunity=opp,
                    kind=Proposal.Kind.LOCACAO if prop.is_rent else Proposal.Kind.COMPRA, listed_value=prop.price,
                    offered_value=offered, current_value=(offered + prop.price) / 2 if stage != "proposal_sent" else offered,
                    payment_method=rnd.choice(["Financiamento bancário + FGTS", "À vista", "Entrada + financiamento"]),
                    conditions="Proposta condicionada à aprovação do crédito.", status=status)
                ProposalEvent.objects.create(proposal=pr, status=Proposal.Status.ANALYSIS, side="buyer", value=offered,
                                             note="Proposta registrada.")
                if stage != "proposal_sent":
                    ProposalEvent.objects.create(proposal=pr, status=Proposal.Status.COUNTER, side="owner",
                                                 value=pr.current_value, note="Contraproposta do proprietário.")
                if stage == "won":
                    Proposal.objects.filter(pk=pr.pk).update(closed_at=closed)
        # favoritos da cliente demo
        for p in public[:4]:
            Favorite.objects.get_or_create(user=clients[0].user, property=p)

    def _leads(self, rnd, brokers, features):
        for i, (name, ptype, hood) in enumerate([
            ("Roberto Fagundes", "casa", "Taquaral"), ("Silvia Prado", "apartamento", "Cambuí"),
            ("Henrique Lopes", "terreno", "Barão Geraldo"), ("Cláudia Neves", "sala", "Centro"),
        ]):
            req = SellRequest.objects.create(
                name=name, phone=f"(19) 9{9300 + i}-{2000 + i}", email=f"{name.split()[0].lower()}@exemplo.com.br",
                property_type=ptype, purpose="venda" if i != 3 else "aluguel", address="Rua Exemplo, 100",
                city="Campinas", state="SP", neighborhood=hood, desired_price=Decimal(450_000 + i * 150_000),
                area=Decimal(120 + i * 40), bedrooms=3 if ptype in ("casa", "apartamento") else 0, bathrooms=2,
                description="Imóvel bem conservado, documentação em dia.",
                status=[SellRequest.Status.NEW, SellRequest.Status.ANALYSIS, SellRequest.Status.EVALUATION,
                        SellRequest.Status.NEW][i], broker=brokers[i] if i in (1, 2) else None,
                consent_at=timezone.now())
            SellRequestPhoto.objects.create(request=req, image=ContentFile(exterior_image(900 + i), name="envio.jpg"))
            SellRequestEvent.objects.create(request=req, status=req.status, note="Solicitação recebida pelo site.")
        for i, (name, city, hoods, ptype, lo, hi, beds) in enumerate([
            ("Patrícia Moura", "Campinas", "Cambuí, Taquaral", "apartamento", 450_000, 900_000, 2),
            ("Eduardo Pires", "Campinas", "Nova Campinas, Gramado", "casa_condominio", 1_000_000, 2_500_000, 3),
            ("Letícia Freitas", "Valinhos", "", "", 300_000, 800_000, 2),
            ("André Barros", "Campinas", "Barão Geraldo", "casa", 600_000, 1_200_000, 3),
            ("Sofia Cardoso", "Campinas", "Centro, Cambuí", "apartamento", 1_800, 4_500, 1),
        ]):
            client = Client.objects.create(name=name, email=f"{name.split()[0].lower()}.compra@exemplo.com.br",
                                           phone=f"(19) 9{9500 + i}-{3000 + i}", broker=brokers[i % 3],
                                           interest_type=Client.Interest.COMPRA, consent_at=timezone.now())
            intent = BuyIntent.objects.create(
                name=name, phone=client.phone, email=client.email, city=city, neighborhoods=hoods, property_type=ptype,
                purpose="aluguel" if i == 4 else "venda", min_price=Decimal(lo), max_price=Decimal(hi), bedrooms=beds,
                parking_spaces=1, timeframe=BuyIntent.Timeframe.M3, client=client, broker=client.broker,
                consent_at=timezone.now(), wants_pool=i == 1)
            intent.features.set(rnd.sample(features, 2))
        ContactRequest.objects.create(name="Gabriel Rezende", email="gabriel@exemplo.com.br", phone="(19) 99777-1111",
                                      message="Gostaria de saber se aceitam financiamento.",
                                      property=Property.objects.public().first(), broker=brokers[0])

    def _testimonials(self):
        data = [
            ("Família Andrade", "Comprou uma casa em condomínio em Barão Geraldo",
             "Do primeiro contato à escritura, tudo foi muito transparente. A Ana entendeu exatamente o que "
             "procurávamos e encontrou nossa casa em três semanas."),
            ("Marcos Vinícius", "Vendeu um apartamento no Cambuí",
             "Avaliaram meu imóvel com precisão, fizeram fotos lindas e venderam em menos de dois meses. Recomendo!"),
            ("Juliana e Paulo", "Alugaram um apartamento no Taquaral",
             "Agendamos a visita pelo site e no mesmo dia já tínhamos a confirmação. Atendimento impecável."),
            ("Dr. Ricardo Lemos", "Locou uma sala comercial",
             "O Rafael conhece muito bem o mercado comercial da região. Negociação rápida e segura."),
        ]
        for i, (name, ctx, text) in enumerate(data):
            Testimonial.objects.create(name=name, city=ctx, text=text, rating=5, consent_to_publish=True, order=i)
