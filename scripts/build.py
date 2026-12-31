#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""يبني موقع تلاوات السكينة كصفحات HTML ثابتة (بدون أي framework)."""
import html
import json
import os
import re
import shutil
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "data")
OUT = ROOT

AR_DIGITS = "٠١٢٣٤٥٦٧٨٩"


def ar_num(n):
    return "".join(AR_DIGITS[int(c)] if c.isdigit() else c for c in str(n))


def duration(seconds):
    if seconds < 60:
        return f"{ar_num(seconds)} ثانية"
    minutes = seconds // 60
    rest = seconds % 60
    label = "دقيقة" if minutes == 1 else ("دقيقتان" if minutes == 2 else f"{ar_num(minutes)} دقائق")
    if rest == 0:
        return label
    if rest == 1:
        return f"{label} وثانية"
    return f"{label} و{ar_num(rest)} ثانية"


def normalize(text):
    t = re.sub(r"[٠-٩]", lambda m: str(AR_DIGITS.index(m.group(0))), text)
    t = re.sub(r"[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]", "", t)
    t = re.sub(r"[أإآٱ]", "ا", t).replace("ى", "ي").replace("ة", "ه")
    return t.lower().strip()


# ---------- قراءة البيانات ----------
def parse_quran():
    raw = open(f"{SRC}/quran.ts", encoding="utf-8").read()
    basmala = re.search(r'export const BASMALA = "([^"]*)"', raw).group(1)
    surahs = []
    head_re = re.compile(
        r'^\s*n: (\d+), ar: "([^"]*)", en: "([^"]*)", meaning: "([^"]*)", place: "(مكية|مدنية)", count: (\d+),',
        re.M,
    )
    ayah_re = re.compile(r'^\s*\{ a: (\d+), ar: "(.*?)", en: "(.*?)" \},?\s*$', re.M)
    heads = list(head_re.finditer(raw))
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(raw)
        block = raw[m.end():end]
        ayat = [
            {"a": int(a.group(1)), "ar": a.group(2), "en": a.group(3).replace('\\"', '"')}
            for a in ayah_re.finditer(block)
        ]
        surahs.append({
            "n": int(m.group(1)), "ar": m.group(2), "en": m.group(3),
            "meaning": m.group(4), "place": m.group(5), "count": int(m.group(6)),
            "ayat": ayat,
        })
    return basmala, surahs


def parse_clips():
    raw = open(f"{SRC}/clips.ts", encoding="utf-8").read()
    re_ = re.compile(
        r'\{ id: "([^"]+)", s: (\d+), label: "((?:[^"\\]|\\.)*)", title: "(?:[^"\\]|\\.)*", '
        r'seconds: (\d+), kind: "(clip|long|other)" \}'
    )
    clips = []
    for m in re_.finditer(raw):
        clips.append({
            "id": m.group(1), "s": int(m.group(2)),
            "label": m.group(3).replace('\\"', '"'), "seconds": int(m.group(4)), "kind": m.group(5),
        })
    return clips


BASMALA, SURAHS = parse_quran()
CLIPS = parse_clips()
WIDE = "aIGD1T5INFs-wide"
counts = {}
for c in CLIPS:
    if c["s"]:
        counts[c["s"]] = counts.get(c["s"], 0) + 1
MARKS = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED]")
for _s in SURAHS:
    _s["disp"] = MARKS.sub("", _s["ar"])
by_n = {s["n"]: s for s in SURAHS}
_auto = os.path.join(OUT, "data", "auto-clips.json")
if os.path.exists(_auto):
    import json as _json
    _known = {c["id"] for c in CLIPS}
    _new = []
    for _c in _json.load(open(_auto, encoding="utf-8")).get("clips", []):
        if _c.get("id") and _c["id"] not in _known:
            _new.append({"id": _c["id"], "s": int(_c.get("s") or 0), "label": _c.get("label") or "تلاوة جديدة",
                         "seconds": int(_c.get("seconds") or 0), "kind": _c.get("kind") or "clip"})
    _new.sort(key=lambda c: c.get("published", ""), reverse=True)
    for _c in reversed(_new):           # الأحدث يتصدر القائمة
        CLIPS.insert(0, _c)
        counts[_c["s"]] = counts.get(_c["s"], 0) + 1
