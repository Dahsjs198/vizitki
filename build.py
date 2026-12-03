"""Собирает сайты-визитки из одного шаблона.

    python build.py            # все клиенты из clients/, кроме закреплённых
    python build.py hollywood  # только один (закреплённый тоже: если назвать явно)

Новый клиент: скопировать папку clients/_шаблон в clients/<slug>, заполнить client.json.
Закреплённые сайты (уже отправлены клиенту) перечислены в site.json → "locked":
правки шаблона их не меняют, пока не пересобрать их явно по имени.

Данные клиента: clients/<slug>/client.json (+ картинка hero.png рядом).
Готовый сайт:   docs/<slug>/index.html — эту папку раздаёт GitHub Pages.
Адрес сайта (нужен для превью ссылки в WhatsApp) — в site.json: {"base_url": "https://<ник>.github.io/<репо>"}.
"""
import json
import sys
from datetime import date
from pathlib import Path
from urllib.parse import quote, urlparse

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from markupsafe import Markup
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent
CLIENTS = ROOT / "clients"
OUT = ROOT / "docs"
CANVAS = (0xF3, 0xF2, 0xED)  # фон сайта; картинки ниш генерируем на этом же фоне

_SVG = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{}</svg>'
ICONS = {k: _SVG.format(v) for k, v in {
    "message": '<path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z"/>',
    "phone": '<path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"/>',
    "pin": '<path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z"/><circle cx="12" cy="10" r="3"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
    "instagram": '<rect x="2" y="2" width="20" height="20" rx="5" ry="5"/><path d="M16 11.37A4 4 0 1 1 12.63 8 4 4 0 0 1 16 11.37z"/><line x1="17.5" y1="6.5" x2="17.51" y2="6.5"/>',
    "calendar": '<rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>',
    "award": '<circle cx="12" cy="8" r="7"/><polyline points="8.21 13.89 7 23 12 20 17 23 15.79 13.88"/>',
    "smile": '<circle cx="12" cy="12" r="10"/><path d="M8 14s1.5 2 4 2 4-2 4-2"/><line x1="9" y1="9" x2="9.01" y2="9"/><line x1="15" y1="9" x2="15.01" y2="9"/>',
    "tooth": '<path d="M7 3C4.8 3 3 4.8 3 7.2c0 2.3 1 3.5 1.6 5.3.7 2 .9 4.5 1.6 6.6.4 1.2 1.9 1.3 2.4.1l1.2-3.4c.3-.9 1.1-.9 1.4 0l1.2 3.4c.5 1.2 2 1.1 2.4-.1.7-2.1.9-4.6 1.6-6.6.6-1.8 1.6-3 1.6-5.3C21 4.8 19.2 3 17 3c-1.9 0-2.9 1-5 1S8.9 3 7 3z"/>',
    "sparkle": '<path d="M12 3l1.9 5.8L20 10.7l-6.1 1.9L12 18.4l-1.9-5.8L4 10.7l6.1-1.9z"/><path d="M19 17v4M17 19h4"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>',
    "heart": '<path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"/>',
    "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/>',
    "arrow": '<line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/>',
    "check": '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/>',
}.items()}
ICONS["star"] = '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>'
# логотип WhatsApp (Simple Icons, CC0) — узнаётся с первого взгляда, поэтому на всех кнопках записи
ICONS["whatsapp"] = ('<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347m-5.421 7.403h-.004a9.87 9.87 0 0 1-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 0 1-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 0 1 2.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884m8.413-18.297A11.815 11.815 0 0 0 12.05 0C5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.305-1.654a11.882 11.882 0 0 0 5.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 0 0-3.48-8.413Z"/></svg>')


def ru_plural(n, one: str, few: str, many: str) -> str:
    """21 отзыв, 23 отзыва, 125 отзывов."""
    n = abs(int(n))
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def favicon(accent: str, icon: str) -> str:
    inner = ICONS[icon].split(">", 1)[1].rsplit("</svg>", 1)[0]
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><circle cx="16" cy="16" r="16" fill="{accent}"/>'
           f'<g transform="translate(6 6) scale(.8333)" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">{inner}</g></svg>')
    return "data:image/svg+xml," + quote(svg)


def feather(img: Image.Image) -> Image.Image:
    """Плавно растворяет края картинки в фон сайта, чтобы не было видно квадрата."""
    w, h = img.size
    b = int(min(w, h) * 0.07)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rectangle([b, b, w - b, h - b], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(b / 2))
    return Image.composite(img, Image.new("RGB", (w, h), CANVAS), mask)


