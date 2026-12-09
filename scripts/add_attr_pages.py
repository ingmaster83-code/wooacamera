# -*- coding: utf-8 -*-
"""우아카메라: 시군구별 제한속도·단속구분·설치연도 페이지.
generate_pages.py 마지막(add_area_pages 다음)에 실행된다. 단독 실행도 가능(링크 블록은 여러 번 돌려도 같음)."""
import json
import re
from collections import Counter, defaultdict
from urllib.parse import quote

import generate_pages as g
import add_area_pages as aa

MIN_ITEMS = 3
MARK_START, MARK_END = "<!-- attr-links -->", "<!-- /attr-links -->"

KINDS = [
    # key, 폴더, 목록 제목, 단속카메라 페이지 이름 포맷, 그룹 키 함수
    ("speed", "제한속도", "제한속도별 단속카메라"),
    ("crack", "단속구분", "단속 구분별 단속카메라"),
    ("year", "설치연도", "설치연도별 단속카메라"),
]


def year_of(c):
    y = (c.get("설치연도") or "").strip()
    return y if y.isdigit() and 1990 < int(y) < 2100 else ""


def crack_of(c):
    return g.CRACKDOWN_LABEL.get((c.get("단속구분") or "").strip(), "")


def key_of(kind, c):
    if kind == "speed":
        s = aa.speed_of(c)
        return f"{s}km" if s else ""
    if kind == "crack":
        return crack_of(c)
    return year_of(c)


def label_of(kind, name):
    if kind == "speed":
        return f"시속 {name[:-2]}km 제한"
    if kind == "crack":
        return {"속도": "과속", "기타": "기타 위반"}.get(name, name)
    return f"{name}년 설치"


def intro(kind, sido, sigungu, name, cams):
    n = len(cams)
    base = f"{sido} {sigungu}에서 "
    if kind == "speed":
        base += f"제한속도 시속 {name[:-2]}km로 등록된"
    elif kind == "crack":
        base += f"{label_of(kind, name)} 단속용으로 등록된"
    else:
        base += f"{name}년에 설치된"
    text = f"{base} 고정식 무인교통단속카메라는 {n}곳입니다."
    places = list(dict.fromkeys((c.get("설치장소") or "").strip() for c in cams if (c.get("설치장소") or "").strip()))
    if places:
        text += f" 설치장소로는 {', '.join(places[:4])} 등이 있습니다."
    roads = Counter(aa.road_of(c) for c in cams if aa.road_of(c))
    if roads:
        text += " 카메라가 많은 도로는 " + ", ".join(f"{k}({v})" for k, v in roads.most_common(3)) + "입니다."
    if kind == "speed":
        text += " 실제 단속 기준은 현장의 속도 표지판을 따르세요."
    return text, places


def page(kind, folder, sido, sigungu, slug, name, cams, others):
    n = len(cams)
    lab = label_of(kind, name)
    full = f"{sigungu} {lab}"
    title = f"{sido + ' ' if sigungu in aa.AMBIGUOUS else ''}{full} 단속카메라 {n}곳 - 위치 | {g.SITE_NAME}"
    text, places = intro(kind, sido, sigungu, name, cams)
    desc = f"{sido} {full} 무인단속카메라 {n}곳. " + (", ".join(places[:3]) + " 등 " if places else "") + "설치 위치와 제한속도를 확인하세요."
    canonical = f"{g.BASE_URL}/{quote(slug)}/{quote(folder)}/{quote(name)}.html"
    items = "".join(f"<li>{g.esc(f)}</li>" for f in aa.facts(cams))
    cams = sorted(cams, key=lambda c: (c.get("도로노선명") or "", c.get("설치장소") or ""))
    rows = [aa.row(c) for c in cams]
    if len(rows) > 30:
        rows.insert(30, g.ad_banner("7080296704"))
    faq = [
        ("이동식 단속카메라도 포함되나요?", "포함되지 않습니다. 고정식 무인교통단속카메라 표준데이터만 모았습니다."),
        ("실제 현장과 다를 수 있나요?", "그렇습니다. 신설·이전·철거가 늦게 반영될 수 있으니 도로의 표지판과 제한속도를 우선하세요."),
    ]
    faq_html = "".join(f'<details style="margin-bottom:8px;"><summary style="font-weight:700;">{g.esc(q)}</summary><p>{g.esc(a)}</p></details>' for q, a in faq)
    other_html = (f'<h2 style="font-size:1.05rem;margin-top:28px;">{g.esc(sigungu)} 다른 {folder}</h2>' + aa.chips(others)) if others else ""
    body = f"""<div class="container" style="padding:20px 16px 40px;max-width:720px;margin:0 auto;">
  <nav style="font-size:.82rem;color:#6B7280;margin-bottom:14px;">
    <a href="../../index.html" style="color:#6B7280;">홈</a> › {g.esc(sido)} › <a href="../index.html" style="color:#6B7280;">{g.esc(sigungu)}</a> › {g.esc(lab)}
  </nav>
  <h1 style="font-size:1.4rem;font-weight:800;margin-bottom:6px;">📷 {g.esc(full)} 단속카메라</h1>
  <p style="color:#374151;line-height:1.75;margin:12px 0;">{g.esc(text)}</p>
  <ul style="color:#374151;line-height:1.8;font-size:.92rem;">{items}</ul>

  {g.MOBILE_AD}

  {"".join(rows)}

  {other_html}
  <h2 style="font-size:1.05rem;margin-top:24px;">자주 묻는 질문</h2>
  {faq_html}
</div>
{aa.STYLE}
"""
    head = g.page_head(title, g.esc(desc[:155]), canonical, "../../")
    foot = g.footer_html("../../").replace("<footer", aa.RELATED + "\n<footer", 1)
    return head + "<body>\n\n" + g.HEADER_TMPL.format(root="../../") + "\n" + g.wrap_side(body) + foot


