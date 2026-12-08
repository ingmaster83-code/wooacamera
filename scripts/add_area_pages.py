# -*- coding: utf-8 -*-
"""우아카메라: 읍면동별·도로별 단속카메라 페이지.
generate_pages.py 마지막에 실행된다. 단독 실행도 가능(기존 페이지는 링크 블록만 추가, 여러 번 돌려도 같음)."""
import json
import re
from collections import Counter, defaultdict
from urllib.parse import quote

import generate_pages as g

MIN_ITEMS = 3
MARK_START, MARK_END = "<!-- area-links -->", "<!-- /area-links -->"
RELATED = (g.ROOT / "scripts" / "related.html").read_text(encoding="utf-8").strip()


AMBIGUOUS = set()  # 여러 시·도에 있는 시군구 이름(제목에 시·도를 붙인다)


def dong_of(c):
    for t in (c.get("소재지지번주소") or "").split()[1:6]:
        m = re.fullmatch(r"([가-힣]+\d*(?:읍|면|동)|[가-힣]+\d+가)(?:산?\d+(?:-\d+)?)?", t.strip(","))
        if m:
            return m.group(1)
    return ""


def road_of(c):
    r = re.sub(r"[\\/?#%:*\"<>|]", " ", c.get("도로노선명") or "")
    r = re.sub(r"\s+", " ", r).strip(" .-")
    if not r or r in ("없음", "기타", "해당없음") or r.isdigit():
        return ""
    m = re.fullmatch(r"(국도|국지도|지방도)\s*(\d+)(?:호선?)?", r)
    if m:
        return f"{m.group(2)}번 {m.group(1)}"
    if (c.get("도로종류") or "") in ("고속국도", "고속도로") and not re.search(r"(고속도로|순환도로)$", r):
        r = re.sub(r"(고속국도|고속|선)$", "", r) + "고속도로"
    return r


def speed_of(c):
    s = (c.get("제한속도") or "").strip()
    return int(s) if s.isdigit() and 0 < int(s) <= 120 else 0


def facts(cams):
    out = []
    speeds = Counter(speed_of(c) for c in cams if speed_of(c))
    if speeds:
        out.append("제한속도별: " + ", ".join(f"시속 {k}km {v}곳" for k, v in sorted(speeds.items())))
    kinds = Counter(g.CRACKDOWN_LABEL.get((c.get("단속구분") or "").strip(), "") for c in cams)
    kinds.pop("", None)
    if kinds:
        out.append("단속 구분: " + ", ".join(f"{k} {v}곳" for k, v in kinds.most_common()))
    zone = sum((c.get("보호구역구분") or "").strip() not in ("", "99") for c in cams)
    if zone:
        out.append(f"보호구역으로 표시된 지점: {zone}곳")
    years = sorted(int(y) for y in ((c.get("설치연도") or "").strip() for c in cams) if y.isdigit() and 1990 < int(y) < 2100)
    if years:
        out.append(f"설치연도: {years[0]}년" + (f" ~ {years[-1]}년" if years[-1] != years[0] else ""))
    return out


def row(c):
    addr = c.get("소재지도로명주소") or c.get("소재지지번주소") or ""
    place = c.get("설치장소") or c.get("도로노선명") or "위치 정보"
    lat, lng = (c.get("위도") or "").strip(), (c.get("경도") or "").strip()
    badges = []
    if speed_of(c):
        badges.append(f"제한 {speed_of(c)}km/h")
    kind = g.CRACKDOWN_LABEL.get((c.get("단속구분") or "").strip(), "")
    if kind:
        badges.append(kind)
    if (c.get("설치연도") or "").strip():
        badges.append(f"{g.esc(c['설치연도'])}년 설치")
    link = (f'<a href="https://map.kakao.com/link/map/{quote(place.replace(",", " "))},{lat},{lng}" class="cam-map-link">지도 보기 →</a>'
            if lat and lng else "")
    return (f'<div class="cam-row"><div class="cam-place">{g.esc(place)}</div><div class="cam-addr">{g.esc(addr)}</div>'
            f'<div class="cam-badges">{" · ".join(badges)}</div>{link}</div>')


