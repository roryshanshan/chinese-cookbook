"""步骤图解绘制器：把菜谱里每一步的 `img` 描述渲染成统一风格的 SVG 插画。

描述格式（全部字段可选，scene 除外）：
    {
      "scene": "wok",            # 场景/器具，见 SCENES
      "fire": 3,                 # 火力 0 关火 / 1 小火 / 2 中火 / 3 大火
      "time": "2 分钟",          # 时长或温度，显示在右上角
      "in":  [ITEM, ...],        # 已经在器具里的食材
      "add": [ITEM, ...],        # 正在加入的食材（从上方落下）
      "pour": ITEM,              # 正在倒入的液体（小碗倾倒）
      "liquid": "stock",         # 器具里的汤汁/油的颜色
      "act": ["stir"],           # 动作标记，见 ACTS
      "tag": "炒出红油"          # 一句话要点，显示在步骤号旁
    }
    ITEM = {"n": "五花肉", "s": "slice", "c": "pork_belly", "q": "300g", "k": 7, "z": 1.0}
        n 名称  s 形状(见 SHAPES)  c 颜色(见 COLORS 或 #hex)  q 用量  k 数量  z 缩放
"""
import math
import random

W, H = 640, 400
FONT = "'PingFang SC','Hiragino Sans GB','Noto Sans SC','Source Han Sans SC','Microsoft YaHei',sans-serif"
ACCENT = "#E4572E"
RED = "#C8102E"
INK = "#3B2A20"

COLORS = {
    "pork": "#E9A39D", "pork_belly": "#C9605A", "pork_cooked": "#C98B6B", "braised": "#8E3B1F",
    "beef": "#9E3B2E", "lamb": "#A9584A", "chicken": "#F3D6B4", "chicken_skin": "#F2CF7A",
    "duck": "#E7C49A", "roast": "#A8432A", "char_siu": "#A8322B", "ham": "#C2453C",
    "fish": "#B9C3C9", "fish_meat": "#F6EEE6", "fish_fried": "#D98E2E", "shrimp": "#F08A5D",
    "shrimp_raw": "#D8D3C8", "oyster": "#CFC6B8", "tofu": "#FFF4D6", "tofu_fried": "#E2A84B",
    "mao_tofu": "#F4F1EA", "egg": "#FFD54A", "egg_white": "#FFFDF5",
    "scallion": "#5DAE4B", "scallion_white": "#EEF3DC", "chili": "#D62F25", "green_chili": "#6BAA3A",
    "dried_chili": "#B3261E", "garlic": "#F4EBD6", "ginger": "#E8C77E", "peanut": "#D8A56A",
    "sichuan_pepper": "#7B2A1E", "star_anise": "#6B3A22", "cinnamon": "#8A4B2A", "sesame": "#F0E2C0",
    "greens": "#3E8E41", "cabbage": "#DCEBC2", "cucumber": "#4F9A47", "carrot": "#F28C28",
    "bamboo": "#E9D9A6", "mushroom": "#8A5A3B", "lotus": "#F1E6D2", "potato": "#EBCB8B",
    "tea": "#7FA650", "cilantro": "#4C9A3B", "litchi": "#F2E3D0", "water_chestnut": "#F7F2E4",
    "water": "#CFE6F2", "stock": "#EBD3A0", "milk_stock": "#F3EEE2", "oil": "#F2C14E",
    "red_oil": "#C4301E", "doubanjiang": "#9A2A1A", "soy": "#4A2511", "dark_soy": "#2E160A",
    "vinegar": "#5A2E1A", "rice_wine": "#E3CF9C", "sugar": "#FFFFFF", "rock_sugar": "#FBF6E9",
    "salt": "#F7F7F7", "starch": "#F4F1EA", "starch_slurry": "#ECE6D8", "caramel": "#B5651D",
    "sweet_sour": "#E0503A", "ketchup": "#C8261E", "brown_sauce": "#7A3E1C", "honey": "#E8A93A",
    "fried_golden": "#D9902F", "chopped_chili": "#E0341F", "black_bean": "#2B1E1A",
    "sacha": "#A0522D", "red_yeast": "#B3202A", "white": "#FAFAFA", "flour": "#F7F3EA",
    "batter": "#F1E3BE", "sweet_potato_starch": "#EFEADF",
}


def color(c):
    if not c:
        return "#C9A27E"
    if c.startswith("#"):
        return c
    if c not in COLORS:
        raise ValueError(f"未知颜色: {c}")
    return COLORS[c]


def _rgb(h):
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def shade(h, f):
    """f>0 提亮，f<0 压暗。"""
    r = _rgb(h)
    if f >= 0:
        r = [int(v + (255 - v) * f) for v in r]
    else:
        r = [int(v * (1 + f)) for v in r]
    return "#%02X%02X%02X" % tuple(max(0, min(255, v)) for v in r)


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def g(x, y, rot=0, z=1.0, body=""):
    return f'<g transform="translate({x:.1f},{y:.1f}) rotate({rot:.0f}) scale({z:.2f})">{body}</g>'


# ---------------------------------------------------------------- 食材形状
def sh_cube(c, r):
    s = 12
    return (f'<polygon points="0,{-s} {s},{-s/2} 0,0 {-s},{-s/2}" fill="{shade(c,.25)}"/>'
            f'<polygon points="{-s},{-s/2} 0,0 0,{s} {-s},{s/2}" fill="{c}"/>'
            f'<polygon points="0,0 {s},{-s/2} {s},{s/2} 0,{s}" fill="{shade(c,-.15)}"/>'
            f'<polygon points="0,{-s} {s},{-s/2} {s},{s/2} 0,{s} {-s},{s/2} {-s},{-s/2}" fill="none" stroke="{shade(c,-.35)}" stroke-width="1"/>')


def sh_slice(c, r, cname=""):
    if cname in ("pork_belly",):
        return ('<rect x="-19" y="-8" width="38" height="16" rx="5" fill="#F7E7D7" stroke="#C99A86" stroke-width="1"/>'
                '<rect x="-19" y="-2" width="38" height="5" fill="#C9605A"/>'
                '<rect x="-19" y="5" width="38" height="3" fill="#B5524C"/>')
    return (f'<rect x="-19" y="-7" width="38" height="14" rx="6" fill="{c}" stroke="{shade(c,-.3)}" stroke-width="1"/>'
            f'<rect x="-14" y="-4" width="20" height="3" rx="1.5" fill="{shade(c,.35)}" opacity=".7"/>')


def sh_strip(c, r):
    return f'<rect x="-22" y="-2.6" width="44" height="5.2" rx="2.6" fill="{c}" stroke="{shade(c,-.3)}" stroke-width=".8"/>'


