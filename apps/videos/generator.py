"""Gerador de vídeo vertical (720×1280) a partir das fotos do imóvel.

Independente do Django: recebe imagens PIL e textos, devolve os bytes do MP4 e da capa (JPEG).
Usa Pillow para desenhar cada quadro e o ffmpeg (pacote imageio-ffmpeg ou ffmpeg do sistema) para codificar.
"""
from __future__ import annotations

import io
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageStat

W, H = 720, 1280
FPS = 24
INTRO_S, PHOTO_S, FADE_S, OUTRO_S = 2.4, 2.7, 0.45, 3.2
MAX_PHOTOS = 7

NAVY = (11, 31, 58)
NAVY_DARK = (6, 18, 36)
GOLD = (201, 162, 75)
GOLD_LIGHT = (217, 184, 102)
WHITE = (255, 255, 255)


@dataclass
class VideoSpec:
    photos: list[Image.Image]
    headline: str
    highlights: list[str]
    purpose: str            # "À VENDA" / "PARA ALUGAR"
    price: str              # "R$ 837.000" / "R$ 3.500/mês"
    code: str
    specs: str              # "3 quartos • 2 vagas • 136 m²"
    location: str           # "Centro, Valinhos/SP"
    broker: str = ""
    contact: str = ""
    url: str = ""
    brand: str = "SEU SONHO IMOBILIÁRIO"
    slogan: str = "Encontre seu lugar. Realize seu sonho."
    extras: dict = field(default_factory=dict)


# --------------------------------------------------------------------------- utilidades
def ffmpeg_path() -> str:
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        exe = shutil.which("ffmpeg")
        if not exe:
            raise RuntimeError("ffmpeg não encontrado (instale imageio-ffmpeg).")
        return exe


_FONT_CACHE: dict[int, ImageFont.FreeTypeFont] = {}


def font(size: int):
    if size not in _FONT_CACHE:
        for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                     "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"):
            if os.path.exists(path):
                _FONT_CACHE[size] = ImageFont.truetype(path, size)
                break
        else:
            _FONT_CACHE[size] = ImageFont.load_default(size=size)
    return _FONT_CACHE[size]


def photo_score(img: Image.Image) -> float:
    """Pontua a foto: nitidez (bordas), exposição equilibrada e resolução."""
    small = img.convert("L").copy()
    small.thumbnail((320, 320))
    edges = ImageStat.Stat(small.filter(ImageFilter.FIND_EDGES)).mean[0]
    brightness = ImageStat.Stat(small).mean[0]
    exposure = 1 - min(abs(brightness - 128) / 128, 1)
    resolution = min(img.width * img.height / (1600 * 1000), 1)
    return edges * 0.6 + exposure * 30 + resolution * 10


def select_photos(photos: list[Image.Image], limit: int = MAX_PHOTOS) -> list[Image.Image]:
    """Mantém a capa em primeiro e escolhe as melhores fotos restantes."""
    if len(photos) <= 1:
        return photos
    cover, rest = photos[0], photos[1:]
    ranked = sorted(rest, key=photo_score, reverse=True)
    return [cover] + ranked[: limit - 1]


def cover_fit(img: Image.Image, w: int, h: int) -> Image.Image:
    return ImageOps.fit(img.convert("RGB"), (w, h), Image.Resampling.LANCZOS, centering=(0.5, 0.5))


