"""检查菜谱数据并渲染步骤图预览。

用法:
    python3 tools/check.py data/recipes/mapo-tofu.json            # 只校验
    python3 tools/check.py data/recipes/mapo-tofu.json --sheet    # 校验并输出预览图 /tmp/cb_<id>.png
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(__file__))
import illustrate  # noqa: E402

CUISINES = {"chuan", "xiang", "yue", "min", "su", "zhe", "lu", "hui"}
REQUIRED = ["id", "name", "en", "cuisine", "origin", "difficulty", "time", "serves", "flavor",
            "intro", "keys", "ingredients", "tools", "steps", "faq", "videos", "refs"]


def check(path):
    d = json.load(open(path, encoding="utf-8"))
    errs = []
    for k in REQUIRED:
        if k not in d:
            errs.append(f"缺少字段 {k}")
    if d.get("cuisine") not in CUISINES:
        errs.append(f"cuisine 必须是 {sorted(CUISINES)} 之一")
    if os.path.basename(path) != f"{d.get('id')}.json":
        errs.append("文件名必须等于 id.json")
    if not 1 <= int(d.get("difficulty", 0)) <= 5:
        errs.append("difficulty 必须是 1-5")
    for grp in d.get("ingredients", []):
        for it in grp.get("items", []):
            if not (isinstance(it, list) and len(it) == 3):
                errs.append(f"食材必须是 [名称, 用量, 备注]: {it}")
    steps = d.get("steps", [])
    if not 6 <= len(steps) <= 14:
        errs.append(f"步骤数应为 6-14，现在 {len(steps)}")
    for i, s in enumerate(steps, 1):
        for k in ("title", "text", "img"):
            if not s.get(k):
                errs.append(f"第 {i} 步缺少 {k}")
        if s.get("img"):
            errs += [f"第 {i} 步: {e}" for e in illustrate.validate(s["img"])]
            try:
                illustrate.render(s["img"], i, d.get("id"))
            except Exception as e:  # noqa: BLE001
                errs.append(f"第 {i} 步渲染失败: {e}")
    for v in d.get("videos", []):
        if not v.get("url", "").startswith("https://"):
            errs.append(f"视频链接无效: {v}")
    return d, errs


def sheet(d):
    tmp = f"/tmp/cb_{d['id']}"
    os.makedirs(tmp, exist_ok=True)
    files = []
    for i, s in enumerate(d["steps"], 1):
        f = f"{tmp}/{i:02d}.svg"
        open(f, "w", encoding="utf-8").write(illustrate.render(s["img"], i, d["id"]))
        files.append(f)
    out = f"/tmp/cb_{d['id']}.png"
    subprocess.run([os.path.join(os.path.dirname(__file__), "shot.sh"), out, *files], check=True)
    return out


if __name__ == "__main__":
    d, errs = check(sys.argv[1])
    if errs:
        print("\n".join("✗ " + e for e in errs))
        sys.exit(1)
    print(f"✓ {d['name']} 校验通过（{len(d['steps'])} 步）")
    if "--sheet" in sys.argv:
        print("预览图:", sheet(d))