def sh_chunk(c, r):
    pts = []
    for i in range(8):
        a = i / 8 * math.tau
        rad = 14 + r.uniform(-4, 4)
        pts.append(f"{rad*math.cos(a):.1f},{rad*math.sin(a)*.85:.1f}")
    return (f'<polygon points="{" ".join(pts)}" fill="{c}" stroke="{shade(c,-.3)}" stroke-width="1" stroke-linejoin="round"/>'
            f'<ellipse cx="-4" cy="-4" rx="6" ry="3" fill="{shade(c,.35)}" opacity=".6"/>')


def sh_ball(c, r):
    return (f'<circle r="22" fill="{c}" stroke="{shade(c,-.35)}" stroke-width="1.2"/>'
            f'<circle cx="6" cy="6" r="2" fill="{shade(c,-.25)}"/><circle cx="-8" cy="5" r="1.6" fill="{shade(c,-.25)}"/>'
            f'<ellipse cx="-7" cy="-9" rx="8" ry="5" fill="{shade(c,.4)}" opacity=".7"/>')


def sh_mince(c, r):
    return f'<circle r="{r.uniform(2.6,4.4):.1f}" fill="{c}" stroke="{shade(c,-.3)}" stroke-width=".6"/>'


def sh_grain(c, r):
    return f'<circle r="2.2" fill="{c}" stroke="{shade(c,-.3)}" stroke-width=".5"/>'


def sh_ring(c, r):
    return (f'<circle r="6" fill="{shade(c,.55)}" stroke="{c}" stroke-width="3"/>')


def sh_segment(c, r):
    return (f'<rect x="-9" y="-4.5" width="18" height="9" rx="3" fill="{c}" stroke="{shade(c,-.3)}" stroke-width=".8"/>'
            f'<ellipse cx="9" cy="0" rx="2" ry="4.5" fill="{shade(c,.4)}"/>')


def sh_chili(c, r):
    return (f'<path d="M-17,1 Q-2,-9 16,-2 Q3,7 -17,1 Z" fill="{c}" stroke="{shade(c,-.35)}" stroke-width="1"/>'
            f'<path d="M-6,-3 Q2,-6 10,-3" stroke="{shade(c,.4)}" stroke-width="1.5" fill="none" opacity=".7"/>'
            '<path d="M-17,1 l-6,-3" stroke="#5E8C31" stroke-width="3" stroke-linecap="round"/>')


def sh_clove(c, r):
    return (f'<path d="M0,-11 C8,-6 9,6 0,9 C-9,6 -8,-6 0,-11 Z" fill="{c}" stroke="{shade(c,-.3)}" stroke-width="1"/>'
            f'<path d="M0,-9 L0,7" stroke="{shade(c,-.15)}" stroke-width="1"/>')


def sh_peanut(c, r):
    return (f'<ellipse rx="8" ry="5.5" fill="{c}" stroke="{shade(c,-.35)}" stroke-width="1"/>'
            f'<line x1="0" y1="-5" x2="0" y2="5" stroke="{shade(c,-.25)}" stroke-width="1"/>')


def sh_paste(c, r):
    return (f'<path d="M-24,8 C-26,-6 -12,-16 0,-14 C14,-16 26,-4 24,8 C10,13 -10,13 -24,8 Z" fill="{c}" stroke="{shade(c,-.35)}" stroke-width="1"/>'
            f'<ellipse cx="-6" cy="-6" rx="8" ry="3.5" fill="{shade(c,.35)}" opacity=".7"/>')


def sh_powder(c, r):
    dots = "".join(f'<circle cx="{r.uniform(-18,18):.1f}" cy="{r.uniform(-2,8):.1f}" r="1.2" fill="{shade(c,-.15)}"/>' for _ in range(8))
    return f'<path d="M-24,9 Q0,-20 24,9 Z" fill="{c}" stroke="{shade(c,-.2)}" stroke-width="1"/>' + dots


def sh_leaf(c, r):
    return (f'<path d="M-20,0 C-10,-14 12,-12 20,0 C12,12 -10,14 -20,0 Z" fill="{c}" stroke="{shade(c,-.3)}" stroke-width="1"/>'
            f'<path d="M-18,0 L18,0" stroke="{shade(c,.35)}" stroke-width="1.4"/>')


def sh_shrimp(c, r):
    return (f'<path d="M-10,-12 A13,13 0 1,0 12,4" fill="none" stroke="{shade(c,-.3)}" stroke-width="12" stroke-linecap="round"/>'
            f'<path d="M-10,-12 A13,13 0 1,0 12,4" fill="none" stroke="{c}" stroke-width="10" stroke-linecap="round"/>'
            f'<path d="M-3,-14 l0,5 M6,-10 l-3,4 M11,-2 l-5,2 M10,7 l-5,-2" stroke="{shade(c,.35)}" stroke-width="1.4"/>'
            f'<path d="M12,4 l9,-3 l-2,9 z" fill="{shade(c,-.1)}"/>')


def sh_fish(c, r, cut=True):
    belly = shade(c, .45)
    cuts = ""
    if cut:
        cuts = "".join(f'<path d="M{x},-26 q-8,26 0,52" stroke="{shade(c,-.35)}" stroke-width="2" fill="none" opacity=".8"/>' for x in (-50, -25, 0, 25))
    return (f'<path d="M-95,0 C-60,-48 50,-46 80,-6 L118,-34 L110,0 L118,34 L80,6 C50,46 -60,48 -95,0 Z" fill="{c}" stroke="{shade(c,-.4)}" stroke-width="1.6"/>'
            f'<path d="M-90,4 C-50,34 40,34 78,6 C40,22 -50,22 -90,4 Z" fill="{belly}" opacity=".8"/>'
            f'<path d="M-20,-38 L10,-60 L35,-36 Z" fill="{shade(c,-.15)}" stroke="{shade(c,-.4)}" stroke-width="1"/>'
            f'<path d="M-62,-14 C-55,-2 -55,8 -62,18" stroke="{shade(c,-.35)}" stroke-width="2" fill="none"/>'
            f'<circle cx="-76" cy="-6" r="5" fill="#fff" stroke="#333" stroke-width="1.2"/><circle cx="-76" cy="-6" r="2.2" fill="#222"/>'
            + cuts)


def sh_fillet(c, r):
    return (f'<path d="M-22,-8 C-10,-14 14,-12 22,-4 C18,8 -12,12 -22,6 Z" fill="{c}" stroke="{shade(c,-.3)}" stroke-width="1"/>'
            f'<path d="M-12,-8 q4,8 0,16 M0,-10 q4,9 0,18 M12,-8 q4,8 0,14" stroke="{shade(c,-.12)}" stroke-width="1" fill="none"/>')