clip_count = len([c for c in CLIPS if c["kind"] != "other"])

# ---------- CSS ----------
BASE_CSS = """
:root{
  --page:#fdfcfb; --sand:#f2efe9; --ink:#4d3533; --ink2:rgba(77,53,51,.7); --ink3:rgba(77,53,51,.45);
  --hair:rgba(77,53,51,.1); --teal:#73a89a; --muted:#f0ece6;
}
*{box-sizing:border-box}
html,body{margin:0;min-height:100%}
body{
  background:var(--page); color:var(--ink);
  font-family:system-ui,-apple-system,"Segoe UI",Tahoma,"Noto Sans Arabic",sans-serif;
  font-size:16px; line-height:1.6;
  -webkit-text-size-adjust:100%;
}
a{color:inherit}
.wrap{max-width:760px;margin:0 auto;padding:22px 20px 40px;background:var(--page)}
@media (min-width:820px){
  body{background:var(--sand)}
  .wrap{margin:28px auto;padding:36px;border-radius:18px;box-shadow:0 1px 2px rgba(77,53,51,.06)}
}
h1,h2,h3{font-family:"Amiri Quran",Georgia,"Times New Roman","Noto Naskh Arabic",serif;font-weight:400;margin:0;letter-spacing:-.2px}
h1{font-size:30px;line-height:1.25}
h2{font-size:21px;line-height:1.4}
.qn-fact{margin:8px 0 0;color:var(--teal);font-size:14px}
.qn-intro{margin:12px 0 0;font-size:15px;line-height:1.75;color:var(--ink2)}
@media (min-width:820px){h1{font-size:36px}.qn-intro{font-size:16px}}
.qn-nav{display:flex;flex-wrap:wrap;gap:20px;margin-top:20px;border-bottom:1px solid var(--hair)}
.qn-nav a{padding:10px 0;color:var(--ink2);text-decoration:none;font-size:15px}
.qn-nav a[aria-current="page"]{color:var(--ink);box-shadow:inset 0 -1px 0 var(--ink)}
.qn-group{margin-top:26px}
.qn-label{font-size:12.5px;color:var(--ink2);margin:0 0 2px}
.qn-group h2{margin:0 0 10px}
.btn{display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:9px 18px;
  border:1px solid var(--hair);border-radius:999px;background:transparent;color:var(--ink);
  font:inherit;font-size:14px;text-decoration:none;cursor:pointer}
.btn:active{background:var(--muted)}
.qn-callout{background:#f7f4ef;border-radius:14px;padding:14px 16px;font-size:14.5px;line-height:1.75}
.qn-callout b{display:block;margin-bottom:2px}
.qn-list-plain{margin:0;padding-inline-start:20px;font-size:15px;line-height:1.95}
.qn-footer{margin-top:34px;padding-top:14px;border-top:1px solid var(--hair);font-size:12.5px;line-height:1.8;color:var(--ink2)}
"""

CSS = BASE_CSS + open(f"{SRC}/style.css", encoding="utf-8").read() + """
/* أسماء السور فيها علامات رسم عثماني، فلازم خط يغطيها */
.qn-chip-name,.qn-rowname,.qn-chip-meta,.qn-rowmeta,.qn-title{font-family:"Amiri Quran",system-ui,"Noto Naskh Arabic",serif}
.qn-title,.qn-chip-meta,.qn-rowmeta{font-family:system-ui,-apple-system,"Segoe UI",Tahoma,"Noto Sans Arabic",sans-serif}
/* البلاير: صورة + زر، والإطار بيتحط عند الضغط بس */
button.qn-play{position:absolute;inset:0;display:grid;place-items:center;padding:0;border:0;
  background:transparent;cursor:pointer;-webkit-tap-highlight-color:transparent}
button.qn-play svg{display:block}
.qn-poster iframe{position:absolute;inset:0;width:100%;height:100%;border:0;background:#12161d}
a.qn-ext{text-decoration:none}
"""
import hashlib
CSS_VER = hashlib.sha1(CSS.encode("utf-8")).hexdigest()[:8]

