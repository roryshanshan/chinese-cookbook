"""由 data/recipes/*.json 生成：
    docs/            GitHub Pages 网站（首页、每道菜一页、步骤图 SVG）
    recipes/         在 GitHub 上直接阅读的 Markdown 版
    README.md        目录

用法: python3 tools/build.py
"""
import glob
import html
import json
import os
import re
import shutil
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import illustrate  # noqa: E402
from check import check  # noqa: E402

SITE = "https://roryshanshan.github.io/chinese-cookbook"
REPO = "https://github.com/roryshanshan/chinese-cookbook"

CUISINES = [
    ("chuan", "川菜", "四川 重庆", "一菜一格，百菜百味。麻辣只是开始，鱼香、怪味、家常、荔枝等二十多种复合味型才是川菜的底气。"),
    ("lu", "鲁菜", "山东", "八大菜系之首，明清宫廷菜的底子。善用大葱，讲究火候与吊汤，糖醋、爆、扒样样拿手。"),
    ("yue", "粤菜", "广东", "不时不食，追求食材本味。清、鲜、嫩、滑，一盘白切鸡、一尾清蒸鱼最见功力。"),
    ("su", "苏菜", "江苏", "刀工精细，咸中带甜。扬州的狮子头、苏州的松鼠鳜鱼、无锡的酱排骨，各有一方水土。"),
    ("zhe", "浙菜", "浙江", "清鲜细嫩，本味为上。菜名多有典故，一道菜就是一段西湖边的故事。"),
    ("min", "闽菜", "福建", "汤菜为先，擅用红糟、虾油、沙茶，酸甜调味别具一格，山海兼得。"),
    ("xiang", "湘菜", "湖南", "香辣、酸辣、咸鲜，油重色浓。剁辣椒和新鲜辣椒是湘菜的灵魂，下饭第一。"),
    ("hui", "徽菜", "安徽", "重油、重色、重火功。徽州人把山间野味和腌鲜发酵的智慧，做成了独一份的鲜香。"),
]
CNAME = {c[0]: c[1] for c in CUISINES}
DIFF = {1: "入门", 2: "简单", 3: "中等", 4: "进阶", 5: "挑战"}

e = html.escape


def yt_id(url):
    m = re.search(r"(?:v=|youtu\.be/)([\w-]{11})", url)
    return m.group(1) if m else None


def load():
    recipes, errors = [], []
    for f in sorted(glob.glob(os.path.join(ROOT, "data/recipes/*.json"))):
        d, errs = check(f)
        if errs:
            errors.append((f, errs))
        recipes.append(d)
    if errors:
        for f, errs in errors:
            print(f"✗ {os.path.basename(f)}")
            for x in errs:
                print("   ", x)
        sys.exit(1)
    for d in recipes:
        d["keys"] = [k if isinstance(k, str) else f'{k["how"]}：{k["why"]}' for k in d["keys"]]
    order = {c[0]: i for i, c in enumerate(CUISINES)}
    recipes.sort(key=lambda d: (order[d["cuisine"]], d["difficulty"], d["id"]))
    return recipes