def sh_rib(c, r):
    return (f'<rect x="-15" y="-10" width="30" height="20" rx="8" fill="{c}" stroke="{shade(c,-.35)}" stroke-width="1"/>'
            '<rect x="-21" y="-3" width="42" height="6" rx="3" fill="#F3EBDD" stroke="#CBBFA8" stroke-width=".8"/>'
            f'<ellipse cx="-5" cy="-6" rx="6" ry="2.5" fill="{shade(c,.35)}" opacity=".7"/>')


def sh_chicken(c, r):
    d = shade(c, -.3)
    return (f'<ellipse cx="-58" cy="18" rx="30" ry="18" fill="{c}" stroke="{d}" stroke-width="1.5" transform="rotate(-25 -58 18)"/>'
            f'<ellipse cx="58" cy="18" rx="30" ry="18" fill="{c}" stroke="{d}" stroke-width="1.5" transform="rotate(25 58 18)"/>'
            f'<ellipse cx="0" cy="0" rx="72" ry="48" fill="{c}" stroke="{d}" stroke-width="1.6"/>'
            f'<circle cx="-82" cy="34" r="7" fill="#F5EFE4" stroke="{d}"/><circle cx="82" cy="34" r="7" fill="#F5EFE4" stroke="{d}"/>'
            f'<ellipse cx="-18" cy="-20" rx="30" ry="12" fill="{shade(c,.4)}" opacity=".6"/>'
            f'<path d="M-40,-30 Q0,-8 40,-30" stroke="{d}" stroke-width="1.4" fill="none" opacity=".6"/>')


def sh_duck(c, r):
    d = shade(c, -.3)
    return (f'<ellipse cx="0" cy="0" rx="80" ry="44" fill="{c}" stroke="{d}" stroke-width="1.6"/>'
            f'<path d="M-70,-10 C-100,-30 -110,-60 -92,-70 C-80,-74 -76,-60 -80,-44" stroke="{c}" stroke-width="16" fill="none" stroke-linecap="round"/>'
            f'<path d="M30,-24 C60,-30 76,-14 70,6" stroke="{d}" stroke-width="1.5" fill="none" opacity=".7"/>'
            f'<ellipse cx="-20" cy="-18" rx="30" ry="10" fill="{shade(c,.4)}" opacity=".6"/>')


def sh_drumstick(c, r):
    return (f'<ellipse cx="-4" cy="0" rx="17" ry="12" fill="{c}" stroke="{shade(c,-.3)}" stroke-width="1"/>'
            '<rect x="10" y="-3" width="14" height="6" rx="3" fill="#F3EBDD" stroke="#CBBFA8" stroke-width=".8"/>'
            '<circle cx="25" cy="-3" r="3.5" fill="#F3EBDD"/><circle cx="25" cy="3" r="3.5" fill="#F3EBDD"/>')


def sh_oyster(c, r):
    return (f'<path d="M-15,0 C-16,-10 -4,-13 4,-11 C14,-9 17,2 12,9 C4,14 -12,10 -15,0 Z" fill="{c}" stroke="{shade(c,-.35)}" stroke-width="1"/>'
            f'<path d="M-9,1 C-6,-6 4,-7 7,0" stroke="{shade(c,-.25)}" stroke-width="1.6" fill="none"/>')


def sh_noodle(c, r):
    return f'<path d="M-24,0 q6,-6 12,0 t12,0 t12,0 t12,0" stroke="{c}" stroke-width="4" fill="none" stroke-linecap="round"/>'


def sh_block(c, r, cname=""):
    if cname in ("pork_belly", "braised"):
        top = "#9C3F1E" if cname == "braised" else "#E8C9B3"
        side = [("#7E2F14", 5), ("#EBC9A0", 4), ("#8E3B1F", 7), ("#E4C097", 3), ("#7A2E15", 6)] if cname == "braised" else \
               [("#F5E2CF", 5), ("#C9605A", 6), ("#F2DCC8", 3), ("#B5524C", 7), ("#E8C2A8", 4)]
        y, bands = 0, ""
        for col, hgt in side:
            bands += f'<polygon points="-22,{y} 14,{y} 26,{y-8} 26,{y-8+hgt} 14,{y+hgt} -22,{y+hgt}" fill="{col}"/>'
            y += hgt
        return (f'<polygon points="-22,0 -10,-8 26,-8 14,0" fill="{top}" stroke="#6B2A12" stroke-width=".8"/>' + bands +
                f'<polygon points="-22,0 14,0 26,-8 26,{y-8} 14,{y} -22,{y}" fill="none" stroke="#6B2A12" stroke-width=".8"/>')
    return (f'<polygon points="-22,0 -10,-9 26,-9 14,0" fill="{shade(c,.25)}" stroke="{shade(c,-.35)}" stroke-width=".8"/>'
            f'<polygon points="-22,0 14,0 14,22 -22,22" fill="{c}" stroke="{shade(c,-.35)}" stroke-width=".8"/>'
            f'<polygon points="14,0 26,-9 26,13 14,22" fill="{shade(c,-.15)}" stroke="{shade(c,-.35)}" stroke-width=".8"/>')


def sh_mushroom(c, r):
    return (f'<ellipse rx="14" ry="11" fill="{c}" stroke="{shade(c,-.35)}" stroke-width="1"/>'
            f'<path d="M-6,-5 L6,5 M6,-5 L-6,5" stroke="{shade(c,.45)}" stroke-width="2.2"/>')


def sh_egg(c, r):
    return (f'<ellipse rx="11" ry="14" fill="{c}" stroke="{shade(c,-.3)}" stroke-width="1"/>'
            f'<ellipse cx="-3" cy="-5" rx="3" ry="4" fill="{shade(c,.5)}" opacity=".7"/>')


def sh_star(c, r):
    pts = []
    for i in range(16):
        a = i / 16 * math.tau
        rad = 11 if i % 2 == 0 else 4
        pts.append(f"{rad*math.cos(a):.1f},{rad*math.sin(a):.1f}")
    return f'<polygon points="{" ".join(pts)}" fill="{c}" stroke="{shade(c,-.3)}" stroke-width=".8"/>'


def sh_bar(c, r):
    return (f'<rect x="-34" y="-10" width="68" height="20" rx="7" fill="{c}" stroke="{shade(c,-.4)}" stroke-width="1.2"/>'
            f'<rect x="-34" y="-10" width="68" height="20" rx="7" fill="none" stroke="{shade(c,-.25)}" stroke-width="3" stroke-dasharray="2 9" opacity=".6"/>'
            f'<rect x="-26" y="-6" width="40" height="4" rx="2" fill="{shade(c,.35)}" opacity=".6"/>')


def sh_stick(c, r):
    return (f'<rect x="-18" y="-4" width="36" height="8" rx="3" fill="{c}" stroke="{shade(c,-.3)}" stroke-width=".8"/>'
            f'<path d="M-15,-1 L15,-1" stroke="{shade(c,.3)}" stroke-width="1.2"/>')