def wrap(draw: ImageDraw.ImageDraw, text: str, fnt, max_w: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = f"{cur} {w}".strip()
        if draw.textlength(test, font=fnt) <= max_w:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def wrap_bullets(draw: ImageDraw.ImageDraw, text: str, fnt, max_w: int) -> list[str]:
    """Quebra linhas apenas entre itens separados por " • "."""
    parts, lines, cur = text.split(" • "), [], ""
    for p in parts:
        test = f"{cur} • {p}" if cur else p
        if draw.textlength(test, font=fnt) <= max_w:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = p
    if cur:
        lines.append(cur)
    return lines


def ease(t: float) -> float:
    return t * t * (3 - 2 * t)


def draw_mark(draw: ImageDraw.ImageDraw, x: int, y: int, s: int) -> None:
    """Desenha o símbolo da marca (casa com porta em arco e estrela)."""
    draw.rounded_rectangle([x, y, x + s, y + s], radius=int(s * .26), fill=NAVY)
    k = s / 64
    draw.line([(x + 12 * k, y + 32 * k), (x + 32 * k, y + 15 * k), (x + 52 * k, y + 32 * k)], fill=GOLD_LIGHT,
              width=max(2, int(4.4 * k)), joint="curve")
    draw.line([(x + 18 * k, y + 30 * k), (x + 18 * k, y + 49 * k), (x + 46 * k, y + 49 * k), (x + 46 * k, y + 30 * k)],
              fill=WHITE, width=max(2, int(3 * k)), joint="curve")
    draw.rounded_rectangle([x + 27.5 * k, y + 37 * k, x + 36.5 * k, y + 49 * k], radius=int(4.5 * k), fill=GOLD)
    cx, cy, r = x + 43 * k, y + 16 * k, 5 * k
    draw.polygon([(cx, cy - r), (cx + r * .35, cy - r * .35), (cx + r, cy), (cx + r * .35, cy + r * .35), (cx, cy + r),
                  (cx - r * .35, cy + r * .35), (cx - r, cy), (cx - r * .35, cy - r * .35)], fill=GOLD_LIGHT)


def gradient_overlay(h_px: int, top_alpha: int, bottom_alpha: int) -> Image.Image:
    grad = Image.new("L", (1, h_px))
    for i in range(h_px):
        grad.putpixel((0, i), int(top_alpha + (bottom_alpha - top_alpha) * i / max(1, h_px - 1)))
    return grad.resize((W, h_px))


# --------------------------------------------------------------------------- cenas
class Renderer:
    def __init__(self, spec: VideoSpec):
        self.spec = spec
        self.photos = select_photos(spec.photos)
        # versões maiores para o efeito Ken Burns (zoom/pan suaves)
        self.big = [cover_fit(p, int(W * 1.18), int(H * 1.18)) for p in self.photos]
        self.bottom_shade = Image.new("RGB", (W, 560), NAVY_DARK)
        self.bottom_mask = gradient_overlay(560, 0, 235)
        self.top_shade = Image.new("RGB", (W, 260), NAVY_DARK)
        self.top_mask = gradient_overlay(260, 170, 0)
        bg_src = self.photos[0] if self.photos else Image.new("RGB", (W, H), NAVY)
        self.blur_bg = cover_fit(bg_src, W, H).filter(ImageFilter.GaussianBlur(18))
        self.blur_bg = Image.blend(self.blur_bg, Image.new("RGB", (W, H), NAVY_DARK), 0.62)

    # --- elementos
    def badge(self, img: Image.Image, text: str, xy, fill=GOLD, color=NAVY_DARK, size=26):
        d = ImageDraw.Draw(img)
        f = font(size)
        tw = d.textlength(text, font=f)
        x, y = xy
        d.rounded_rectangle([x, y, x + tw + 32, y + size + 22], radius=12, fill=fill)
        d.text((x + 16, y + 9), text, font=f, fill=color)
        return int(tw + 32)

    def brand_line(self, img: Image.Image, y: int, alpha: float = 1.0):
        d = ImageDraw.Draw(img)
        draw_mark(d, 40, y, 58)
        d.text((112, y + 4), "SEU SONHO", font=font(30), fill=WHITE)
        d.text((113, y + 38), "IMOBILIÁRIO", font=font(15), fill=GOLD_LIGHT)

    def ken_burns(self, idx: int, t: float) -> Image.Image:
        big = self.big[idx]
        bw, bh = big.size
        z = 1.0 - 0.12 * ease(t) if idx % 2 == 0 else 0.88 + 0.12 * ease(t)  # zoom in / out alternados
        cw, ch = int(W * 1.18 * z), int(H * 1.18 * z)
        cw, ch = max(W, min(bw, cw)), max(H, min(bh, ch))
        dirs = [(0.5, 0.5), (0.2, 0.5), (0.8, 0.5), (0.5, 0.3), (0.5, 0.7)]
        fx, fy = dirs[idx % len(dirs)]
        px = (bw - cw) * (fx + (0.5 - fx) * ease(t))
        py = (bh - ch) * (fy + (0.5 - fy) * ease(t))
        return big.crop((int(px), int(py), int(px) + cw, int(py) + ch)).resize((W, H), Image.Resampling.BILINEAR)

    # --- cenas completas
    def intro(self, t: float) -> Image.Image:
        s = self.spec
        img = self.blur_bg.copy()
        d = ImageDraw.Draw(img)
        a = ease(min(1, t / 0.35))
        y0 = int(470 + (1 - a) * 40)
        draw_mark(d, W // 2 - 60, y0 - 190, 120)
        self.badge(img, s.purpose, (W // 2 - int(d.textlength(s.purpose, font=font(26)) / 2) - 16, y0 - 40))
        f = font(54)
        lines = wrap(d, s.headline, f, W - 110)[:3]
        y = y0 + 40
        for line in lines:
            lw = d.textlength(line, font=f)
            d.text(((W - lw) / 2, y), line, font=f, fill=WHITE)
            y += 66
        lw = d.textlength(s.location, font=font(28))
        d.text(((W - lw) / 2, y + 16), s.location, font=font(28), fill=GOLD_LIGHT)
        d.text(((W - d.textlength(s.brand, font=font(20))) / 2, H - 110), s.brand, font=font(20), fill=(220, 226, 235))
        return img

    def photo_frame(self, idx: int, t: float) -> Image.Image:
        s = self.spec
        img = self.ken_burns(idx, t)
        img.paste(self.top_shade, (0, 0), self.top_mask)
        img.paste(self.bottom_shade, (0, H - 560), self.bottom_mask)
        d = ImageDraw.Draw(img)
        self.brand_line(img, 44)
        code_w = d.textlength(s.code, font=font(20))
        d.text((W - 40 - code_w, 64), s.code, font=font(20), fill=(230, 235, 242))
        # destaque da cena
        hl = s.highlights[idx % len(s.highlights)] if s.highlights else ""
        # o destaque só aparece fora das transições, para não sobrepor o texto da foto seguinte
        a = ease(min(1, max(0, (t - 0.18) / 0.22)))
        base_y = H - 300 + int((1 - a) * 30)
        if hl and 0.18 < t < 0.82:
            d.rectangle([40, base_y + 4, 46, base_y + 62], fill=GOLD)
            for i, line in enumerate(wrap(d, hl, font(46), W - 120)[:2]):
                d.text((64, base_y + i * 56), line, font=font(46), fill=WHITE)
        self.badge(img, s.price, (40, H - 150), fill=WHITE, color=NAVY, size=34)
        d.text((40, H - 82), s.specs, font=font(22), fill=(225, 230, 238))
        # barra de progresso das fotos
        n = len(self.big)
        seg = (W - 80 - (n - 1) * 8) / n
        for i in range(n):
            x = 40 + i * (seg + 8)
            d.rounded_rectangle([x, 22, x + seg, 27], radius=3, fill=(110, 122, 140) if i > idx else WHITE)
            if i == idx:
                d.rounded_rectangle([x, 22, x + seg * t, 27], radius=3, fill=GOLD)
        return img

    def outro(self, t: float) -> Image.Image:
        s = self.spec
        img = Image.new("RGB", (W, H), NAVY)
        d = ImageDraw.Draw(img)
        # moldura decorativa
        d.ellipse([W - 260, -200, W + 200, 260], outline=(40, 62, 95), width=40)
        a = ease(min(1, t / 0.4))
        y = int(250 + (1 - a) * 30)
        draw_mark(d, 40, y, 92)
        d.text((150, y + 8), "SEU SONHO", font=font(44), fill=WHITE)
        d.text((152, y + 60), "IMOBILIÁRIO", font=font(20), fill=GOLD_LIGHT)
        y += 160
        self.badge(img, s.purpose, (40, y))
        y += 80
        d.text((40, y), s.price, font=font(64), fill=WHITE)
        y += 90
        for line in wrap_bullets(d, s.specs, font(28), W - 80)[:3]:
            d.text((40, y), line, font=font(28), fill=(220, 226, 235))
            y += 40
        d.text((40, y + 6), s.location, font=font(28), fill=GOLD_LIGHT)
        y += 90
        d.line([(40, y), (W - 40, y)], fill=(40, 62, 95), width=2)
        y += 30
        if s.broker:
            d.text((40, y), "Fale com", font=font(22), fill=(170, 182, 200))
            d.text((40, y + 32), s.broker, font=font(34), fill=WHITE)
            y += 84
        if s.contact:
            d.text((40, y), f"WhatsApp {s.contact}", font=font(30), fill=GOLD_LIGHT)
            y += 56
        d.text((40, y), f"Código {s.code}", font=font(24), fill=(200, 208, 220))
        if s.url:
            uw = d.textlength(s.url, font=font(22))
            d.rounded_rectangle([40, H - 170, 40 + uw + 40, H - 118], radius=14, fill=GOLD)
            d.text((60, H - 157), s.url, font=font(22), fill=NAVY_DARK)
        d.text((40, H - 90), s.slogan, font=font(22), fill=(170, 182, 200))
        return img

    # --- linha do tempo
    def timeline(self):
        scenes = [("intro", None, INTRO_S)] + [("photo", i, PHOTO_S) for i in range(len(self.big))] + \
                 [("outro", None, OUTRO_S)]
        return scenes

    def render_scene(self, kind, idx, t):
        if kind == "intro":
            return self.intro(t)
        if kind == "outro":
            return self.outro(t)
        return self.photo_frame(idx, t)

    def frames(self):
        scenes = self.timeline()
        fade_n = int(FADE_S * FPS)
        prev_tail = None
        for si, (kind, idx, dur) in enumerate(scenes):
            n = int(dur * FPS)
            for f in range(n):
                frame = self.render_scene(kind, idx, f / max(1, n - 1))
                if prev_tail is not None and f < fade_n:
                    frame = Image.blend(prev_tail[f], frame, (f + 1) / (fade_n + 1))
                if si < len(scenes) - 1 and f >= n - fade_n:
                    # guarda o final da cena para o cross-fade com a próxima (não emite estes quadros)
                    if f == n - fade_n:
                        tail = []
                    tail.append(frame)
                    continue
                yield frame
            prev_tail = tail if si < len(scenes) - 1 else None

    @property
    def duration(self) -> float:
        return sum(d for _, _, d in self.timeline()) - FADE_S * (len(self.timeline()) - 1)


def render(spec: VideoSpec, crf: int = 27) -> tuple[bytes, bytes, float, int]:
    """Gera o vídeo. Retorna (mp4, jpeg_capa, duração_em_s, fotos_usadas)."""
    if not spec.photos:
        raise ValueError("O imóvel não tem fotos para gerar o vídeo.")
    r = Renderer(spec)
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "video.mp4")
        cmd = [ffmpeg_path(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
               "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf),
               "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        poster = None
        try:
            for i, frame in enumerate(r.frames()):
                if i == int(INTRO_S * FPS) + 12:
                    buf = io.BytesIO()
                    frame.save(buf, "JPEG", quality=85)
                    poster = buf.getvalue()
                proc.stdin.write(frame.tobytes())
            proc.stdin.close()
        except BrokenPipeError:
            pass
        err = proc.stderr.read().decode("utf-8", "ignore")
        if proc.wait() != 0:
            raise RuntimeError(f"ffmpeg falhou: {err[:500]}")
        with open(out, "rb") as fh:
            data = fh.read()
    if poster is None:
        buf = io.BytesIO()
        r.intro(1).save(buf, "JPEG", quality=85)
        poster = buf.getvalue()
    return data, poster, r.duration, len(r.big)