def cutout(img: Image.Image) -> Image.Image | None:
    """Вырезает объект с ровного фона CANVAS: фон → прозрачный, тень → полупрозрачная.
    Нужно, чтобы карточки карусели могли уходить ЗА объект. None — если фон не ровный."""
    import numpy as np
    from scipy import ndimage

    a = np.asarray(img).astype(np.int16)
    canvas = np.array(CANVAS, dtype=np.int16)
    diff = np.abs(a - canvas).max(axis=2)
    lab, _ = ndimage.label(diff < 4)          # фон генерируется ровным: 99% пикселей отличаются на 0–1
    edge = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    bg = np.isin(lab, edge[edge > 0])
    if bg.mean() < 0.15:
        return None

    lum = a.mean(axis=2)
    chroma = a.max(axis=2) - a.min(axis=2)
    shadowish = ~bg & (chroma < 14) & (lum < canvas.mean() - 2)   # серое и темнее фона
    body = ~bg & ~shadowish
    parts, n = ndimage.label(body)                                  # убираем мелкие островки
    if n > 1:
        sizes = ndimage.sum(body, parts, range(1, n + 1))
        body = np.isin(parts, 1 + np.flatnonzero(sizes >= sizes.max() * 0.02))
    # Крупно заливы не закрываем: на небежевом фоне (мрамор) залитые места видны пятнами.
    # Если белый объект «протёк» бликами в фон, правим маску этой картинки вручную один раз
    # и кладём в папку клиента уже прозрачный PNG (так сделано у hollywood: hero_src.png → hero.png).
    body = ndimage.binary_fill_holes(ndimage.binary_closing(body, iterations=2))
    shadow = ~bg & ~body

    core = ndimage.binary_erosion(body, iterations=1)               # срезаем 1px смешанного с фоном края
    alpha = ndimage.gaussian_filter(core.astype(np.float32), 0.7)
    rgb = a.astype(np.float32)
    # тень = чёрный с прозрачностью; на фоне сайта выглядит как в оригинале
    alpha[shadow] = np.clip((canvas.mean() - lum[shadow]) / canvas.mean(), 0, 1)
    rgb[shadow] = 0
    out = np.dstack([rgb, alpha * 255]).round().clip(0, 255).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def make_marble(n: int = 1024, seed: int = 7, base=(201, 206, 209), vein=(165, 172, 175), light=(232, 236, 238)) -> Image.Image:
    """Бесшовная текстура серого мрамора (повторяется плиткой без стыков).
    Шум строится через FFT, поэтому он периодичен; у прожилок целое число периодов на плитку."""
    import numpy as np

    rng = np.random.default_rng(seed)

    def noise(beta):
        k = np.hypot(np.fft.fftfreq(n)[:, None], np.fft.fftfreq(n)[None, :])
        k[0, 0] = 1
        amp = k ** -beta
        amp[0, 0] = 0
        f = np.fft.ifft2(amp * np.exp(2j * np.pi * rng.random((n, n)))).real
        return (f - f.mean()) / f.std()

    y, x = np.mgrid[0:n, 0:n] / n
    t1, t2, t3, clouds, grain = noise(2.3), noise(1.9), noise(2.1), noise(2.8), noise(0.6)
    fade1, fade2 = (np.clip(0.5 + 0.45 * noise(2.6), 0, 1) for _ in range(2))     # жилы то видны, то тают
    # светлые прожилки (как белые жилы на сером камне вывески): тонкая линия + мягкий ореол
    v1 = np.abs(np.sin(2 * np.pi * (2 * x + 1 * y) + 2.2 * t1 + 0.4 * t2))
    bright = 0.75 * np.exp(-v1 / 0.014) * fade1                 # только тонкая жила, без молочного ореола
    # редкие тёмные прожилки поперёк
    v2 = np.abs(np.sin(2 * np.pi * (1 * x - 2 * y) + 2.6 * t3 + 0.5 * t2))
    dark = (0.4 * np.exp(-v2 / 0.014) + 0.2 * np.exp(-v2 / 0.1)) * fade2
    base, vein, light = (np.array(v, float) for v in (base, vein, light))
    col = base - 8.0 * np.clip(clouds, 0, None)[..., None]                          # облака только темнее, без белёсых пятен
    col = col + (light - col) * np.clip(bright, 0, 1)[..., None]
    col = col + (vein - col) * np.clip(dark, 0, 1)[..., None]
    col += 1.6 * grain[..., None]                                                   # зерно камня
    return Image.fromarray(col.clip(0, 255).astype(np.uint8), "RGB")