SHAPES = {
    "cube": (sh_cube, 9), "slice": (sh_slice, 7), "strip": (sh_strip, 14), "chunk": (sh_chunk, 7),
    "ball": (sh_ball, 4), "mince": (sh_mince, 28), "grain": (sh_grain, 26), "ring": (sh_ring, 10),
    "segment": (sh_segment, 9), "chili": (sh_chili, 6), "clove": (sh_clove, 5), "peanut": (sh_peanut, 12),
    "paste": (sh_paste, 1), "powder": (sh_powder, 1), "leaf": (sh_leaf, 6), "shrimp": (sh_shrimp, 7),
    "fish": (sh_fish, 1), "fillet": (sh_fillet, 7), "rib": (sh_rib, 7), "chicken": (sh_chicken, 1),
    "duck": (sh_duck, 1), "drumstick": (sh_drumstick, 5), "oyster": (sh_oyster, 9), "noodle": (sh_noodle, 8),
    "block": (sh_block, 4), "mushroom": (sh_mushroom, 5), "egg": (sh_egg, 3), "star": (sh_star, 3),
    "stick": (sh_stick, 4), "bar": (sh_bar, 4), "liquid": (None, 0),
}
BIG = {"fish": 230, "chicken": 180, "duck": 210}  # 整只食材的原始宽度


def draw_shape(item, x, y, rot, r, scale=1.0):
    s = item.get("s", "chunk")
    if s not in SHAPES:
        raise ValueError(f"未知形状: {s}")
    fn = SHAPES[s][0]
    c = color(item.get("c"))
    cname = item.get("c", "")
    if s in ("slice", "block"):
        body = fn(c, r, cname)
    elif s == "fish":
        body = fn(c, r, item.get("cut", True))
    else:
        body = fn(c, r)
    return g(x, y, rot, scale * item.get("z", 1.0), body)


# ---------------------------------------------------------------- 摆放
def scatter(items, region, r, max_total=40):
    """在椭圆区域里分散摆放食材，返回 (y, svg) 列表用于按深度排序。"""
    cx, cy, rx, ry = region
    out = []
    singles = [it for it in items if it.get("s") in BIG]
    pieces = [it for it in items if it.get("s") not in BIG and it.get("s") != "liquid"]
    for it in singles:
        scale = min(1.0, (2 * rx * 0.95) / BIG[it["s"]])
        out.append((cy - 100, draw_shape(it, cx, cy + 4, 0, r, scale)))
    placed = []
    budget = max_total
    for it in pieces:
        k = it.get("k", SHAPES[it["s"]][1])
        k = min(k, budget)
        budget -= k
        small = it["s"] in ("mince", "grain")
        for _ in range(k):
            for _try in range(30):
                a = r.uniform(0, math.tau)
                d = math.sqrt(r.uniform(0, 1))
                x = cx + rx * d * math.cos(a)
                y = cy + ry * d * math.sin(a)
                gap = 6 if small else 22 * it.get("z", 1.0)
                if all((x - px) ** 2 + ((y - py) * 1.6) ** 2 > gap ** 2 for px, py in placed) or small:
                    break
            if not small:
                placed.append((x, y))
            rot = 0 if it["s"] in ("cube", "paste", "powder", "block", "ball", "egg") else r.uniform(-60, 60)
            out.append((y, draw_shape(it, x, y, rot, r)))
    return out


# ---------------------------------------------------------------- 场景
def flames(cx, y, level, r):
    if not level:
        return ""
    out = ""
    n = 4 + level
    hgt = 12 + level * 9
    for i in range(n):
        x = cx - 55 + 110 * i / (n - 1)
        h = hgt * r.uniform(.75, 1.1)
        out += (f'<path d="M{x-7:.1f},{y} C{x-8:.1f},{y-h*.5:.1f} {x-2:.1f},{y-h*.7:.1f} {x:.1f},{y-h:.1f} '
                f'C{x+3:.1f},{y-h*.6:.1f} {x+8:.1f},{y-h*.45:.1f} {x+7:.1f},{y} Z" fill="#F57C1F" opacity=".95"/>'
                f'<path d="M{x-3.5:.1f},{y} C{x-4:.1f},{y-h*.3:.1f} {x:.1f},{y-h*.45:.1f} {x:.1f},{y-h*.55:.1f} '
                f'C{x+2:.1f},{y-h*.35:.1f} {x+4:.1f},{y-h*.25:.1f} {x+3.5:.1f},{y} Z" fill="#FFD23F"/>')
    return out


def burner(cx, y):
    return (f'<ellipse cx="{cx}" cy="{y+4}" rx="92" ry="14" fill="#2E2E2E"/>'
            f'<ellipse cx="{cx}" cy="{y}" rx="70" ry="10" fill="#4A4A4A" stroke="#222" stroke-width="2"/>')


def liquid_ellipse(cx, cy, rx, ry, col, op=.92):
    c = color(col)
    return (f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{c}" opacity="{op}"/>'
            f'<ellipse cx="{cx-rx*.3:.0f}" cy="{cy-ry*.35:.0f}" rx="{rx*.35:.0f}" ry="{ry*.22:.0f}" fill="#fff" opacity=".22"/>')


def scene_wok(spec, r, oil=False):
    fire = spec.get("fire", 2)
    back = burner(320, 288) + flames(320, 286, fire, r)
    back += ('<path d="M600,170 L476,172 L476,186 L600,190 Q614,180 600,170 Z" fill="#8B5A2B" stroke="#5E3A17" stroke-width="1.5"/>'
             '<rect x="462" y="171" width="22" height="16" rx="3" fill="#6E6E6E"/>'
             '<path d="M170,172 q-22,6 -4,18" stroke="#3A3A3A" stroke-width="6" fill="none" stroke-linecap="round"/>'
             '<path d="M168,178 C186,302 454,302 472,178 Z" fill="url(#gWok)"/>'
             '<ellipse cx="320" cy="178" rx="152" ry="50" fill="#5A5A5A" stroke="#262626" stroke-width="2"/>'
             '<ellipse cx="320" cy="182" rx="142" ry="44" fill="url(#gWokIn)"/>')
    liq = spec.get("liquid") or ("oil" if oil else None)
    if liq:
        back += liquid_ellipse(320, 188, 132 if oil else 118, 40 if oil else 32, liq, .9 if oil else .85)
    if oil:
        back += "".join(f'<circle cx="{320+r.uniform(-110,110):.0f}" cy="{188+r.uniform(-28,28):.0f}" r="{r.uniform(2,5):.1f}" fill="none" stroke="#fff" stroke-width="1.2" opacity=".75"/>' for _ in range(22))
    return back, (320, 186, 104, 28), (320, 140)


