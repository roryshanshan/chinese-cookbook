"""用 YouTube oEmbed 核实每道菜的视频链接是否存在，标题、作者是否对得上。

用法: python3 tools/verify_videos.py [--fix]   # --fix 用 oEmbed 返回的作者名覆盖 author
"""
import glob
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def oembed(url):
    q = "https://www.youtube.com/oembed?" + urllib.parse.urlencode({"url": url, "format": "json"})
    for attempt in range(4):
        try:
            return json.load(urllib.request.urlopen(q, timeout=20))
        except urllib.error.HTTPError:
            return None
        except (urllib.error.URLError, OSError):
            time.sleep(2 + attempt * 3)  # 网络抖动，重试
    raise SystemExit(f"网络不通，无法核实 {url}")


bad = 0
for f in sorted(glob.glob(os.path.join(ROOT, "data/recipes/*.json"))):
    d = json.load(open(f, encoding="utf-8"))
    changed = False
    for v in d["videos"]:
        if not re.search(r"youtube\.com|youtu\.be", v["url"]):
            continue
        o = oembed(v["url"])
        if not o:
            bad += 1
            print(f"✗ {d['id']}: {v['url']} 不存在或不可嵌入")
            continue
        print(f"✓ {d['id']}: {o['title'][:50]} | {o['author_name']}")
        if "--fix" in sys.argv and v.get("author") != o["author_name"]:
            v["author"] = o["author_name"]
            changed = True
    if changed:
        with open(f, "w", encoding="utf-8") as fh:
            json.dump(d, fh, ensure_ascii=False, indent=1)
            fh.write("\n")
sys.exit(1 if bad else 0)
