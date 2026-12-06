# 菜谱编写规范

每道菜是 `data/recipes/<id>.json` 一个文件，构建脚本据此生成网页、Markdown 和每一步的图解。范例：[`data/recipes/mapo-tofu.json`](data/recipes/mapo-tofu.json)。

写完运行：

```bash
python3 tools/check.py data/recipes/<id>.json --sheet
```

校验通过后会输出全部步骤图的预览 PNG，**一定要打开看一眼**：食材是否看得出、标签是否被挤压、画面是否和文字一致。

## 字段

| 字段 | 说明 |
|---|---|
| `id` | 英文/拼音短横线，如 `kung-pao-chicken`，与文件名一致 |
| `name` / `en` | 中文名 / 英文名 |
| `cuisine` | `chuan` 川 · `xiang` 湘 · `yue` 粤 · `min` 闽 · `su` 苏 · `zhe` 浙 · `lu` 鲁 · `hui` 徽 |
| `origin` | 发源地，如 `四川 · 成都` |
| `difficulty` | 1–5 |
| `time` / `serves` | `40 分钟` / `2–3 人` |
| `flavor` | 3–5 个风味词，如 `["咸鲜", "微辣", "荔枝味"]` |
| `intro` | 150–250 字：来历典故 + 这道菜好在哪里 + 地道标准。要有信息量，别写空话 |
| `keys` | 3 条成败关键，每条说清“怎么做 + 为什么” |
| `ingredients` | `[{"group": "主料", "items": [["名称", "用量", "备注"]]}]`，用量尽量用克/毫升 |
| `tools` | 器具列表 |
| `steps` | 6–14 步，每步 `{"title", "text", "tip"(可选), "img"}` |
| `faq` | 2–4 条 `{"q", "a"}`，回答新手最常翻车的点 |
| `videos` | `[{"title", "author", "url", "platform": "YouTube"}]`，**只填亲自核实存在的链接** |
| `refs` | `[{"title", "url"}]` 参考过的网页，**只填真实打开过的** |
| `kinds` | 可选。首页“按主料筛选”的分类，默认按菜名和头两样主料自动判断；判断错了再手填，可选 `pork` `poultry` `beeflamb` `seafood` `veg` `staple` |

`text` 写清楚火候、时间、状态判断（“炒到出水后再收干”“筷子能轻松插入”），像师傅站在旁边讲。`tip` 一句话讲窍门或易错点。

## 步骤图 `img`

```json
{"scene": "wok", "fire": 3, "time": "30 秒", "act": ["toss"], "tag": "大火爆炒",
 "liquid": "red_oil",
 "in":  [{"n": "鸡丁", "s": "cube", "c": "chicken", "k": 10}],
 "add": [{"n": "干辣椒", "q": "10 个", "s": "chili", "c": "dried_chili"}],
 "pour": {"n": "碗汁", "c": "brown_sauce"}}
```

- `scene` 器具：`wok` 炒锅 · `fryer` 油锅 · `pan` 平底锅 · `pot` 汤锅 · `claypot` 砂锅 · `steamer` 蒸笼 · `board` 砧板 · `bowl` 大碗 · `plate` 盘子 · `tray` 方盘 · `oven` 烤箱 · `table` 空白
- `fire` 0 关火 1 小火 2 中火 3 大火（灶上场景显示火焰和火力标签）
- `time` 右上角时长/温度，短一点
- `tag` 步骤号旁的一句话要点，≤ 12 字
- `liquid` 器具里的汤汁/油颜色（颜色名）
- `in` 已在器具里的食材；`add` 正在下锅的（画在上方往下落）；`pour` 正在倒入的液体（画一只倾倒的小碗）
- `add` / `pour` 里的 `n` + `q` 会显示成底部标签；没有 add/pour 时显示 `in` 的名称
- 食材 `{"n": 名称, "q": 用量, "s": 形状, "c": 颜色, "k": 数量, "z": 缩放}`
- `act` 动作：`stir` 翻炒箭头 · `toss` 颠锅 · `mix` 拌匀(筷子) · `boil` 沸腾 · `simmer` 微沸 · `steam` 冒热气 · `heat` 烤/热气 · `flip` 翻面 · `press` 按压 · `skim` 撇浮沫 · `wait` 静置(计时器) · `lid` 盖盖 · `drain` 沥水 · `cut` 切(砧板)

**形状 `s`**：`cube` 丁/块 · `slice` 片 · `strip` 丝/条 · `chunk` 不规则块 · `ball` 丸子 · `mince` 末 · `grain` 颗粒(花椒/芝麻) · `ring` 葱花圈 · `segment` 段 · `chili` 辣椒 · `clove` 蒜瓣 · `peanut` 花生 · `paste` 酱 · `powder` 粉堆 · `leaf` 叶 · `shrimp` 虾 · `fish` 整鱼(`"cut": false` 不画花刀) · `fillet` 鱼片 · `rib` 排骨 · `chicken` 整鸡 · `duck` 整鸭 · `drumstick` 鸡腿 · `oyster` 海蛎 · `noodle` 面条 · `block` 方块肉(颜色用 `pork_belly`/`braised` 会画出五花层次) · `mushroom` 香菇 · `egg` 蛋 · `star` 八角 · `stick` 小棒(桂皮/笋条) · `bar` 长条肉(叉烧) · `liquid` 液体(仅用于 add)

**颜色 `c`**：`pork pork_belly pork_cooked braised beef lamb chicken chicken_skin duck roast char_siu ham fish fish_meat fish_fried shrimp shrimp_raw oyster tofu tofu_fried mao_tofu egg egg_white scallion scallion_white chili green_chili dried_chili garlic ginger peanut sichuan_pepper star_anise cinnamon sesame greens cabbage cucumber carrot bamboo mushroom lotus potato tea cilantro litchi water_chestnut water stock milk_stock oil red_oil doubanjiang soy dark_soy vinegar rice_wine sugar rock_sugar salt starch starch_slurry caramel sweet_sour ketchup brown_sauce honey fried_golden chopped_chili black_bean sacha red_yeast white flour batter sweet_potato_starch`，也可直接写 `#RRGGBB`。

经验：
- 整鱼/整鸡/整鸭单独一项即可，再加小料时数量要少（`k` 2–4），否则会盖住主体。
- 每张图 `add` 最多 3 项，标签太多会挤。
- 生、熟用不同颜色（`pork` → `pork_cooked`，`shrimp_raw` → `shrimp`，`fish` → `fish_fried`），让读者看出变化。
- 状态随步骤推进：前一步下锅的东西，后一步应出现在 `in` 里。