def make_ribs(n: int = 960, period: int = 24, seed: int = 3, base=(43, 48, 57)) -> Image.Image:
    """Бесшовная текстура рифлёной панели (как полоса вывески): вертикальные рёбра с тенью и бликом."""
    import numpy as np

    rng = np.random.default_rng(seed)
    x = np.arange(n)
    t = x % period
    prof = 1.05 - 0.09 * t / period                      # свет слева: ребро чуть темнеет к правому краю
    prof[t < 2] = 0.66                                    # тёмная канавка
    prof[(t >= 2) & (t < 3)] = 1.18                       # блик на кромке
    prof *= (1 + 0.025 * rng.standard_normal(n // period))[x // period]   # рёбра чуть разные
    k = np.abs(np.fft.fftfreq(n)); k[0] = 1
    gy = np.fft.ifft(k ** -0.9 * np.exp(2j * np.pi * rng.random(n))).real
    gy = (gy - gy.mean()) / gy.std()                      # мягкие перепады вдоль рёбер (тоже бесшовно)
    col = np.array(base, float)[None, None, :] * prof[None, :, None] * (1 + 0.025 * gy[:, None, None])
    col += 1.4 * rng.standard_normal((n, n, 1))           # зерно
    return Image.fromarray(col.clip(0, 255).astype(np.uint8), "RGB")


def make_circles(n: int = 960, seed: int = 5, count: int = 11, base=(21, 22, 24), line=(69, 72, 77)) -> Image.Image:
    """Бесшовный фон с тонкими большими кругами на тёмном (как фон карточки в 2ГИС)."""
    import random

    rnd = random.Random(seed)
    k = 2                                                 # рисуем в 2× и уменьшаем: ровные линии
    big = Image.new("RGB", (n * k, n * k), base)
    d = ImageDraw.Draw(big)
    for _ in range(count):
        cx, cy = rnd.uniform(0, n), rnd.uniform(0, n)
        r = rnd.uniform(0.22, 0.5) * n
        for ox in (-n, 0, n):                             # копии по краям: плитка без стыков
            for oy in (-n, 0, n):
                x, y = (cx + ox) * k, (cy + oy) * k
                d.ellipse([x - r * k, y - r * k, x + r * k, y + r * k], outline=line, width=3)
    return big.resize((n, n), Image.LANCZOS)


def build_images(src: Path, dst: Path, bg: Image.Image | None = None) -> None:
    src_img = Image.open(src)
    if src_img.mode in ("RGBA", "LA") or "transparency" in src_img.info:
        img = src_img.convert("RGBA")                 # уже вырезана
    else:
        img = cutout(src_img.convert("RGB")) or feather(src_img.convert("RGB")).convert("RGBA")
    hero = img.copy()
    hero.thumbnail((1200, 1200), Image.LANCZOS)
    hero.save(dst / "hero.webp", "WEBP", quality=86, method=6)
    # превью для WhatsApp/Telegram: 1200×630, картинка по центру на фоне сайта
    og = bg.resize((1200, 1200)).crop((0, 285, 1200, 915)) if bg else Image.new("RGB", (1200, 630), CANVAS)
    pic = img.copy()
    pic.thumbnail((630, 630), Image.LANCZOS)
    og.paste(pic, ((1200 - pic.width) // 2, 0), pic)
    og.save(dst / "og.jpg", "JPEG", quality=85, optimize=True)


def is_dark(hex_color: str) -> bool:
    """Тёмный фон страницы (например, чёрный мрамор): шаблон переключает текст на фоне в светлый."""
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b < 110


def map_url(c: dict) -> str:
    """Яндекс-виджет карты: без ключа (2ГИС, CARTO и OSM теперь требуют ключ или блокируют)."""
    br = c["branches"]
    lat = sum(b["lat"] for b in br) / len(br)
    lon = sum(b["lon"] for b in br) / len(br)
    pins = "~".join(f'{b["lon"]},{b["lat"]},pm2dgm' for b in br)
    return f"https://yandex.kz/map-widget/v1/?ll={lon:.6f},{lat:.6f}&z={c.get('map_zoom', 16)}&pt={pins}"


def main(only=None):
    site = json.loads((ROOT / "site.json").read_text(encoding="utf-8")) if (ROOT / "site.json").exists() else {}
    base = (site.get("base_url") or "").rstrip("/")
    env = Environment(loader=FileSystemLoader(ROOT / "template"), autoescape=True, undefined=StrictUndefined)
    env.filters["plural"] = ru_plural
    tpl = env.get_template("index.html")
    OUT.mkdir(exist_ok=True)
    (OUT / ".nojekyll").write_text("", encoding="utf-8")
    # корень опубликованного сайта: нейтральная страница, чужие демо клиентам не показываем
    (OUT / "index.html").write_text(
        '<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8"><meta name="robots" content="noindex">'
        '<meta name="viewport" content="width=device-width, initial-scale=1"><title>Сайты-визитки</title></head>'
        '<body style="margin:0;min-height:100vh;display:grid;place-items:center;background:#F3F2ED;'
        'font:500 18px/1.5 system-ui,sans-serif;color:#132120"><p>Сайты-визитки для бизнеса</p></body></html>',
        encoding="utf-8")

    built = []
    locked = set(site.get("locked", []))
    for cfg in sorted(CLIENTS.glob("*/client.json")):
        if cfg.parent.name.startswith("_"):          # _шаблон: заготовка, а не сайт
            continue
        c = json.loads(cfg.read_text(encoding="utf-8"))
        if only and c["slug"] not in only:
            continue
        if not only and c["slug"] in locked:
            print(f"{c['slug']}: закреплён, не трогаю (пересобрать: python build.py {c['slug']})")
            continue
        dst = OUT / c["slug"]
        dst.mkdir(parents=True, exist_ok=True)
        bg = None
        hexrgb = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
        if c.get("background") == "marble":          # фон-мрамор, как на вывеске клиента
            bg = make_marble(**{k: hexrgb(v) for k, v in c.get("marble", {}).items()})  # base / vein / light
        elif c.get("background") == "ribs":          # рифлёная панель, как полоса вывески
            bg = make_ribs(**{k: hexrgb(v) if isinstance(v, str) else v for k, v in c.get("ribs", {}).items()})  # base, period
        elif c.get("background") == "circles":       # тонкие круги на тёмном, как фон в 2ГИС
            bg = make_circles(**{k: hexrgb(v) if isinstance(v, str) else v for k, v in c.get("circles", {}).items()})
        if bg:
            bg.save(dst / "bg.webp", "WEBP", quality=82, method=6)
        build_images(cfg.parent / c["hero"]["image"], dst, bg)
        # логотип клиента: SVG вставляется прямо в страницу (так в нём работают шрифты страницы)
        logo_svg = Markup((cfg.parent / c["logo_svg"]).read_text(encoding="utf-8")) if c.get("logo_svg") else ""
        page_url = f"{base}/{c['slug']}/" if base else ""
        html = tpl.render(
            c=c, icons=ICONS, year=date.today().year,
            favicon=favicon(c["colors"]["accent"], c["logo_icon"]),
            page_url=page_url, og_image=(page_url + "og.jpg") if base else "",
            map_url=map_url(c), bg_image="bg.webp" if bg else "", logo_svg=logo_svg,
            dark=is_dark(c["colors"].get("canvas", "#F3F2ED")),
        )
        (dst / "index.html").write_text(html, encoding="utf-8")
        built.append((c["slug"], page_url or str(dst / "index.html")))
    for slug, where in built:
        print(f"{slug}: {where}")

    # страница 404: если к ссылке что-то прилипло при копировании (…/dentalika/Тексты), ведём на сайт клиента
    slugs = sorted((d.name for d in OUT.iterdir() if (d / "index.html").exists()), key=len, reverse=True)
    root = urlparse(base).path.rstrip("/") if base else ""
    (OUT / "404.html").write_text(
        '<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8"><meta name="robots" content="noindex">'
        '<meta name="viewport" content="width=device-width, initial-scale=1"><title>Страница не найдена</title><script>'
        '(function(){var slugs=' + json.dumps(slugs) + ',root=' + json.dumps(root) + ';'
        'var rest=decodeURIComponent(location.pathname).slice(root.length).replace(/^[/]+/,"").toLowerCase();'
        'for(var i=0;i<slugs.length;i++){if(rest.indexOf(slugs[i])===0){location.replace(root+"/"+slugs[i]+"/");return}}})();'
        '</script></head><body style="margin:0;min-height:100vh;display:grid;place-items:center;background:#F3F2ED;'
        'font:500 18px/1.5 system-ui,sans-serif;color:#132120"><p>Страница не найдена</p></body></html>',
        encoding="utf-8")

    # локальный список всех собранных сайтов (не публикуется: лежит вне docs/)
    items = "".join(
        f'<li><a href="docs/{d.name}/index.html">{d.name}</a></li>'
        for d in sorted(OUT.iterdir()) if (d / "index.html").exists())
    (ROOT / "ОТКРЫТЬ_САЙТЫ.html").write_text(
        '<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8"><title>Собранные сайты</title></head>'
        '<body style="font:18px/1.8 system-ui,sans-serif;padding:40px;background:#F3F2ED;color:#132120">'
        f'<h1 style="font-size:24px">Собранные сайты</h1><ul>{items}</ul></body></html>', encoding="utf-8")


if __name__ == "__main__":
    main(set(sys.argv[1:]) or None)