def run():
    cams = json.loads((g.DATA_DIR / "cameras.json").read_text(encoding="utf-8"))
    by_sgg = defaultdict(list)
    for c in cams:
        sido, sigungu = (c.get("시도명") or "").strip(), (c.get("시군구명") or "").strip()
        if sido and sigungu:
            by_sgg[(sido, sigungu)].append(c)
    aa.AMBIGUOUS.update(k for k, v in Counter(sg for _, sg in by_sgg).items() if v > 1)
    new_paths, count = [], Counter()
    for (sido, sigungu), items in by_sgg.items():
        slug = g.slugify(sido, sigungu)
        blocks = []
        for kind, folder, label in KINDS:
            groups = defaultdict(list)
            for c in items:
                k = key_of(kind, c)
                if k:
                    groups[k].append(c)
            groups = {k: v for k, v in groups.items() if len(v) >= MIN_ITEMS}
            if kind == "year":
                ranked = sorted(groups, reverse=True)
            elif kind == "speed":
                ranked = sorted(groups, key=lambda k: int(k[:-2]))
            else:
                ranked = sorted(groups, key=lambda k: (-len(groups[k]), k))
            if not ranked:
                continue
            out = g.DOCS_DIR / slug / folder
            out.mkdir(parents=True, exist_ok=True)
            for name in ranked:
                others = [(label_of(kind, k), len(groups[k]), f"{quote(k)}.html") for k in ranked if k != name][:40]
                (out / f"{name}.html").write_text(page(kind, folder, sido, sigungu, slug, name, groups[name], others), encoding="utf-8")
                new_paths.append(f"{slug}/{folder}/{name}.html")
                count[kind] += 1
            blocks.append(f'<h2 style="font-size:1.05rem;margin-top:26px;">{g.esc(sigungu)} {label}</h2>'
                          + aa.chips([(label_of(kind, k), len(groups[k]), f"{quote(folder)}/{quote(k)}.html") for k in ranked]))
        hub = g.DOCS_DIR / slug / "index.html"
        s = hub.read_text(encoding="utf-8")
        s = re.sub(re.escape(MARK_START) + ".*?" + re.escape(MARK_END), "", s, flags=re.S)
        if blocks:
            anchor = aa.MARK_END
            i = s.index(anchor) + len(anchor) if anchor in s else s.index("</p>", s.index('<p id="camEmpty"')) + 4
            s = s[:i] + MARK_START + "".join(blocks) + MARK_END + s[i:]
        hub.write_text(s, encoding="utf-8")
    sm_path = g.DOCS_DIR / "sitemap.xml"
    sm = sm_path.read_text(encoding="utf-8")
    have = set(re.findall(r"<loc>([^<]+)</loc>", sm))
    lines = [f"  <url><loc>{g.BASE_URL}/{quote(p)}</loc><changefreq>monthly</changefreq><priority>0.6</priority></url>"
             for p in new_paths if f"{g.BASE_URL}/{quote(p)}" not in have]
    if lines:
        sm_path.write_text(sm.replace("</urlset>", "\n".join(lines) + "\n</urlset>"), encoding="utf-8")
    print(f"  제한속도 {count['speed']:,} + 단속구분 {count['crack']:,} + 설치연도 {count['year']:,} 페이지, 사이트맵 +{len(lines):,}")


if __name__ == "__main__":
    run()