def scene_pan(spec, r):
    fire = spec.get("fire", 2)
    back = burner(310, 268) + flames(310, 266, fire, r)
    back += ('<rect x="470" y="192" width="140" height="16" rx="8" fill="#222"/>'
             '<path d="M145,200 L145,222 C150,262 470,262 475,222 L475,200 Z" fill="#2B2B2B"/>'
             '<ellipse cx="310" cy="200" rx="165" ry="58" fill="#3A3A3A" stroke="#1E1E1E" stroke-width="2"/>'
             '<ellipse cx="310" cy="203" rx="152" ry="51" fill="url(#gWokIn)"/>')
    if spec.get("liquid"):
        back += liquid_ellipse(310, 205, 140, 45, spec["liquid"], .85)
    return back, (310, 204, 124, 38), (310, 150)


def scene_pot(spec, r, clay=False):
    fire = spec.get("fire", 2)
    back = burner(320, 300 if clay else 322) + flames(320, 298 if clay else 318, fire, r)
    if clay:
        back += ('<ellipse cx="205" cy="190" rx="16" ry="9" fill="#5A2E19"/><ellipse cx="435" cy="190" rx="16" ry="9" fill="#5A2E19"/>'
                 '<path d="M200,180 C196,318 444,318 440,180 Z" fill="url(#gClay)"/>'
                 '<path d="M222,214 C232,268 270,290 300,294" stroke="#fff" stroke-width="6" opacity=".12" fill="none" stroke-linecap="round"/>'
                 '<ellipse cx="320" cy="180" rx="120" ry="32" fill="#4A2616" stroke="#2E160A" stroke-width="2"/>')
        cy, rx, ry = 183, 108, 26
    else:
        back += ('<rect x="186" y="190" width="30" height="10" rx="5" fill="#7D848B"/><rect x="424" y="190" width="30" height="10" rx="5" fill="#7D848B"/>'
                 '<path d="M205,175 L205,292 Q320,322 435,292 L435,175 Z" fill="url(#gPot)"/>'
                 '<ellipse cx="320" cy="175" rx="115" ry="30" fill="#E1E4E7" stroke="#8A9096" stroke-width="2"/>')
        cy, rx, ry = 178, 105, 25
    liq = spec.get("liquid", "water" if not clay else "stock")
    back += f'<ellipse cx="320" cy="{cy}" rx="{rx}" ry="{ry}" fill="#2A2A2A" opacity=".35"/>'
    back += liquid_ellipse(320, cy, rx - 2, ry - 1, liq)
    return back, (320, cy, rx - 20, ry - 9), (320, 120)


def scene_steamer(spec, r):
    fire = spec.get("fire", 3)
    back = burner(320, 322) + flames(320, 318, fire, r)
    slats = "".join(f'<line x1="{x}" y1="196" x2="{x}" y2="282" stroke="#B88A45" stroke-width="2"/>' for x in range(205, 440, 18))
    back += ('<path d="M190,185 L190,280 Q320,312 450,280 L450,185 Z" fill="#DDB675"/>' + slats +
             '<path d="M190,240 Q320,268 450,240" stroke="#B88A45" stroke-width="3" fill="none"/>'
             '<ellipse cx="320" cy="185" rx="130" ry="34" fill="#C99C55" stroke="#8E6A30" stroke-width="2"/>'
             '<ellipse cx="320" cy="188" rx="118" ry="29" fill="#8A6430"/>'
             '<ellipse cx="320" cy="190" rx="108" ry="25" fill="#FFFFFF" stroke="#D7DDE2" stroke-width="2"/>'
             '<ellipse cx="320" cy="190" rx="96" ry="21" fill="none" stroke="#2F5DA8" stroke-width="2"/>')
    if spec.get("liquid"):
        back += liquid_ellipse(320, 191, 90, 19, spec["liquid"], .8)
    return back, (320, 189, 90, 16), (320, 120)


def scene_board(spec, r):
    grain = "".join(f'<path d="M150,{y} q110,{r.uniform(-6,6):.0f} 230,0 t130,0" stroke="#C99456" stroke-width="1.2" fill="none" opacity=".55"/>' for y in range(178, 312, 22))
    back = ('<rect x="128" y="166" width="384" height="160" rx="22" fill="#B8864A"/>'
            '<rect x="128" y="152" width="384" height="160" rx="22" fill="#E2B77A" stroke="#B07C3E" stroke-width="2"/>' + grain +
            '<circle cx="490" cy="174" r="7" fill="#B8864A"/>')
    return back, (296, 238, 140, 52), (300, 110)


def knife(cutting):
    k = ('<g transform="translate(470,150) rotate(-18)">'
         '<path d="M-58,-34 L40,-34 L40,26 L-58,26 Q-64,-4 -58,-34 Z" fill="url(#gBlade)" stroke="#6F7880" stroke-width="1.5"/>'
         '<path d="M-58,22 L40,22" stroke="#F4F7F9" stroke-width="3"/>'
         '<circle cx="28" cy="-22" r="5" fill="#D9DEE2" stroke="#6F7880"/>'
         '<rect x="40" y="-24" width="66" height="22" rx="8" fill="#5A341A" stroke="#3A200E" stroke-width="1.5"/>'
         '<circle cx="62" cy="-13" r="2.5" fill="#D9DEE2"/><circle cx="86" cy="-13" r="2.5" fill="#D9DEE2"/></g>')
    if cutting:
        k += ''.join(f'<path d="M{x},{y} l-14,10" stroke="{ACCENT}" stroke-width="3.5" stroke-linecap="round"/>' for x, y in ((404, 196), (420, 206), (436, 214)))
    return k


def scene_bowl(spec, r):
    back = ('<ellipse cx="320" cy="270" rx="58" ry="11" fill="#E4E9ED" stroke="#C3CCD3" stroke-width="1.5"/>'
            '<path d="M180,176 C186,300 454,300 460,176 Z" fill="url(#gBowl)" stroke="#C3CCD3" stroke-width="1.5"/>'
            '<path d="M196,218 C230,256 410,256 444,218" stroke="#2F5DA8" stroke-width="5" fill="none"/>'
            '<path d="M210,240 C250,268 390,268 430,240" stroke="#2F5DA8" stroke-width="2" fill="none"/>'
            '<ellipse cx="320" cy="176" rx="140" ry="40" fill="#FFFFFF" stroke="#C3CCD3" stroke-width="2"/>'
            '<ellipse cx="320" cy="180" rx="128" ry="34" fill="#EEF1F3"/>')
    if spec.get("liquid"):
        back += liquid_ellipse(320, 184, 116, 28, spec["liquid"], .88)
    return back, (320, 182, 104, 24), (320, 120)