STYLE = """<style>
.cam-row{border:1px solid #E5E7EB;border-radius:10px;padding:12px 14px;margin-bottom:8px;}
.cam-place{font-weight:700;font-size:.98rem;}
.cam-addr{color:#6B7280;font-size:.85rem;margin-top:2px;}
.cam-badges{color:#0D9488;font-size:.82rem;margin-top:6px;font-weight:600;}
.cam-map-link{display:inline-block;margin-top:6px;font-size:.82rem;color:#0891B2;text-decoration:none;font-weight:600;}
</style>"""

CHIP = "display:inline-block;padding:6px 11px;border:1px solid #E5E7EB;border-radius:999px;font-size:.85rem;text-decoration:none;"


def chips(pairs):
    return ('<div style="display:flex;flex-wrap:wrap;gap:6px;margin:8px 0 18px;">'
            + "".join(f'<a href="{u}" style="{CHIP}">{g.esc(n)} <b style="color:#0D9488">{v}</b></a>' for n, v, u in pairs)
            + "</div>")


def area_page(sido, sigungu, slug, kind, name, cams, others):
    sub = "동" if kind == "dong" else "도로"
    folder = "동" if kind == "dong" else "도로"
    n = len(cams)
    full = f"{sigungu} {name}"
    title = f"{sido + ' ' if sigungu in AMBIGUOUS else ''}{full} 단속카메라 위치 {n}곳 - 제한속도 | {g.SITE_NAME}"
    places = list(dict.fromkeys((c.get("설치장소") or "").strip() for c in cams if (c.get("설치장소") or "").strip()))
    desc = f"{sido} {full} 무인단속카메라 {n}곳. " + (", ".join(places[:3]) + " 등 " if places else "") + "설치 위치와 제한속도를 확인하세요."
    canonical = f"{g.BASE_URL}/{quote(slug)}/{quote(folder)}/{quote(name)}.html"
    where = f"{full}에 설치된" if kind == "dong" else f"{sido} {sigungu} 구간의 {name}에 설치된"
    intro = f"{where} 고정식 무인교통단속카메라는 {n}곳입니다."
    if places:
        intro += f" 설치장소로는 {', '.join(places[:4])} 등이 있습니다."
    items = "".join(f"<li>{g.esc(f)}</li>" for f in facts(cams))
    cams = sorted(cams, key=lambda c: (c.get("도로노선명") or "", c.get("설치장소") or ""))
    rows = [row(c) for c in cams]
    if len(rows) > 30:
        rows.insert(30, g.ad_banner("7080296704"))
    faq = [
        ("이동식 단속카메라도 포함되나요?", "포함되지 않습니다. 고정식 무인교통단속카메라 표준데이터만 모았습니다."),
        ("실제 현장과 다를 수 있나요?", "그렇습니다. 신설·이전·철거가 늦게 반영될 수 있으니 도로의 표지판과 제한속도를 우선하세요."),
    ]
    faq_html = "".join(f'<details style="margin-bottom:8px;"><summary style="font-weight:700;">{g.esc(q)}</summary><p>{g.esc(a)}</p></details>' for q, a in faq)
    other_html = (f'<h2 style="font-size:1.05rem;margin-top:28px;">{g.esc(sigungu)} 다른 {sub}</h2>' + chips(others)) if others else ""

    body = f"""<div class="container" style="padding:20px 16px 40px;max-width:720px;margin:0 auto;">
  <nav style="font-size:.82rem;color:#6B7280;margin-bottom:14px;">
    <a href="../../index.html" style="color:#6B7280;">홈</a> › {g.esc(sido)} › <a href="../index.html" style="color:#6B7280;">{g.esc(sigungu)}</a> › {g.esc(name)}
  </nav>
  <h1 style="font-size:1.4rem;font-weight:800;margin-bottom:6px;">📷 {g.esc(full)} 단속카메라</h1>
  <p style="color:#374151;line-height:1.75;margin:12px 0;">{g.esc(intro)}</p>
  <ul style="color:#374151;line-height:1.8;font-size:.92rem;">{items}</ul>

  {g.MOBILE_AD}

  {"".join(rows)}

  {other_html}
  <h2 style="font-size:1.05rem;margin-top:24px;">자주 묻는 질문</h2>
  {faq_html}
</div>
{STYLE}
"""
    head = g.page_head(title, g.esc(desc[:155]), canonical, "../../")
    foot = g.footer_html("../../").replace("<footer", RELATED + "\n<footer", 1)
    return head + "<body>\n\n" + g.HEADER_TMPL.format(root="../../") + "\n" + g.wrap_side(body) + foot


