"""在 Wikimedia Commons 搜索开放授权的成品照片候选，输出 JSON 供人工挑选。

用法: python3 tools/find_photos.py > /tmp/cb_photo_candidates.json
"""
import json
import re
import sys
import urllib.parse
import urllib.request

UA = "chinese-cookbook/1.0 (https://github.com/roryshanshan/chinese-cookbook)"
OK_LICENSE = re.compile(r"^(CC0|CC BY(-SA)? [0-9.]+|Public domain|PD)", re.I)

QUERIES = {
    "mapo-tofu": ["Mapo tofu", "麻婆豆腐"],
    "kung-pao-chicken": ["Kung pao chicken", "宫保鸡丁"],
    "twice-cooked-pork": ["Twice cooked pork", "回锅肉"],
    "yuxiang-pork": ["Yuxiang rousi", "鱼香肉丝", "Fish-fragrant pork"],
    "chopped-chili-fish-head": ["剁椒鱼头", "Duojiao yutou", "fish head chili"],
    "chili-fried-pork": ["辣椒炒肉", "Hunan pork pepper"],
    "mao-braised-pork": ["Hong shao rou", "毛氏红烧肉", "红烧肉"],
    "white-cut-chicken": ["White cut chicken", "白切鸡"],
    "steamed-sea-bass": ["Steamed fish Cantonese", "清蒸鲈鱼", "steamed sea bass"],
    "char-siu": ["Char siu", "叉烧"],
    "lychee-pork": ["荔枝肉", "Lychee pork"],
    "drunken-ribs": ["醉排骨", "Fuzhou spare ribs"],
    "oyster-omelette": ["Oyster omelette", "蚵仔煎", "海蛎煎"],
    "lion-head-meatballs": ["Lion's head meatballs", "狮子头"],
    "squirrel-mandarin-fish": ["Squirrel fish", "松鼠鳜鱼", "松鼠桂鱼"],
    "wuxi-spare-ribs": ["Wuxi spare ribs", "无锡排骨", "酱排骨"],
    "west-lake-vinegar-fish": ["West Lake fish in vinegar", "西湖醋鱼"],
    "dongpo-pork": ["Dongpo pork", "东坡肉"],
    "longjing-shrimp": ["Longjing shrimp", "龙井虾仁"],
    "sweet-sour-pork-tenderloin": ["糖醋里脊", "Sweet and sour pork"],
    "braised-prawns": ["油焖大虾", "braised prawns Chinese"],
    "scallion-lamb": ["葱爆羊肉", "lamb scallion stir fry"],
    "stinky-mandarin-fish": ["臭鳜鱼", "Stinky mandarin fish"],
    "hairy-tofu": ["毛豆腐", "Hairy tofu"],
    "huizhou-yipin-pot": ["一品锅", "Huizhou cuisine"],
}


def api(params):
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({**params, "format": "json"})
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    return json.load(urllib.request.urlopen(req, timeout=30))


def strip(html):
    return re.sub(r"<[^>]+>", "", html or "").strip()


def search(q, limit=12):
    d = api({"action": "query", "generator": "search", "gsrsearch": f"{q} filetype:bitmap", "gsrnamespace": 6,
             "gsrlimit": limit, "prop": "imageinfo", "iiprop": "url|size|extmetadata|mime", "iiurlwidth": 1280})
    out = []
    for p in (d.get("query", {}).get("pages", {}) or {}).values():
        ii = p.get("imageinfo", [{}])[0]
        md = ii.get("extmetadata", {})
        lic = strip(md.get("LicenseShortName", {}).get("value"))
        if ii.get("mime") not in ("image/jpeg", "image/png") or ii.get("width", 0) < 800:
            continue
        if not OK_LICENSE.match(lic):
            continue
        out.append({
            "title": p["title"], "page": ii.get("descriptionurl"), "thumb": ii.get("thumburl"),
            "w": ii.get("width"), "h": ii.get("height"), "license": lic,
            "license_url": md.get("LicenseUrl", {}).get("value", ""),
            "artist": strip(md.get("Artist", {}).get("value"))[:80], "index": p.get("index", 99),
        })
    return sorted(out, key=lambda x: x["index"])


if __name__ == "__main__":
    res = {}
    for rid, qs in QUERIES.items():
        seen, cands = set(), []
        for q in qs:
            for c in search(q):
                if c["title"] not in seen:
                    seen.add(c["title"])
                    cands.append(c)
        res[rid] = cands[:6]
        print(rid, len(cands), file=sys.stderr)
    json.dump(res, sys.stdout, ensure_ascii=False, indent=1)