# ---------- قوالب ----------
def page(title, body, active, depth=0, extra_head="", script=""):
    p = "../" * depth
    font = (f'<link rel="preload" href="{p}assets/fonts/amiri-quran.woff2" as="font" '
            f'type="font/woff2" crossorigin>\n')
    cur = ' aria-current="page"'
    nav = "".join(
        '<a href="%s%s"%s>%s</a>' % (p, href, cur if key == active else "", label)
        for key, label, href in [
            ("home", "الرئيسية", "index.html"),
            ("library", "المكتبة", "library.html"),
            ("about", "عن الصفحة", "about.html"),
        ]
    )
    return f"""<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{title}</title>
<meta name="theme-color" content="#fdfcfb">
<link rel="manifest" href="{p}manifest.webmanifest">
<link rel="icon" href="{p}icons/icon-192.png" sizes="192x192" type="image/png">
<link rel="apple-touch-icon" href="{p}icons/apple-touch-icon.png">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="السكينة">
<meta name="description" content="تلاوات قرآنية بالرسم العثماني وترجمة إنجليزية من صفحة تلاوات السكينة.">
<link rel="stylesheet" href="{p}assets/style.css?v={CSS_VER}">
<script src="{p}assets/app.js" defer></script>
{font}{extra_head}</head>
<body>
<main class="wrap">
<header>
<h1>تلاوات السكينة</h1>
<p class="qn-fact">{ar_num(clip_count)} مقطعًا · {ar_num(len(SURAHS))} سورة</p>
<p class="qn-intro">تلاوات قرآنية خاشعة بصوت الشيخ عاقب عزيز، مع نص المصحف بالرسم العثماني وترجمة إنجليزية. من صفحة تلاوات السكينة على تيك توك ويوتيوب.</p>
<nav class="qn-nav" aria-label="أقسام الموقع">{nav}</nav>
</header>
{body}
<p class="qn-footer">التلاوات من صفحة تلاوات السكينة على تيك توك ويوتيوب. الصفحة تُفتح من غير تسجيل، والفيديو يُشاهد على يوتيوب.</p>
</main>
{script}
</body>
</html>
"""


PLAY_SVG = ('<svg class="qn-play" viewBox="0 0 48 48" width="46" height="46" aria-hidden="true">'
            '<circle cx="24" cy="24" r="22" fill="rgba(16,20,27,0.55)"/>'
            '<circle cx="24" cy="24" r="22" fill="none" stroke="rgba(255,255,255,0.85)" stroke-width="1.5"/>'
            '<path d="M20 15.5l14 8.5-14 8.5z" fill="#ffffff"/></svg>')


def clip_card(clip, p, wide=False):
    s = by_n.get(clip["s"]) if clip["s"] else None
    thumb = f"{p}assets/photos/{WIDE if wide else clip['id']}.jpg"
    meta = f"سورة {s['disp']}" if s else ("أذكار ودعاء" if clip["kind"] == "other" else "تلاوة جديدة")
    cls = "qn-card qn-card-wide" if wide else "qn-card"
    poster = "qn-poster qn-poster-wide" if wide else "qn-poster"
    dur = f'<span class="qn-dur">{duration(clip["seconds"])}</span>' if clip.get("seconds") else ""
    return f"""<div class="{cls}"><div class="{poster}" data-yt="{clip['id']}" data-wide="{1 if wide else 0}">
<img src="{thumb}" alt="" loading="lazy" decoding="async">
<button class="qn-play" type="button" aria-label="شغّل التلاوة هنا">{PLAY_SVG}</button>{dur}</div>
<div class="qn-body"><span class="qn-title">{html.escape(clip['label'])}</span>
<span class="qn-meta">{meta}</span>
<a class="qn-ext" href="https://www.youtube.com/watch?v={clip['id']}" target="_blank" rel="noopener">شاهد على يوتيوب</a></div></div>"""