def add_related(path):
    s = path.read_text(encoding="utf-8")
    if "<!-- crosslinks-2026-11 -->" not in s and "<footer" in s:
        path.write_text(s.replace("<footer", RELATED + "\n<footer", 1), encoding="utf-8")


def run():
    cams = json.loads((g.DATA_DIR / "cameras.json").read_text(encoding="utf-8"))
    by_sgg = defaultdict(list)
    for c in cams:
        sido, sigungu = (c.get("시도명") or "").strip(), (c.get("시군구명") or "").strip()
        if sido and sigungu:
            by_sgg[(sido, sigungu)].append(c)

    AMBIGUOUS.update(k for k, v in Counter(sigungu for _, sigungu in by_sgg).items() if v > 1)
    new_paths, count = [], Counter()
    for (sido, sigungu), items in by_sgg.items():
        slug = g.slugify(sido, sigungu)
        blocks = []
        for kind, fn, folder, label in (("dong", dong_of, "동", "읍·면·동별 단속카메라"), ("road", road_of, "도로", "도로별 단속카메라")):
            groups = defaultdict(list)
            for c in items:
                key = fn(c)
                if key:
                    groups[key].append(c)
            groups = {k: v for k, v in groups.items() if len(v) >= MIN_ITEMS}
            ranked = sorted(groups, key=lambda k: (-len(groups[k]), k))
            if not ranked:
                continue
            out = g.DOCS_DIR / slug / folder
            out.mkdir(parents=True, exist_ok=True)
            for name in ranked:
                others = [(k, len(groups[k]), f"{quote(k)}.html") for k in ranked if k != name][:40]
                (out / f"{name}.html").write_text(area_page(sido, sigungu, slug, kind, name, groups[name], others), encoding="utf-8")
                new_paths.append(f"{slug}/{folder}/{name}.html")
                count[kind] += 1
            blocks.append(f'<h2 style="font-size:1.05rem;margin-top:26px;">{g.esc(sigungu)} {label}</h2>'
                          + chips([(k, len(groups[k]), f"{quote(folder)}/{quote(k)}.html") for k in ranked]))

        hub = g.DOCS_DIR / slug / "index.html"
        s = hub.read_text(encoding="utf-8")
        s = re.sub(re.escape(MARK_START) + ".*?" + re.escape(MARK_END), "", s, flags=re.S)
        if blocks:
            anchor = '<p id="camEmpty"'
            i = s.index(anchor)
            i = s.index("</p>", i) + 4
            s = s[:i] + MARK_START + "".join(blocks) + MARK_END + s[i:]
        hub.write_text(s, encoding="utf-8")

    for page in [g.DOCS_DIR / "index.html", g.DOCS_DIR / "about.html", g.DOCS_DIR / "privacy.html"] + [
            g.DOCS_DIR / g.slugify(*k) / "index.html" for k in by_sgg]:
        add_related(page)

    sm_path = g.DOCS_DIR / "sitemap.xml"
    sm = sm_path.read_text(encoding="utf-8")
    have = set(re.findall(r"<loc>([^<]+)</loc>", sm))
    lines = [f"  <url><loc>{g.BASE_URL}/{quote(p)}</loc><changefreq>monthly</changefreq><priority>0.6</priority></url>"
             for p in new_paths if f"{g.BASE_URL}/{quote(p)}" not in have]
    if lines:
        sm_path.write_text(sm.replace("</urlset>", "\n".join(lines) + "\n</urlset>"), encoding="utf-8")
    print(f"  읍면동 {count['dong']:,}개 + 도로 {count['road']:,}개 페이지, 사이트맵 +{len(lines):,}")


if __name__ == "__main__":
    run()