def scene_plate(spec, r):
    back = ('<ellipse cx="320" cy="244" rx="206" ry="74" fill="#000" opacity=".07"/>'
            '<ellipse cx="320" cy="234" rx="202" ry="72" fill="#FFFFFF" stroke="#CED6DC" stroke-width="2"/>'
            '<ellipse cx="320" cy="234" rx="184" ry="64" fill="none" stroke="#2F5DA8" stroke-width="3"/>'
            '<ellipse cx="320" cy="236" rx="160" ry="54" fill="#FBFBFA" stroke="#E6EAED" stroke-width="1.5"/>')
    if spec.get("liquid"):
        back += liquid_ellipse(320, 238, 150, 48, spec["liquid"], .9)
    return back, (320, 234, 138, 40), (320, 150)


def scene_tray(spec, r):
    back = ('<rect x="146" y="170" width="348" height="128" rx="26" fill="#000" opacity=".07"/>'
            '<rect x="146" y="160" width="348" height="128" rx="26" fill="#FFFFFF" stroke="#CED6DC" stroke-width="2"/>'
            '<rect x="164" y="174" width="312" height="100" rx="18" fill="#F1F3F4"/>')
    if spec.get("liquid"):
        back += f'<rect x="168" y="178" width="304" height="92" rx="16" fill="{color(spec["liquid"])}" opacity=".85"/>'
    return back, (320, 224, 130, 34), (320, 120)


def scene_oven(spec, r):
    back = ('<rect x="160" y="96" width="320" height="236" rx="18" fill="#3A3A3A" stroke="#1F1F1F" stroke-width="2"/>'
            '<rect x="160" y="96" width="320" height="34" rx="18" fill="#2A2A2A"/>'
            '<circle cx="196" cy="113" r="9" fill="#888"/><circle cx="226" cy="113" r="9" fill="#888"/>'
            '<rect x="370" y="106" width="86" height="16" rx="4" fill="#111"/>'
            '<rect x="186" y="146" width="268" height="164" rx="12" fill="url(#gOven)" stroke="#111" stroke-width="3"/>'
            '<line x1="196" y1="262" x2="444" y2="262" stroke="#555" stroke-width="3"/>'
            '<line x1="196" y1="270" x2="444" y2="270" stroke="#555" stroke-width="2"/>')
    return back, (320, 238, 100, 22), (320, 0)


def scene_none(spec, r):
    return "", (320, 220, 150, 60), (320, 120)


SCENES = {
    "wok": scene_wok, "fryer": lambda s, r: scene_wok(s, r, oil=True), "pan": scene_pan,
    "pot": scene_pot, "claypot": lambda s, r: scene_pot(s, r, clay=True), "steamer": scene_steamer,
    "board": scene_board, "bowl": scene_bowl, "plate": scene_plate, "tray": scene_tray,
    "oven": scene_oven, "table": scene_none,
}


# ---------------------------------------------------------------- 动作
def arrow(d, w=4.5):
    return (f'<path d="{d}" stroke="#fff" stroke-width="{w+4}" fill="none" stroke-linecap="round" opacity=".85"/>'
            f'<path d="{d}" stroke="{ACCENT}" stroke-width="{w}" fill="none" stroke-linecap="round" marker-end="url(#ah)"/>')


def steam(cx, top, n=3, big=True):
    out = ""
    for i in range(n):
        x = cx - (n - 1) * 26 + i * 52
        y = top + (i % 2) * 12
        out += (f'<path d="M{x},{y} c-12,-14 12,-24 0,-38 c-12,-14 12,-24 0,-38" stroke="#AEBBC4" stroke-width="{7 if big else 5}" '
                f'fill="none" stroke-linecap="round" opacity=".55"/>')
    return out


def act_overlay(acts, region, spec, r, scene):
    cx, cy, rx, ry = region
    out = ""
    for a in acts:
        if a == "stir":
            out += arrow(f"M{cx-rx*.75:.0f},{cy+ry*.2:.0f} A{rx*.8:.0f},{ry*1.1:.0f} 0 0,0 {cx+rx*.7:.0f},{cy+ry*.6:.0f}")
            out += arrow(f"M{cx+rx*.75:.0f},{cy-ry*.3:.0f} A{rx*.8:.0f},{ry*1.1:.0f} 0 0,0 {cx-rx*.6:.0f},{cy-ry*.8:.0f}")
        elif a == "mix":
            out += arrow(f"M{cx-60},{cy-6} A62,22 0 1,0 {cx-8},{cy-22}")
            out += ('<line x1="420" y1="70" x2="350" y2="182" stroke="#8B5A2B" stroke-width="6" stroke-linecap="round"/>'
                    '<line x1="440" y1="78" x2="362" y2="186" stroke="#A0703C" stroke-width="6" stroke-linecap="round"/>')
        elif a == "toss":
            out += arrow(f"M{cx-rx-10:.0f},{cy-30:.0f} Q{cx},{cy-170:.0f} {cx+rx+5:.0f},{cy-40:.0f}", 5)
        elif a in ("boil", "simmer"):
            n = 16 if a == "boil" else 6
            out += "".join(f'<circle cx="{cx+r.uniform(-rx,rx)*.95:.0f}" cy="{cy+r.uniform(-ry,ry)*.9:.0f}" r="{r.uniform(2.5,6):.1f}" fill="#fff" fill-opacity=".35" stroke="#fff" stroke-width="1.4" opacity=".9"/>' for _ in range(n))
            out += steam(cx, cy - ry - 18, 3 if a == "boil" else 2, a == "boil")
        elif a == "steam":
            out += steam(cx, cy - ry - 26, 3)
        elif a == "heat":
            out += "".join(f'<path d="M{x},{cy-ry-12} q6,-8 0,-16 t0,-16" stroke="{ACCENT}" stroke-width="2.5" fill="none" opacity=".7" stroke-linecap="round"/>' for x in (cx - 50, cx, cx + 50))
        elif a == "flip":
            out += arrow(f"M{cx-40},{cy-ry-40} A44,26 0 0,1 {cx+44},{cy-ry-30}")
            out += arrow(f"M{cx+40},{cy+ry+24} A44,26 0 0,1 {cx-44},{cy+ry+16}")
        elif a in ("press", "smash"):
            for dx in (-40, 40):
                out += arrow(f"M{cx+dx},{cy-ry-70} L{cx+dx},{cy-ry-22}")
        elif a == "skim":
            out += "".join(f'<circle cx="{cx+r.uniform(-50,60):.0f}" cy="{cy+r.uniform(-8,8):.0f}" r="{r.uniform(4,9):.1f}" fill="#F3E9D6" opacity=".95"/>' for _ in range(8))
            out += (f'<g transform="translate({cx+70},{cy-10}) rotate(-30)"><ellipse rx="26" ry="11" fill="#C9CED3" stroke="#7D848B" stroke-width="2"/>'
                    '<line x1="22" y1="-4" x2="110" y2="-40" stroke="#7D848B" stroke-width="6" stroke-linecap="round"/></g>')
        elif a == "wait":
            out += ('<g transform="translate(548,250)"><circle r="34" fill="#fff" stroke="#3B2A20" stroke-width="4"/>'
                    '<line x1="0" y1="0" x2="0" y2="-20" stroke="#3B2A20" stroke-width="4" stroke-linecap="round"/>'
                    f'<line x1="0" y1="0" x2="15" y2="8" stroke="{ACCENT}" stroke-width="4" stroke-linecap="round"/>'
                    '<rect x="-6" y="-46" width="12" height="9" rx="2" fill="#3B2A20"/></g>')
        elif a == "cover":
            pass  # 由 lid 处理
        elif a == "drain":
            out += "".join(f'<path d="M{cx+dx},{cy+ry+70} q-5,9 0,13 q5,-4 0,-13 Z" fill="{color(spec.get("liquid") or "water")}" stroke="#7FA9C2" stroke-width="1"/>' for dx in (-50, 0, 50))
        elif a == "cut":
            pass  # 在刀具处绘制
        elif a == "lid":
            pass
        else:
            raise ValueError(f"未知动作: {a}")
    return out