def chip(s, p):
    c = counts.get(s["n"], 0)
    return (f'<a class="qn-chip" href="{p}surah/{s["n"]}.html"><span class="qn-chip-name">{s["disp"]}</span>'
            f'<span class="qn-chip-meta">{"مقطع واحد" if c == 1 else ar_num(c) + " مقاطع"}</span></a>')


def row(s, p):
    c = counts.get(s["n"], 0)
    meta = f'{ar_num(s["count"])} آية · {"مقطع واحد" if c == 1 else ar_num(c) + " مقاطع"} · <bdi>{s["en"]}</bdi>'
    return (f'<a class="qn-row" href="{p}surah/{s["n"]}.html" data-n="{s["n"]}" '
            f'data-k="{normalize(s["ar"])}|{normalize(s["en"])}|{normalize(s["meaning"])}">'
            f'<span class="qn-num">{ar_num(s["n"])}</span>'
            f'<span class="qn-rowmain"><span class="qn-rowname">{s["disp"]}</span>'
            f'<span class="qn-rowmeta">{meta}</span></span>'
            f'<span class="qn-chevron" aria-hidden="true">‹</span></a>')


# ---------- الصفحات ----------
os.makedirs(f"{OUT}/surah", exist_ok=True)
os.makedirs(f"{OUT}/assets/photos", exist_ok=True)
os.makedirs(f"{OUT}/assets/fonts", exist_ok=True)
os.makedirs(f"{OUT}/icons", exist_ok=True)

# الرئيسية
latest = [c for c in CLIPS if c["kind"] != "other"][:6]
home_body = f"""
<section class="qn-group"><p class="qn-label">من القناة</p><h2>أحدث التلاوات</h2>
<div class="qn-rail">{"".join(f'<div class="qn-railitem">{clip_card(c, "", False)}</div>' for c in latest)}</div></section>
<section class="qn-group"><p class="qn-label">{ar_num(len(SURAHS))} سورة</p><h2>تصفح بالسورة</h2>
<div class="qn-grid">{"".join(chip(s, "") for s in SURAHS)}</div>
<p style="margin-top:14px"><a class="btn" href="library.html">المكتبة كاملة</a></p></section>
<section class="qn-group"><p class="qn-label">قبل ما تبدأ</p>
<div class="qn-callout"><b>التلاوات على يوتيوب</b>دوس على أي تلاوة تفتحها على يوتيوب في تاب جديد، والصفحة تفضل زي ما هي.</div></section>
"""
open(f"{OUT}/index.html", "w", encoding="utf-8").write(page("تلاوات السكينة", home_body, "home"))

# المكتبة
extras = [c for c in CLIPS if c["kind"] == "other"]
orphans = [c for c in CLIPS if c["kind"] == "auto" and not c["s"]]
orphans_html = (f'<section class="qn-group"><p class="qn-label">{ar_num(len(orphans))} مقاطع</p><h2>جديد على القناة</h2>'
                f'<div class="qn-grid2">{"".join(clip_card(c, "") for c in orphans)}</div></section>' if orphans else "")
extras_html = (f'<section class="qn-group"><p class="qn-label">{ar_num(len(extras))} مقاطع</p><h2>أذكار ودعاء</h2>'
               f'<div class="qn-grid2">{"".join(clip_card(c, "") for c in extras)}</div></section>' if extras else "")
