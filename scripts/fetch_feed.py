#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""يجيب آخر فيديوهات قناة تلاوات السكينة من يوتيوب (RSS) ويضيف الجديد في data/auto-clips.json.

بيشتغل من GitHub Actions كل يوم، ومن غير أي مفتاح API أو حساب.
"""
import io
import json
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FEED = "https://www.youtube.com/feeds/videos.xml?channel_id=UCvbLZiKET8Tq79ei_IM-aeg"
AUTO = os.path.join(ROOT, "data", "auto-clips.json")
CURATED = os.path.join(ROOT, "data", "clips.ts")
PHOTOS = os.path.join(ROOT, "assets", "photos")

# أسماء السور بالعربي (بدون تشكيل) — للمطابقة مع عنوان الفيديو.
NAMES = """الفاتحة البقرة آل عمران النساء المائدة الأنعام الأعراف الأنفال التوبة يونس هود يوسف الرعد
إبراهيم الحجر النحل الإسراء الكهف مريم طه الأنبياء الحج المؤمنون النور الفرقان الشعراء النمل القصص
العنكبوت الروم لقمان السجدة الأحزاب سبأ فاطر يس الصافات ص الزمر غافر فصلت الشورى الزخرف الدخان
الجاثية الأحقاف محمد الفتح الحجرات ق الذاريات الطور النجم القمر الرحمن الواقعة الحديد المجادلة الحشر
الممتحنة الصف الجمعة المنافقون التغابن الطلاق التحريم الملك القلم الحاقة المعارج نوح الجن المزمل المدثر
القيامة الإنسان المرسلات النبأ النازعات عبس التكوير الانفطار المطففين الانشقاق البروج الطارق الأعلى
الغاشية الفجر البلد الشمس الليل الضحى الشرح التين العلق القدر البينة الزلزلة العاديات القارعة التكاثر
العصر الهمزة الفيل قريش الماعون الكوثر الكافرون النصر المسد الإخلاص الفلق الناس""".split()

# أسماء بديلة شائعة في العناوين
ALIASES = {
    "ال عمران": 3, "الأنبياء": 21, "الإسراء": 17, "بني إسرائيل": 17, "الطور": 52,
    "الشرح": 94, "الانشراح": 94, "المسد": 111, "تبت": 111, "الإخلاص": 112,
    "المؤمنون": 23, "المؤمنونون": 23, "غافر": 40, "المؤمن": 40, "فصلت": 41,
    "السجدة": 32, "لقمان": 31, "الزمر": 39, "الذاريات": 51, "الرحمن": 55,
    "الملك": 67, "المزمل": 73, "المدثر": 74, "القيامة": 75, "الإنسان": 76,
    "الدهر": 76, "المرسلات": 77, "النبأ": 78, "النازعات": 79, "عبس": 80,
    "التكوير": 81, "الانفطار": 82, "المطففين": 83, "الانشقاق": 84, "البروج": 85,
    "الطارق": 86, "الأعلى": 87, "الغاشية": 88, "الفجر": 89, "البلد": 90,
    "الشمس": 91, "الليل": 92, "الضحى": 93, "التين": 95, "العلق": 96,
    "القدر": 97, "البينة": 98, "الزلزلة": 99, "العاديات": 100, "القارعة": 101,
    "التكاثر": 102, "العصر": 103, "الهمزة": 104, "الفيل": 105, "قريش": 106,
    "الماعون": 107, "الكوثر": 108, "الكافرون": 109, "النصر": 110, "الفلق": 113,
    "الناس": 114, "الفاتحة": 1, "البقرة": 2, "النساء": 4, "المائدة": 5,
    "الأنعام": 6, "الأعراف": 7, "الأنفال": 8, "التوبة": 9, "يونس": 10,
    "هود": 11, "يوسف": 12, "الرعد": 13, "إبراهيم": 14, "الحجر": 15,
    "النحل": 16, "الكهف": 18, "مريم": 19, "طه": 20, "الحج": 22,
    "النور": 24, "الفرقان": 25, "الشعراء": 26, "النمل": 27, "القصص": 28,
    "العنكبوت": 29, "الروم": 30, "الأحزاب": 33, "سبأ": 34, "فاطر": 35,
    "يس": 36, "الصافات": 37, "ص": 38, "الشورى": 42, "الزخرف": 43,
    "الدخان": 44, "الجاثية": 45, "الأحقاف": 46, "محمد": 47, "الفتح": 48,
    "الحجرات": 49, "ق": 50, "النجم": 53, "القمر": 54, "الواقعة": 56,
    "الحديد": 57, "المجادلة": 58, "الحشر": 59, "الممتحنة": 60, "الصف": 61,
    "الجمعة": 62, "المنافقون": 63, "التغابن": 64, "الطلاق": 65, "التحريم": 66,
    "القلم": 68, "الحاقة": 69, "المعارج": 70, "نوح": 71, "الجن": 72,
}

DIACRITICS = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")


def norm(text):
    t = DIACRITICS.sub("", text)
    t = re.sub(r"[أإآٱ]", "ا", t).replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


NAME_TO_N = {}
for i, name in enumerate(NAMES, start=1):
    NAME_TO_N[norm(name)] = i
for k, v in ALIASES.items():
    NAME_TO_N[norm(k)] = v
# «سورة X» في العنوان هي الإشارة الأقوى
SURAH_HINT = re.compile(r"سوره\s+([^\s|#]+)")


def surah_from_title(title):
    t = norm(title)
    m = SURAH_HINT.search(t)
    if m and m.group(1) in NAME_TO_N:
        return NAME_TO_N[m.group(1)]
    # أطول اسم موجود في العنوان
    best = 0
    for name, n in NAME_TO_N.items():
        if len(name) > 2 and name in t and len(name) > len(NAME_TO_N.get(str(best), "")):
            best = n
    return best


def label_from_title(title):
    head = re.split(r"[|｜]", title)[0]
    head = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]", "", head)
    head = head.replace("#shorts", "").strip(" -–—")
    return head.strip() or title[:60]


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "tilawat-sakinah-site/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8")


def parse_feed(xml):
    out = []
    for entry in re.findall(r"<entry>(.*?)</entry>", xml, re.S):
        vid = re.search(r"<yt:videoId>([^<]+)</yt:videoId>", entry)
        title = re.search(r"<title>(.*?)</title>", entry, re.S)
        pub = re.search(r"<published>([^<]+)</published>", entry)
        if not vid or not title:
            continue
        import html as _html
        out.append({
            "id": vid.group(1).strip(),
            "title": _html.unescape(title.group(1)).strip(),
            "published": pub.group(1) if pub else "",
        })
    return out


def curated_ids():
    raw = io.open(CURATED, encoding="utf-8").read()
    return set(re.findall(r'id: "([^"]+)"', raw))


def make_thumb(vid):
    """صورة مصغّرة 9:16 زي الباقي."""
    path = os.path.join(PHOTOS, f"{vid}.jpg")
    if os.path.exists(path):
        return True
    try:
        from PIL import Image
        import io as _io
        data = urllib.request.urlopen(
            urllib.request.Request(f"https://i.ytimg.com/vi/{vid}/maxresdefault.jpg",
                                   headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read()
        im = Image.open(_io.BytesIO(data)).convert("RGB")
        w, h = im.size
        target = 9 / 16
        if w / h > target:            # أعرض من اللازم: نقصّ من الجانبين
            nw = int(h * target)
            im = im.crop(((w - nw) // 2, 0, (w + nw) // 2, h))
        else:
            nh = int(w / target)
            im = im.crop((0, max(0, (h - nh) // 2), w, max(0, (h - nh) // 2) + nh))
        im.resize((360, 640), Image.LANCZOS).save(path, quality=82, optimize=True)
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"thumb failed {vid}: {exc}", file=sys.stderr)
        return False


PLAYLIST_FEED = "https://www.youtube.com/feeds/videos.xml?playlist_id=UUvbLZiKET8Tq79ei_IM-aeg"


def main(dry_run=False):
    entries = parse_feed(fetch(FEED))
    try:                                   # مصدر تاني لنفس النافذة، لو الأول وقع
        seen_ids = {e["id"] for e in entries}
        for e in parse_feed(fetch(PLAYLIST_FEED)):
            if e["id"] not in seen_ids:
                entries.append(e)
    except Exception as exc:  # noqa: BLE001
        print(f"playlist feed skipped: {exc}", file=sys.stderr)
    known = curated_ids()
    prev = {"clips": []}
    if os.path.exists(AUTO):
        prev = json.load(io.open(AUTO, encoding="utf-8"))
    prev_ids = set(prev.get("seen", [])) | {c["id"] for c in prev.get("clips", [])}

    rows = []
    for e in entries:
        s = surah_from_title(e["title"])
        row = {"id": e["id"], "s": s, "label": label_from_title(e["title"]),
               "kind": "auto", "published": e["published"]}
        rows.append(row)
        if dry_run:
            tag = "منشور" if e["id"] in known else "جديد"
            print(f'{tag:6} s={s:3} | {row["label"][:50]}')

    if dry_run:
        return

    # المنشور يدويًا في clips.ts مش بنلمسه. والباقي سجل تراكمي: أي مقطع دخل مرة يفضل،
    # حتى لو خرج من نافذة الـfeed (١٥ أحدث) بعد كده.
    new_rows = [r for r in rows if r["id"] not in known and r["id"] not in prev_ids]
    merged = {c["id"]: c for c in prev.get("clips", [])}
    for r in new_rows:
        merged[r["id"]] = r
        make_thumb(r["id"])

    # كشف الفجوات: لو أقدم مقطع في الـfeed أحدث من أحدث مقطع نعرفه، يبقى ممكن يكون فاتنا حاجة
    newest_known = max((c.get("published", "") for c in merged.values()), default="")
    oldest_feed = min((r.get("published", "") for r in rows), default="")
    gap = bool(rows) and len(rows) >= 15 and newest_known and oldest_feed > newest_known
    if gap:
        print("::warning::الـfeed اتغيّر بالكامل من آخر مرة — يمكن يكون فيه فيديو فات. راجع القناة يدويًا.")

    out = list(merged.values())
    out.sort(key=lambda c: c.get("published", ""), reverse=True)
    seen_all = set(prev_ids) | {c["id"] for c in out} | {r["id"] for r in rows}
    json.dump({"clips": out, "seen": sorted(seen_all)},
              io.open(AUTO, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"feed={len(rows)} new={len(new_rows)} total_auto={len(out)} gap={gap}")


if __name__ == "__main__":
    main(dry_run="--dry-run" in sys.argv)