def photos():
    p = os.path.join(ROOT, "data/photos.json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}


# ---------------------------------------------------------------- 网站
HEAD = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><meta name="description" content="{desc}">
<meta property="og:title" content="{title}"><meta property="og:description" content="{desc}">
{og_image}
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect x='10' y='4' width='44' height='56' rx='6' fill='%23B8321E'/%3E%3Ctext x='32' y='44' font-size='30' text-anchor='middle' fill='%23F2D58A' font-family='serif'%3E食%3C/text%3E%3C/svg%3E">
<link rel="stylesheet" href="{base}assets/style.css">
</head><body class="{body}">"""

FOOT = """<footer class="foot"><div class="wrap">
<p>内容以 <a href="{repo}/blob/main/LICENSE">CC BY-SA 4.0</a> 协议开放，欢迎转载与改进。成品照片来自 Wikimedia Commons，作者与授权见各页图注；视频版权归原作者所有，本站仅作引用。</p>
<p><a href="{repo}">在 GitHub 上参与贡献</a> · <a href="{repo}/issues">报告问题或点菜</a></p>
</div></footer>
<script src="{base}assets/app.js"></script></body></html>"""


def tag_board(cid, name, count):
    ch = name[0]
    return (f'<a class="board board-{cid}" href="#{cid}" aria-label="{name}，{count} 道">'
            f'<span class="board-cord" aria-hidden="true"></span>'
            f'<span class="board-face"><span class="board-ch">{ch}</span><span class="board-sub">菜</span></span>'
            f'<span class="board-count">{count} 道</span></a>')


# 按主料分类：看菜名和第一组食材的前两样；JSON 里写了 "kinds" 就以它为准
KINDS = [
    ("pork", "猪肉", re.compile(r"猪|五花|排骨|肋排|里脊|腰花|二刀肉|梅头|(?<![牛羊鸡])肉末|(?<![牛羊鸡])肉馅|腊肉|腊肠|扣肉|狮子头|圆子|樱桃肉|刀板香")),
    ("poultry", "鸡鸭", re.compile(r"鸡(?!蛋)|鸭|鸽")),
    ("beeflamb", "牛羊", re.compile(r"牛|羊")),
    ("seafood", "鱼虾", re.compile(r"鱼|虾|蟹|蛎|鳝|蛏|海参|鲍")),
    ("veg", "豆腐素菜", re.compile(r"豆腐|干丝|四季豆|豆角|笋|萝卜|地瓜|红薯|茄子")),
    ("staple", "主食汤甜", re.compile(r"面|饭|河粉|粉丝|汤|羹")),
]


def kinds(d):
    if d.get("kinds"):
        return d["kinds"]
    # 菜名加头两样主料；“鱼香”不是鱼，淀粉里的“红薯”不算素菜
    main = [i[0] for i in d["ingredients"][0]["items"] if "淀粉" not in i[0]][:2]
    text = (d["name"] + " " + " ".join(main)).replace("鱼香", "")
    return [k for k, _, rx in KINDS if rx.search(text)]


def card(d, ph, base=""):
    img = f'{base}photos/{d["id"]}.jpg' if d["id"] in ph else f'{base}steps/{d["id"]}/{len(d["steps"]):02d}.svg'
    cls = "card-img" if d["id"] in ph else "card-img card-img-svg"
    ingr = [i[0] for g in d["ingredients"] for i in g["items"]]
    words = " ".join([d["name"], d["en"], CNAME[d["cuisine"]], d["origin"], *d["flavor"], *ingr])
    return (f'<a class="card" href="{base}r/{d["id"]}.html" data-diff="{d["difficulty"]}" '
            f'data-kinds="{" ".join(kinds(d))}" data-words="{e(words.lower())}">'
            f'<span class="{cls}"><img src="{img}" alt="{e(d["name"])}" loading="lazy"></span>'
            f'<span class="card-body"><span class="card-name">{e(d["name"])}</span>'
            f'<span class="card-en">{e(d["en"])}</span>'
            f'<span class="card-meta"><span class="diff diff-{d["difficulty"]}">{DIFF[d["difficulty"]]}</span>'
            f'<span>{e(d["time"])}</span><span>{e(d["flavor"][0])}</span></span></span></a>')


def page_index(recipes, ph):
    by = {c[0]: [d for d in recipes if d["cuisine"] == c[0]] for c in CUISINES}
    n_steps = sum(len(d["steps"]) for d in recipes)
    out = [HEAD.format(title="八大菜系图解食谱", desc=f"{len(recipes)} 道中国经典名菜，{n_steps} 张步骤图解，附名厨视频。",
                       base="", body="home", og_image="")]
    out.append('<header class="hero"><div class="wrap hero-grid">'
               '<div class="hero-text">'
               '<h1>八大菜系<br>一步一图</h1>'
               f'<p class="lede">川鲁粤苏、浙闽湘徽，{len(recipes)} 道最有代表性的经典名菜。每一步都画成了图：什么火、下什么、炒到什么样，一眼就懂。再配上名厨的视频，照着做，就能端上桌。</p>'
               f'<p class="hero-stats"><b>{len(recipes)}</b> 道菜<b>{n_steps}</b> 张步骤图<b>8</b> 大菜系</p>'
               '</div>'
               '<nav class="boards" aria-label="按菜系浏览">' +
               "".join(tag_board(c[0], c[1], len(by[c[0]])) for c in CUISINES) +
               '</nav></div></header>')
    out.append('<div class="toolbar"><div class="wrap toolbar-in">'
               '<label class="search"><span class="sr">搜索菜名或口味</span>'
               '<input id="q" type="search" placeholder="搜菜名、口味或食材，比如：鱼、酸甜、豆腐" autocomplete="off"></label>'
               '<label class="easy"><input id="easy" type="checkbox"> 只看新手能做的</label>'
               '<div class="kinds" role="group" aria-label="按主料筛选">'
               '<button type="button" data-kind="" aria-pressed="true">全部</button>' +
               "".join(f'<button type="button" data-kind="{k}" aria-pressed="false">{n}</button>' for k, n, _ in KINDS) +
               '</div></div></div><main class="wrap">')
    for cid, name, region, desc in CUISINES:
        if not by[cid]:
            continue
        out.append(f'<section class="cuisine cuisine-{cid}" id="{cid}">'
                   f'<div class="cuisine-head"><h2>{name}</h2><p class="region">{region}</p><p class="cdesc">{desc}</p></div>'
                   '<div class="cards">' + "".join(card(d, ph) for d in by[cid]) + '</div></section>')
    out.append('<p class="empty" id="empty" hidden>没有找到符合条件的菜。换个关键词，或者点“全部”、取消“只看新手能做的”。</p>')
    out.append('<section class="howto"><h2>怎么看步骤图</h2><div class="legend">'
               '<div><img src="steps/mapo-tofu/04.svg" alt="步骤图示例" loading="lazy"></div>'
               '<ul><li><b>左上角</b>是步骤号和这一步的要点。</li>'
               '<li><b>右上角</b>是火力和这一步大约要多久：一朵火苗是小火，两朵中火，三朵大火。</li>'
               '<li><b>锅上方往下落的</b>是这一步要下锅的东西，倾斜的小碗表示倒入汤汁或调料。</li>'
               '<li><b>底部标签</b>写着下锅食材的名字和用量。</li>'
               '<li><b>红色箭头</b>表示翻炒、颠锅或翻面，气泡表示沸腾。</li></ul></div></section>')
    out.append('</main>')
    out.append(FOOT.format(repo=REPO, base=""))
    return "".join(out)


def stars(n):
    return '<span class="stars" aria-label="难度 %d / 5">%s</span>' % (n, "".join(
        f'<i class="{"on" if i < n else ""}"></i>' for i in range(5)))


def page_recipe(d, ph, prev, nxt):
    rid = d["id"]
    base = "../"
    p = ph.get(rid)
    og = f'<meta property="og:image" content="{SITE}/photos/{rid}.jpg">' if p else ""
    out = [HEAD.format(title=f'{d["name"]}的做法（{CNAME[d["cuisine"]]}）· 图解食谱', desc=e(d["intro"][:80]),
                       base=base, body=f"recipe cuisine-{d['cuisine']}", og_image=og)]
    out.append(f'<nav class="crumb wrap"><a href="{base}index.html">八大菜系图解食谱</a><span>/</span>'
               f'<a href="{base}index.html#{d["cuisine"]}">{CNAME[d["cuisine"]]}</a></nav>')
    out.append('<header class="rhead wrap"><div class="rtitle">'
               f'<p class="rcuisine"><span class="seal">{CNAME[d["cuisine"]]}</span>{e(d["origin"])}</p>'
               f'<h1>{e(d["name"])}</h1><p class="ren">{e(d["en"])}</p>'
               '<dl class="facts">'
               f'<div><dt>难度</dt><dd>{stars(d["difficulty"])} {DIFF[d["difficulty"]]}</dd></div>'
               f'<div><dt>用时</dt><dd>{e(d["time"])}</dd></div>'
               f'<div><dt>份量</dt><dd>{e(d["serves"])}</dd></div>'
               f'<div><dt>风味</dt><dd>{"、".join(e(x) for x in d["flavor"])}</dd></div></dl>'
               '<button class="btn-cook" type="button" data-open-cook>开始跟做</button>'
               '</div>')
    if p:
        cap = ("AI 生成的示意图，不是实拍，实际做出来以步骤为准" if p.get("ai") else
               f'图：{e(p["artist"] or "佚名")}，<a href="{e(p["page"])}">Wikimedia Commons</a>，'
               f'<a href="{e(p.get("license_url") or p["page"])}">{e(p["license"])}</a>')
        out.append(f'<figure class="rphoto"><img src="{base}photos/{rid}.jpg" alt="{e(d["name"])}成品">'
                   f'<figcaption>{cap}</figcaption></figure>')
    else:
        out.append(f'<figure class="rphoto rphoto-svg"><img src="{base}steps/{rid}/{len(d["steps"]):02d}.svg" alt="{e(d["name"])}成品示意"></figure>')
    out.append('</header><main class="wrap rbody">')
    out.append(f'<section class="intro"><p>{e(d["intro"])}</p></section>')
    out.append('<section class="keys"><h2>做好这道菜的三个关键</h2><ol>' +
               "".join(f"<li>{e(k)}</li>" for k in d["keys"]) + '</ol></section>')
    # 食材
    out.append(f'<section class="ingr" id="ingredients" data-rid="{rid}"><h2>准备食材</h2>'
               '<p class="hint">点一下打勾，买菜、备料时用。勾选状态会保存在这台设备上。</p>')
    for gi, grp in enumerate(d["ingredients"]):
        out.append(f'<h3>{e(grp["group"])}</h3><ul class="checklist">')
        for ii, (n, q, note) in enumerate(grp["items"]):
            key = f"{gi}-{ii}"
            out.append(f'<li><label><input type="checkbox" data-k="{key}"><span class="iname">{e(n)}</span>'
                       f'<span class="iq">{e(q)}</span>' + (f'<span class="inote">{e(note)}</span>' if note else "") + '</label></li>')
        out.append('</ul>')
    out.append('<h3>器具</h3><p class="tools">' + "、".join(e(t) for t in d["tools"]) + '</p></section>')
    # 步骤
    out.append(f'<section class="steps"><div class="steps-head"><h2>步骤</h2>'
               f'<button class="btn-ghost" type="button" data-open-cook>全屏跟做</button></div><ol class="steplist">')
    for i, s in enumerate(d["steps"], 1):
        out.append(f'<li class="step" id="step-{i}">'
                   f'<figure class="step-img"><img src="{base}steps/{rid}/{i:02d}.svg" alt="第 {i} 步图解：{e(s["title"])}" loading="lazy"></figure>'
                   f'<div class="step-text"><h3><span class="sn">{i}</span>{e(s["title"])}</h3><p>{e(s["text"])}</p>' +
                   (f'<p class="tip">{e(s["tip"])}</p>' if s.get("tip") else "") + '</div></li>')
    out.append('</ol></section>')
    # 问答
    if d["faq"]:
        out.append('<section class="faq"><h2>常见问题</h2>' + "".join(
            f'<details><summary>{e(f["q"])}</summary><p>{e(f["a"])}</p></details>' for f in d["faq"]) + '</section>')
    # 视频
    q = urllib.parse.quote(f'{d["name"]} 做法')
    out.append('<section class="videos"><h2>看视频学</h2><div class="vgrid">')
    for v in d["videos"]:
        vid = yt_id(v["url"])
        if vid:
            out.append(f'<div class="video"><button class="yt" type="button" data-yt="{vid}" aria-label="播放：{e(v["title"])}">'
                       f'<img src="https://i.ytimg.com/vi/{vid}/hqdefault.jpg" alt="" loading="lazy"><span class="play" aria-hidden="true"></span></button>'
                       f'<p><a href="{e(v["url"])}">{e(v["title"])}</a><span class="vby">{e(v.get("author", ""))} · {e(v.get("platform", "YouTube"))}</span></p></div>')
        else:
            out.append(f'<div class="video video-link"><p><a href="{e(v["url"])}">{e(v["title"])}</a>'
                       f'<span class="vby">{e(v.get("author", ""))} · {e(v.get("platform", ""))}</span></p></div>')
    out.append('</div><p class="more-v">更多视频：'
               f'<a href="https://search.bilibili.com/all?keyword={q}">在哔哩哔哩搜索“{e(d["name"])}”</a>　'
               f'<a href="https://www.youtube.com/results?search_query={q}">在 YouTube 搜索</a></p></section>')
    if d["refs"]:
        out.append('<section class="refs"><h2>参考资料</h2><ul>' + "".join(
            f'<li><a href="{e(r["url"])}">{e(r["title"])}</a></li>' for r in d["refs"]) + '</ul></section>')
    out.append('<nav class="pn">' +
               (f'<a class="prev" href="{prev["id"]}.html"><small>上一道</small>{e(prev["name"])}</a>' if prev else '<span></span>') +
               (f'<a class="next" href="{nxt["id"]}.html"><small>下一道</small>{e(nxt["name"])}</a>' if nxt else '<span></span>') +
               '</nav>')
    out.append(f'<p class="edit"><a href="{REPO}/blob/main/data/recipes/{rid}.json">发现错误？在 GitHub 上修改这道菜</a></p>')
    out.append('</main>')
    # 跟做模式
    out.append(f'<div class="cook" id="cook" hidden role="dialog" aria-modal="true" aria-label="{e(d["name"])}跟做模式">'
               f'<div class="cook-top"><b>{e(d["name"])}</b><span class="cook-pos" id="cook-pos"></span>'
               '<button type="button" class="cook-x" data-close-cook aria-label="退出跟做">退出</button></div>'
               '<div class="cook-stage" id="cook-stage"></div>'
               '<div class="cook-nav"><button type="button" id="cook-prev">上一步</button>'
               '<div class="cook-dots" id="cook-dots"></div><button type="button" id="cook-next">下一步</button></div></div>')
    out.append(FOOT.format(repo=REPO, base=base))
    return "".join(out)


# ---------------------------------------------------------------- Markdown
def md_recipe(d, ph):
    rid = d["id"]
    up = "../.."
    L = [f"# {d['name']}", "", f"> {CNAME[d['cuisine']]} · {d['origin']} · {d['en']}", ""]
    p = ph.get(rid)
    if p:
        L += [f'<img src="{up}/docs/photos/{rid}.jpg" alt="{d["name"]}" width="720">', "",
              "<sub>AI 生成的示意图，不是实拍</sub>" if p.get("ai") else
              f"<sub>图：{p['artist'] or '佚名'}，[Wikimedia Commons]({p['page']})，{p['license']}</sub>", ""]
    L += [f"| 难度 | 用时 | 份量 | 风味 |", "|---|---|---|---|",
          f"| {'★' * d['difficulty']}{'☆' * (5 - d['difficulty'])} {DIFF[d['difficulty']]} | {d['time']} | {d['serves']} | {'、'.join(d['flavor'])} |", "",
          f"📖 [网页版（带全屏跟做模式）]({SITE}/r/{rid}.html)", "", d["intro"], "", "## 做好这道菜的三个关键", ""]
    L += [f"{i}. {k}" for i, k in enumerate(d["keys"], 1)]
    L += ["", "## 准备食材", ""]
    for grp in d["ingredients"]:
        L += [f"**{grp['group']}**", "", "| 食材 | 用量 | 备注 |", "|---|---|---|"]
        L += [f"| {n} | {q} | {note} |" for n, q, note in grp["items"]]
        L += [""]
    L += [f"**器具**：{'、'.join(d['tools'])}", "", "## 步骤", ""]
    for i, s in enumerate(d["steps"], 1):
        L += [f"### {i}. {s['title']}", "", f'<img src="{up}/docs/steps/{rid}/{i:02d}.svg" alt="第 {i} 步" width="560">', "", s["text"], ""]
        if s.get("tip"):
            L += [f"> 💡 {s['tip']}", ""]
    if d["faq"]:
        L += ["## 常见问题", ""]
        for f in d["faq"]:
            L += [f"**{f['q']}**", "", f["a"], ""]
    L += ["## 看视频学", ""]
    for v in d["videos"]:
        vid = yt_id(v["url"])
        if vid:
            L += [f"[![{v['title']}](https://i.ytimg.com/vi/{vid}/mqdefault.jpg)]({v['url']})", "",
                  f"[{v['title']}]({v['url']}) — {v.get('author', '')}", ""]
        else:
            L += [f"- [{v['title']}]({v['url']}) — {v.get('author', '')}", ""]
    q = urllib.parse.quote(f"{d['name']} 做法")
    L += [f"更多：[哔哩哔哩搜索](https://search.bilibili.com/all?keyword={q}) · [YouTube 搜索](https://www.youtube.com/results?search_query={q})", ""]
    if d["refs"]:
        L += ["## 参考资料", ""] + [f"- [{r['title']}]({r['url']})" for r in d["refs"]] + [""]
    L += ["---", "", f"[← 返回目录]({up}/README.md)", ""]
    return "\n".join(L)


def md_readme(recipes, ph):
    n_steps = sum(len(d["steps"]) for d in recipes)
    L = ["# 八大菜系 · 图解食谱", "",
         f"**{len(recipes)} 道中国经典名菜，{n_steps} 张步骤图解，每道菜附名厨视频。**", "",
         f"🌐 **在线阅读：<{SITE}/>**（推荐，手机上也好用，带“全屏跟做”模式）", "",
         f'<a href="{SITE}/r/mapo-tofu.html"><img src="docs/steps/mapo-tofu/04.svg" width="420" alt="步骤图示例"></a>'
         f'<a href="{SITE}/r/mapo-tofu.html"><img src="docs/steps/mapo-tofu/05.svg" width="420" alt="步骤图示例"></a>', "",
         "每一步都画成了图：**右上角是火力和时长**，**锅上方落下的是这一步要下的料**，**底部标签写着用量**。看图就知道这一步该干什么。", ""]
    for cid, name, region, desc in CUISINES:
        rs = [d for d in recipes if d["cuisine"] == cid]
        if not rs:
            continue
        L += [f"## {name}（{region}）", "", desc, "", "| 菜名 | 难度 | 用时 | 风味 |", "|---|---|---|---|"]
        for d in rs:
            L.append(f"| [{d['name']}](recipes/{cid}/{d['id']}.md) | {'★' * d['difficulty']} | {d['time']} | {'、'.join(d['flavor'][:3])} |")
        L.append("")
    L += ["## 关于这个项目", "",
          "- 菜谱参考了经典做法、名厨视频与公开资料，每道菜都写明了用量、火候和判断标准，并整理了常见翻车原因。",
          "- 步骤图由 [`tools/illustrate.py`](tools/illustrate.py) 根据菜谱数据自动绘制，风格统一，改数据就能改图。",
          "- 成品照片来自 [Wikimedia Commons](https://commons.wikimedia.org/)，均为开放授权，作者与协议见各菜页面和 [CREDITS.md](CREDITS.md)；找不到实拍的几道用 AI 生成示意图，页面上有标注。",
          "- 视频链接到原作者的 YouTube 频道，版权归原作者；国内用户可点每道菜下方的哔哩哔哩搜索链接。", "",
          "## 参与贡献", "",
          "想加一道菜？复制 [`data/recipes/mapo-tofu.json`](data/recipes/mapo-tofu.json)，按 [AUTHORING.md](AUTHORING.md) 填写，然后：", "",
          "```bash", "python3 tools/check.py data/recipes/你的菜.json --sheet   # 校验并预览步骤图", "python3 tools/build.py                                   # 生成网站和 Markdown", "```", "",
          "只需要 Python 3，无第三方依赖。欢迎提 PR 或在 Issues 里点菜。", "",
          "## 授权", "", "文字与步骤图以 [CC BY-SA 4.0](LICENSE) 开放；代码以 MIT 协议开放；照片遵循各自的授权协议。", ""]
    return "\n".join(L)


def md_credits(recipes, ph):
    L = ["# 图片来源", "", "成品照片均来自 Wikimedia Commons，按各自的开放协议使用。", "", "| 菜 | 作者 | 协议 | 原图 |", "|---|---|---|---|"]
    for d in recipes:
        p = ph.get(d["id"])
        if p:
            if p.get("ai"):
                L.append(f"| {d['name']} | AI 生成示意图 | 不适用 | Commons 上没有合适的实拍照片 |")
                continue
            L.append(f"| {d['name']} | {p['artist'] or '佚名'} | [{p['license']}]({p.get('license_url') or p['page']}) | [{p['title']}]({p['page']}) |")
    L += ["", "没有列出的菜使用本项目自绘的成品示意图。步骤图全部由本项目绘制，以 CC BY-SA 4.0 开放。", ""]
    return "\n".join(L)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def main():
    recipes = load()
    ph = {k: v for k, v in photos().items() if os.path.exists(os.path.join(ROOT, "docs/photos", f"{k}.jpg"))}
    for sub in ("steps", "r"):
        shutil.rmtree(os.path.join(ROOT, "docs", sub), ignore_errors=True)
    shutil.rmtree(os.path.join(ROOT, "recipes"), ignore_errors=True)
    for d in recipes:
        for i, s in enumerate(d["steps"], 1):
            write(os.path.join(ROOT, f"docs/steps/{d['id']}/{i:02d}.svg"), illustrate.render(s["img"], i, d["id"]))
    for i, d in enumerate(recipes):
        prev = recipes[i - 1] if i else None
        nxt = recipes[i + 1] if i + 1 < len(recipes) else None
        write(os.path.join(ROOT, f"docs/r/{d['id']}.html"), page_recipe(d, ph, prev, nxt))
        write(os.path.join(ROOT, f"recipes/{d['cuisine']}/{d['id']}.md"), md_recipe(d, ph))
    write(os.path.join(ROOT, "docs/index.html"), page_index(recipes, ph))
    write(os.path.join(ROOT, "docs/.nojekyll"), "")
    write(os.path.join(ROOT, "README.md"), md_readme(recipes, ph))
    write(os.path.join(ROOT, "CREDITS.md"), md_credits(recipes, ph))
    n = sum(len(d["steps"]) for d in recipes)
    print(f"✓ 生成 {len(recipes)} 道菜，{n} 张步骤图，{len(ph)} 张成品照片")


if __name__ == "__main__":
    main()