def lid(scene, region):
    cx, cy, rx, ry = region
    if scene in ("pot", "claypot", "steamer", "wok", "pan"):
        lrx = {"pot": 120, "claypot": 124, "steamer": 134, "wok": 146, "pan": 158}[scene]
        top = cy - 14
        col = "#C99C55" if scene == "steamer" else ("#5A2E19" if scene == "claypot" else "#D5D9DD")
        weave = ""
        if scene == "steamer":
            weave = "".join(f'<line x1="{cx-lrx+20+i*24}" y1="{top-30}" x2="{cx-lrx+40+i*24}" y2="{top+14}" stroke="#A97E3B" stroke-width="2" opacity=".6"/>' for i in range(lrx // 12 - 2))
        return (f'<path d="M{cx-lrx},{top} Q{cx},{top-80} {cx+lrx},{top} Q{cx},{top+30} {cx-lrx},{top} Z" fill="{col}" stroke="{shade(col,-.35)}" stroke-width="2"/>' + weave +
                f'<ellipse cx="{cx}" cy="{top-46}" rx="16" ry="7" fill="{shade(col,-.25)}"/>'
                f'<path d="M{cx-lrx*.6:.0f},{top-18} Q{cx-lrx*.3:.0f},{top-46} {cx},{top-50}" stroke="#fff" stroke-width="5" fill="none" opacity=".35" stroke-linecap="round"/>')
    return ""


def pour_cup(item):
    c = color(item.get("c", "water"))
    return ('<g transform="translate(168,96) rotate(38)">'
            '<path d="M-34,-14 C-32,18 32,18 34,-14 Z" fill="#FFFFFF" stroke="#AEB8BF" stroke-width="2"/>'
            '<path d="M-30,0 C-20,12 20,12 30,0" stroke="#2F5DA8" stroke-width="3" fill="none"/>'
            f'<ellipse cx="0" cy="-14" rx="34" ry="9" fill="{c}" stroke="#AEB8BF" stroke-width="2"/></g>'
            f'<path d="M196,92 C222,96 238,120 250,170" stroke="{c}" stroke-width="8" fill="none" stroke-linecap="round" opacity=".92"/>')


def falling(adds, r):
    out = []
    xs = [320] if len(adds) == 1 else [250 + 140 * i / (len(adds) - 1) for i in range(len(adds))]
    for it, x in zip(adds, xs):
        if it.get("s") == "liquid":
            continue
        s = it.get("s", "chunk")
        k = min(3 if s not in ("mince", "grain", "strip", "ring") else 6, it.get("k", 3))
        if s in BIG or s in ("paste", "powder"):
            k = 1
        for i in range(k):
            px = x + (i - (k - 1) / 2) * 24 + r.uniform(-4, 4)
            py = 92 + r.uniform(-10, 10) + (i % 2) * 14
            scale = .55 if s in BIG else .9
            out.append(f'<path d="M{px:.0f},{py-34:.0f} l0,14 M{px-8:.0f},{py-30:.0f} l0,9 M{px+8:.0f},{py-30:.0f} l0,9" stroke="#B9A48C" stroke-width="2" stroke-linecap="round" opacity=".8"/>')
            out.append(draw_shape(it, px, py, r.uniform(-30, 30) if s not in ("paste", "powder", "cube") else 0, r, scale))
    return "".join(out)


# ---------------------------------------------------------------- 标签
FIRE_TXT = {0: "关火", 1: "小火", 2: "中火", 3: "大火"}


def text_w(s, size):
    return sum(size if ord(ch) > 0x2E80 else size * .58 for ch in str(s))


def flame_icon(x, y, s=1.0):
    return (f'<path transform="translate({x},{y}) scale({s})" d="M0,8 C-7,8 -9,1 -6,-4 C-5,-1 -3,0 -2,-1 C-3,-6 0,-10 3,-12 C3,-7 8,-5 8,1 C8,6 4,8 0,8 Z" fill="{ACCENT}"/>')


def badges(spec, scene):
    out, x = "", W - 24
    parts = []
    stove = scene in ("wok", "fryer", "pan", "pot", "claypot", "steamer")
    if stove and "fire" in spec or (stove and scene != "steamer"):
        parts.append(("fire", spec.get("fire", 2 if scene != "steamer" else 3)))
    if spec.get("time"):
        parts.append(("time", spec["time"]))
    for kind, val in reversed(parts):
        if kind == "fire":
            label = FIRE_TXT[val]
            n = max(val, 1)
            w = 26 + n * 14 + text_w(label, 17)
            x -= w
            out += f'<rect x="{x:.0f}" y="24" width="{w:.0f}" height="36" rx="18" fill="#fff" stroke="#EAD9C4" stroke-width="1.5"/>'
            for i in range(n):
                out += flame_icon(x + 20 + i * 14, 42, .95 if val else .95) if val else f'<circle cx="{x+20:.0f}" cy="42" r="6" fill="none" stroke="#9AA" stroke-width="2"/>'
            out += f'<text x="{x+16+n*14:.0f}" y="48" font-size="17" font-weight="600" fill="{INK}">{label}</text>'
        else:
            w = 44 + text_w(val, 17)
            x -= w
            out += (f'<rect x="{x:.0f}" y="24" width="{w:.0f}" height="36" rx="18" fill="#fff" stroke="#EAD9C4" stroke-width="1.5"/>'
                    f'<circle cx="{x+20:.0f}" cy="42" r="8" fill="none" stroke="{INK}" stroke-width="2"/>'
                    f'<path d="M{x+20:.0f},37 L{x+20:.0f},42 L{x+24:.0f},44" stroke="{INK}" stroke-width="2" fill="none" stroke-linecap="round"/>'
                    f'<text x="{x+34:.0f}" y="48" font-size="17" font-weight="600" fill="{INK}">{esc(val)}</text>')
        x -= 8
    return out, x


def chips(spec):
    items = list(spec.get("add", []))
    if spec.get("pour"):
        items.append(spec["pour"])
    if not items:
        items = list(spec.get("in", []))
    labels = []
    for it in items:
        t = it.get("n", "")
        if it.get("q"):
            t += f" {it['q']}"
        labels.append((t, color(it.get("c"))))
    if not labels:
        return ""
    size = 15
    widths = [text_w(t, size) + 34 for t, _ in labels]
    while sum(widths) + 8 * (len(widths) - 1) > W - 40 and size > 11:
        size -= 1
        widths = [text_w(t, size) + 30 for t, _ in labels]
    total = sum(widths) + 8 * (len(widths) - 1)
    x = (W - total) / 2
    out = ""
    for (t, c), w in zip(labels, widths):
        out += (f'<rect x="{x:.0f}" y="350" width="{w:.0f}" height="30" rx="15" fill="#fff" stroke="#EAD9C4" stroke-width="1.5"/>'
                f'<circle cx="{x+16:.0f}" cy="365" r="6" fill="{c}" stroke="{shade(c,-.35)}" stroke-width="1"/>'
                f'<text x="{x+28:.0f}" y="{365+size*.36:.0f}" font-size="{size}" fill="{INK}">{esc(t)}</text>')
        x += w + 8
    return out


DEFS = """<defs>
<marker id="ah" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="4" markerHeight="4" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#E4572E"/></marker>
<linearGradient id="gWok" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#474747"/><stop offset="1" stop-color="#1C1C1C"/></linearGradient>
<radialGradient id="gWokIn" cx=".5" cy=".55" r=".6"><stop offset="0" stop-color="#4E4A46"/><stop offset="1" stop-color="#262626"/></radialGradient>
<linearGradient id="gPot" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#9AA1A8"/><stop offset=".35" stop-color="#E3E6E9"/><stop offset="1" stop-color="#8E959C"/></linearGradient>
<linearGradient id="gClay" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#5A2E19"/><stop offset=".4" stop-color="#8A4A2A"/><stop offset="1" stop-color="#4E2714"/></linearGradient>
<linearGradient id="gBowl" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#E8EDF0"/><stop offset=".4" stop-color="#FFFFFF"/><stop offset="1" stop-color="#DCE3E8"/></linearGradient>
<linearGradient id="gBlade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#B9C1C7"/><stop offset="1" stop-color="#E9EDF0"/></linearGradient>
<radialGradient id="gOven" cx=".5" cy=".6" r=".7"><stop offset="0" stop-color="#FFC46B"/><stop offset=".7" stop-color="#E0782E"/><stop offset="1" stop-color="#8A3414"/></radialGradient>
<filter id="soft" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="6"/></filter>
</defs>"""


def render(spec, step_no, seed="x"):
    r = random.Random(f"{seed}-{step_no}")
    scene = spec.get("scene", "table")
    if scene not in SCENES:
        raise ValueError(f"未知场景: {scene}")
    acts = spec.get("act", [])
    back, region, _ = SCENES[scene](spec, r)
    shadow = f'<ellipse cx="{region[0]}" cy="318" rx="190" ry="20" fill="#7A5A3A" opacity=".12" filter="url(#soft)"/>' if scene not in ("table", "oven") else ""
    parts = scatter(spec.get("in", []), region, r)
    if "toss" in acts:  # 把部分食材抛到空中
        moved = []
        for i, (y, s) in enumerate(parts):
            if i % 3 == 0:
                s = f'<g transform="translate(0,-{70 + (i % 5) * 12})">{s}</g>'
            moved.append((y, s))
        parts = moved
    parts.sort(key=lambda p: p[0])
    food = "".join(s for _, s in parts)
    overlay = act_overlay(acts, region, spec, r, scene)
    top = ""
    if "lid" in acts or "cover" in acts:
        top += lid(scene, region)
    if scene == "board":
        top += knife("cut" in acts)
    pour = ""
    adds = list(spec.get("add", []))
    liquid_adds = [a for a in adds if a.get("s") == "liquid"]
    if spec.get("pour"):
        pour = pour_cup(spec["pour"])
    elif liquid_adds:
        pour = pour_cup(liquid_adds[0])
    fall = falling(adds, r)
    bdg, bx = badges(spec, scene)
    tag = spec.get("tag", "")
    head = (f'<circle cx="46" cy="44" r="24" fill="{RED}"/>'
            f'<text x="46" y="52" text-anchor="middle" font-size="24" font-weight="700" fill="#fff">{step_no}</text>')
    if tag:
        fs = 22
        while 84 + text_w(tag, fs) > bx - 10 and fs > 14:
            fs -= 1
        head += f'<text x="82" y="52" font-size="{fs}" font-weight="700" fill="{INK}">{esc(tag)}</text>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="{FONT}">'
            f'{DEFS}<rect width="{W}" height="{H}" rx="24" fill="#FBF4E8"/>'
            f'<rect x="0" y="300" width="{W}" height="100" fill="#F5EAD8" opacity=".6"/>'
            f'<rect width="{W}" height="{H}" rx="24" fill="none" stroke="#EFE2CF" stroke-width="2"/>'
            f'{shadow}{back}{food}{top}{overlay}{pour}{fall}{head}{bdg}{chips(spec)}</svg>')


def validate(spec):
    """返回错误列表，供构建脚本检查菜谱数据。"""
    errs = []
    if spec.get("scene") not in SCENES:
        errs.append(f"场景 {spec.get('scene')!r} 不存在")
    for key in ("in", "add"):
        for it in spec.get(key, []):
            if it.get("s", "chunk") not in SHAPES:
                errs.append(f"形状 {it.get('s')!r} 不存在")
            c = it.get("c")
            if c and not c.startswith("#") and c not in COLORS:
                errs.append(f"颜色 {c!r} 不存在")
    for c in [spec.get("liquid"), (spec.get("pour") or {}).get("c")]:
        if c and not c.startswith("#") and c not in COLORS:
            errs.append(f"颜色 {c!r} 不存在")
    for a in spec.get("act", []):
        if a not in ("stir", "mix", "toss", "boil", "simmer", "steam", "heat", "flip", "press", "smash",
                     "skim", "wait", "cover", "drain", "cut", "lid"):
            errs.append(f"动作 {a!r} 不存在")
    if spec.get("fire") not in (None, 0, 1, 2, 3):
        errs.append("fire 只能是 0-3")
    return errs