lib_body = f"""
<section class="qn-group"><p class="qn-label">اختار سورة</p><h2>المكتبة</h2>
<div class="qn-search"><label class="qn-search-label" for="qn-q">ابحث باسم السورة أو رقمها</label>
<input id="qn-q" class="qn-search-input" type="search" placeholder="مثال: الكهف" autocomplete="off" aria-controls="qn-rows"></div>
<p id="qn-empty" class="qn-rowmeta" hidden>مفيش سورة بالاسم ده في المكتبة. جرّب اسم تاني، أو رقم السورة.</p>
<div class="qn-list" id="qn-rows">{"".join(row(s, "") for s in SURAHS)}</div></section>
{extras_html}{orphans_html}
"""
SEARCH_JS = """<script>
(function(){
  var q=document.getElementById('qn-q'),rows=document.getElementById('qn-rows'),
      empty=document.getElementById('qn-empty');
  if(!q)return;
  var items=[].slice.call(rows.children);
  function norm(t){return t.replace(/[\\u064B-\\u065F\\u0670\\u06D6-\\u06ED\\u0640]/g,'')
    .replace(/[أإآٱ]/g,'ا').replace(/ى/g,'ي').replace(/ة/g,'ه')
    .replace(/[٠-٩]/g,function(d){return '٠١٢٣٤٥٦٧٨٩'.indexOf(d)}).toLowerCase().trim();}
  function filter(){
    var n=norm(q.value),shown=0;
    items.forEach(function(el){
      var hit=!n||el.getAttribute('data-k').indexOf(n)>-1||el.getAttribute('data-n')===n;
      el.hidden=!hit; if(hit)shown++;
    });
    empty.hidden=shown>0;
  }
  q.addEventListener('input',filter);
})();
</script>
"""
open(f"{OUT}/library.html", "w", encoding="utf-8").write(page("المكتبة — تلاوات السكينة", lib_body, "library", script=SEARCH_JS))

# عن الصفحة
about_body = """
<section class="qn-group"><p class="qn-label">عن الصفحة</p><h2>تلاوات السكينة</h2>
<div class="qn-about"><img class="qn-avatar" src="assets/photos/avatar.jpg" alt="شعار تلاوات السكينة" width="72" height="72">
<p style="margin:0">صفحة قرآنية بتقدّم تلاوات قصيرة وهادئة، ومعاها نص السورة بالرسم العثماني وترجمة إنجليزية، عشان تقرأ وتسمع في نفس الوقت.</p></div>
<p>كل تلاوة هنا منشورة كمان على تيك توك ويوتيوب باسم <bdi class="qn-latin">@tilawat.sakinah</bdi>، وأي مقطع جديد بينزل على الصفحتين بيظهر هنا.</p></section>
<section class="qn-group"><p class="qn-label">القارئ</p><h2>الشيخ عاقب عزيز</h2>
<p>التلاوات بصوت الشيخ عاقب عزيز، برواية حفص عن عاصم، من غير موسيقى ولا مؤثرات صوتية.</p></section>
<section class="qn-group"><p class="qn-label">المصادر</p><h2>النص والحقوق</h2>
<ul class="qn-list-plain"><li>النص القرآني بالرسم العثماني من مشروع تنزيل (tanzil.net).</li>
<li>الترجمة الإنجليزية Saheeh International.</li>
<li>التلاوات بصوت الشيخ عاقب عزيز، والتسجيلات الصوتية ملك عام (CC0).</li>
<li>الصور المصغّرة مأخوذة من فيديوهات الصفحة نفسها.</li></ul></section>
<section class="qn-group"><p class="qn-label">تابع</p><h2>الصفحة على المنصات</h2>
<p class="qn-links"><a class="btn" href="https://www.youtube.com/@tilawat.sakinah" rel="noopener">يوتيوب</a>
<a class="btn" href="https://www.tiktok.com/@tilawat.sakinah" rel="noopener">تيك توك</a></p></section>
<section class="qn-group"><p class="qn-label">على هاتفك</p><h2>خليها أيقونة على الشاشة</h2>
<ol class="qn-list-plain"><li>افتح الرابط في متصفح هاتفك: كروم على أندرويد، أو سفاري على آيفون.</li>
<li>من قائمة المتصفح اختار «إضافة إلى الشاشة الرئيسية».</li>
<li>هتلاقي أيقونة تلاوات السكينة على شاشتك، دوس عليها تفتح الصفحة على طول.</li></ol></section>
"""
open(f"{OUT}/about.html", "w", encoding="utf-8").write(page("عن الصفحة — تلاوات السكينة", about_body, "about"))

