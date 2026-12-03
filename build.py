"""Собирает сайты-визитки из одного шаблона.

    python build.py            # все клиенты из clients/
    python build.py hollywood  # только один

Данные клиента: clients/<slug>/client.json (+ картинка hero.png рядом).
Готовый сайт:   docs/<slug>/index.html — эту папку раздаёт GitHub Pages.
Адрес сайта (нужен для превью ссылки в WhatsApp) — в site.json: {"base_url": "https://<ник>.github.io/<репо>"}.
"""
import json
import sys
from datetime import date
from pathlib import Path
from urllib.parse import quote

from jinja2 import Environment, FileSystemLoader, StrictUndefined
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
    lab, _ = ndimage.label(diff < 12)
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
    # светлые края объекта (белые зубы у края) похожи на фон и «протекают» внутрь —
    # закрываем такие заливы крупной морфологической операцией и заполняем дыры
    r = max(3, int(min(body.shape) * 0.08))
    padded = np.pad(body, r + 1)
    grown = ndimage.distance_transform_edt(~padded) <= r            # расширили на r
    closed = ndimage.distance_transform_edt(grown) > r              # и сузили обратно
    body = ndimage.binary_fill_holes(closed[r + 1:-r - 1, r + 1:-r - 1] | body)
    shadow = ~bg & ~body

    alpha = ndimage.gaussian_filter(body.astype(np.float32), 0.6)
    rgb = a.astype(np.float32)
    # тень = чёрный с прозрачностью; на фоне сайта выглядит как в оригинале
    alpha[shadow] = np.clip((canvas.mean() - lum[shadow]) / canvas.mean(), 0, 1)
    rgb[shadow] = 0
    out = np.dstack([rgb, alpha * 255]).round().clip(0, 255).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def build_images(src: Path, dst: Path) -> None:
    src_img = Image.open(src)
    if src_img.mode in ("RGBA", "LA") or "transparency" in src_img.info:
        img = src_img.convert("RGBA")                 # уже вырезана
    else:
        img = cutout(src_img.convert("RGB")) or feather(src_img.convert("RGB")).convert("RGBA")
    hero = img.copy()
    hero.thumbnail((1200, 1200), Image.LANCZOS)
    hero.save(dst / "hero.webp", "WEBP", quality=86, method=6)
    # превью для WhatsApp/Telegram: 1200×630, картинка по центру на фоне сайта
    og = Image.new("RGB", (1200, 630), CANVAS)
    pic = img.copy()
    pic.thumbnail((630, 630), Image.LANCZOS)
    og.paste(pic, ((1200 - pic.width) // 2, 0), pic)
    og.save(dst / "og.jpg", "JPEG", quality=85, optimize=True)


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
    for cfg in sorted(CLIENTS.glob("*/client.json")):
        c = json.loads(cfg.read_text(encoding="utf-8"))
        if only and c["slug"] not in only:
            continue
        dst = OUT / c["slug"]
        dst.mkdir(parents=True, exist_ok=True)
        build_images(cfg.parent / c["hero"]["image"], dst)
        page_url = f"{base}/{c['slug']}/" if base else ""
        html = tpl.render(
            c=c, icons=ICONS, year=date.today().year,
            favicon=favicon(c["colors"]["accent"], c["logo_icon"]),
            page_url=page_url, og_image=(page_url + "og.jpg") if base else "",
            map_url=map_url(c),
        )
        (dst / "index.html").write_text(html, encoding="utf-8")
        built.append((c["slug"], page_url or str(dst / "index.html")))
    for slug, where in built:
        print(f"{slug}: {where}")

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