# صفحات السور
for s in SURAHS:
    clips = [c for c in CLIPS if c["s"] == s["n"]]
    shorts = sorted([c for c in clips if c["kind"] != "long"], key=lambda c: c["seconds"])
    longs = [c for c in clips if c["kind"] == "long"]
    body = [f"""<section class="qn-group"><p class="qn-label">السورة {ar_num(s['n'])} في المصحف</p>
<h2>سورة {s['disp']}</h2><p class="qn-rowmeta">{s['place']} · {ar_num(s['count'])} آية · <bdi>{s['en'] + (" · " + s["meaning"] if s["meaning"].lower() != s["en"].lower() else "")}</bdi></p></section>"""]
    if longs:
        body.append(f"""<section class="qn-group"><p class="qn-label">تلاوة كاملة</p><h2>السورة كاملة</h2>
{''.join(clip_card(c, '../', True) for c in longs)}</section>""")
    if shorts:
        lbl = "مقطع واحد" if len(shorts) == 1 else f"{ar_num(len(shorts))} مقاطع"
        body.append(f"""<section class="qn-group"><p class="qn-label">{lbl}</p><h2>مقاطع من السورة</h2>
<div class="qn-grid2">{''.join(clip_card(c, '../') for c in shorts)}</div></section>""")
    ayat = "".join(
        f'<li class="qn-ayah"><p class="qn-ayah-ar">{a["ar"]}<span class="qn-ayah-n">{ar_num(a["a"])}</span></p>'
        f'<p class="qn-ayah-en" dir="ltr" lang="en">{html.escape(a["en"])}</p></li>'
        for a in s["ayat"]
    )
    body.append(f"""<section class="qn-group"><p class="qn-label">الرسم العثماني والترجمة</p><h2>نص السورة</h2>
<details><summary class="btn">اعرض النص ({ar_num(s['count'])} آية)</summary>
<div class="qn-text"><p class="qn-basmala">{BASMALA}</p><ol class="qn-ayat">{ayat}</ol></div></details></section>
<p class="qn-back"><a class="btn" href="../library.html">كل السور</a></p>
<section class="qn-group"><p class="qn-label">المصادر</p>
<p class="qn-rowmeta">النص بالرسم العثماني من مشروع تنزيل، والترجمة <bdi class="qn-latin">Saheeh International</bdi>، والتلاوة بصوت الشيخ عاقب عزيز.</p></section>""")
    head = ('<link rel="preload" href="../assets/fonts/amiri-quran.woff2" as="font" '
            'type="font/woff2" crossorigin>\n')
    open(f"{OUT}/surah/{s['n']}.html", "w", encoding="utf-8").write(
        page(f"سورة {s['disp']} — تلاوات السكينة", "\n".join(body), "", depth=1, extra_head=head))

# الأصول
open(f"{OUT}/assets/style.css", "w", encoding="utf-8").write(CSS)
pass  # الخط موجود في assets/fonts
pass  # الصور موجودة في assets/photos

manifest = {
    "name": "تلاوات السكينة",
    "short_name": "السكينة",
    "description": "تلاوات قرآنية بالرسم العثماني وترجمة إنجليزية.",
    "lang": "ar", "dir": "rtl",
    "start_url": "./", "scope": "./", "display": "standalone", "orientation": "portrait",
    "background_color": "#fdfcfb", "theme_color": "#fdfcfb",
    "icons": [
        {"src": "icons/icon-192.png", "sizes": "192x192", "type": "image/png"},
        {"src": "icons/icon-512.png", "sizes": "512x512", "type": "image/png"},
        {"src": "icons/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
    ],
}
json.dump(manifest, open(f"{OUT}/manifest.webmanifest", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

APP_JS = """(function(){
  document.addEventListener('click', function(ev){
    var btn = ev.target.closest && ev.target.closest('button.qn-play');
    if(!btn) return;
    var box = btn.closest('[data-yt]');
    if(!box || box.dataset.loaded) return;
    box.dataset.loaded = '1';
    var id = box.dataset.yt;
    var f = document.createElement('iframe');
    f.src = 'https://www.youtube-nocookie.com/embed/' + encodeURIComponent(id) + '?autoplay=1&playsinline=1&rel=0';
    f.title = 'تلاوة من تلاوات السكينة';
    f.loading = 'lazy';
    f.allow = 'accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share';
    f.allowFullscreen = true;
    f.setAttribute('referrerpolicy', 'strict-origin-when-cross-origin');
    box.innerHTML = '';
    box.appendChild(f);
  });
})();
"""
open(f"{OUT}/assets/app.js", "w", encoding="utf-8").write(APP_JS)

SW = """const CACHE = 'sakinah-CSSVER';
const SHELL = ['./', './index.html', './library.html', './about.html', './assets/style.css'];
self.addEventListener('install', (e) => { e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL))); self.skipWaiting(); });
self.addEventListener('activate', (e) => { e.waitUntil(self.clients.claim()); });
self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET' || new URL(req.url).origin !== location.origin) return;
  e.respondWith(
    fetch(req).then((res) => {
      const copy = res.clone();
      caches.open(CACHE).then((c) => c.put(req, copy));
      return res;
    }).catch(() => caches.match(req).then((hit) => hit || caches.match('./index.html')))
  );
});
"""
open(f"{OUT}/sw.js", "w", encoding="utf-8").write(SW.replace("CSSVER", CSS_VER))

# أيقونات
from PIL import Image  # noqa: E402
av = Image.open(f"{OUT}/assets/photos/avatar.jpg").convert("RGB")
av.resize((192, 192), Image.LANCZOS).save(f"{OUT}/icons/icon-192.png", optimize=True)
av.resize((512, 512), Image.LANCZOS).save(f"{OUT}/icons/icon-512.png", optimize=True)
av.resize((180, 180), Image.LANCZOS).save(f"{OUT}/icons/apple-touch-icon.png", optimize=True)
mask = Image.new("RGB", (512, 512), "#fdfcfb")
inner = av.resize((358, 358), Image.LANCZOS)
mask.paste(inner, ((512 - 358) // 2, (512 - 358) // 2))
mask.save(f"{OUT}/icons/icon-maskable-512.png", optimize=True)

# سجل الخدمة يُسجَّل من كل صفحة
for f in ["index.html", "library.html", "about.html"] + [f"surah/{s['n']}.html" for s in SURAHS]:
    p = f"{OUT}/{f}"
    src = open(p, encoding="utf-8").read()
    tag = "<script>if('serviceWorker' in navigator)navigator.serviceWorker.register('%ssw.js');</script>"
    rel = "../" if f.startswith("surah/") else ""
    src = src.replace("</body>", (tag % rel) + "\n</body>")
    open(p, "w", encoding="utf-8").write(src)

print("surahs", len(SURAHS), "clips", len(CLIPS), "ayat", sum(len(s["ayat"]) for s in SURAHS))
print("size", subprocess.run(["du", "-sh", OUT], capture_output=True, text=True).stdout.strip())
