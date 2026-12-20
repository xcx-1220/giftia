"""材料读完以后的长期练习。每一步都有能查看的文字结果，练习不假装有现实感官。"""
from itertools import combinations

from .library import LIBRARY, verse

PROJECTS = {
    "story": ("打底稿", "换一个动词", "定稿"),
    "tea": ("设计比较", "交换顺序", "检查遗漏"),
    "learn": ("出一道题", "验算", "换一种解法"),
    "book": ("选两段", "比较细节", "记下自己的读法"),
    "play": ("挑两个字", "藏起答案", "试着念一遍"),
}
VERBS = ("寄往", "收进", "放回", "推向", "悄悄送到", "轻轻放进")
TEA = (
    ("时间", "短一点", "长一点", "水量和茶叶量"), ("水量", "少一些", "多一些", "时间和茶叶量"),
    ("杯子的形状", "宽口", "窄口", "茶水和容量"), ("标签", "写名字", "只写编号", "杯中内容"),
    ("茶叶形态", "整叶", "碎叶", "用量和时间"), ("观察顺序", "先看颜色", "先记香气", "两杯的内容"),
    ("取样位置", "上层", "下层", "水量和时间"), ("光线", "窗边", "室内", "杯子和茶水"),
    ("杯子颜色", "白色", "深色", "容量和茶水"), ("杯盖", "盖上", "揭开", "茶叶和水量"),
)
# 新爱好来自那篇关于语言练习的材料。取每行首字能得到一个词，正文能独立阅读。
LINES = {
    "星": "星星分到了一张靠窗的票", "空": "空着的位置正好放书包",
    "晚": "晚风把今天最后一页翻过去", "安": "安静地把书签留在明天",
    "雨": "雨把小路敲成了琴键", "声": "声音先一步跑回了家",
    "清": "清晨的站台上还没有脚印", "晨": "晨光已经来排队了",
    "春": "春天还欠我一封回信", "天": "天亮时信封上长出一枚芽",
    "月": "月亮借走了我一半的橡皮", "光": "光从擦掉的地方漏了出来",
    "小": "小猫绕过了干干净净的纸", "雪": "雪地上倒留下许多梅花",
    "远": "远处有人举着一盏灯", "方": "方向忽然有了温度",
    "灯": "灯把街道缝成了一条长线", "火": "火车从针眼里钻了过去",
    "重": "重新翻开那本没读完的游记", "逢": "逢到地名就小声念给你听",
    "风": "风筝把线还给了草地", "铃": "铃声挂在校门口打着转",
    "夏": "夏天在口袋里化开一颗糖", "日": "日落把橘子分给每一扇窗",
}
ACROSTICS = ("星空", "晚安", "雨声", "清晨", "春天", "月光", "小雪", "远方", "灯火", "重逢", "风铃", "夏日",
             "星光", "雨天", "晚风", "春雨", "晨光", "风声", "小雨", "清风", "夏天", "星月", "灯光", "春日")
BOOKS = tuple(key for key, work in LIBRARY.items() if work.topic == "book")
PAIRS = tuple((name, *indexes) for index in range(1, max(len(LIBRARY[k].pages) for k in BOOKS))
              for name in BOOKS for indexes in combinations(range(len(LIBRARY[name].pages)), 2)
              if indexes[1] - indexes[0] == index)


def finished(topic, count):
    # 有明确终点的练习做完就收好，避免不断从第一页开始。
    totals = {"tea": len(TEA), "play": len(ACROSTICS), "book": len(PAIRS), "story": 150}
    return topic in totals and count >= totals[topic] * 3


def puzzle(cycle):
    """同一题的三次练习可由题号重建。数字与两种解法都在本地计算。"""
    kind = cycle % 4
    n = cycle // 4
    a, b = 3 + n % 17, 2 + (n // 17 + n * 3) % 13
    if kind == 0:
        total = a * b + b
        return "候车室的数谜", (f"虚拟候车室有{a}排灯，每排{b}盏，门口再放{b}盏，一共有几盏？",
                          f"按排来算，{a} × {b} + {b} = {total}。门口那几盏容易忘。",
                          f"把门口的灯也排成一行，正好是 {a + 1} × {b} = {total}。我更喜欢这一种算法。")
    if kind == 1:
        total = a * (a + 1) // 2
        return "一座纸楼梯", (f"小纸片从一张排到{a}张，每层比上层多一张。一共要用多少张？",
                        f"沿台阶挨个数。{' + '.join(map(str, range(1, a+1)))} = {total}。",
                        f"把另一座同样高的楼梯倒过来拼成矩形。{a} × {a+1} ÷ 2 = {total}，不用一层层数了。")
    if kind == 2:
        total = 2 * (a + b)
        return "邮票边框", (f"一张长{a}格、宽{b}格的长方形邮票，沿边剪一圈要走多少格？",
                       f"四边加起来是 {a} + {b} + {a} + {b} = {total}。",
                       f"从一角走到对角，再走回来。两段各{a+b}格，合计{total}格。")
    return "花店的余数", (f"把{a*b+1}朵纸花分成每束{b}朵，最多能扎几整束？",
                      f"先试{a}束，需要{a*b}朵。余下一朵，我想留给包装的人。",
                      f"再多一束就要{(a+1)*b}朵，还差{b-1}朵。最多确实是{a}束。")


def project_step(topic, number):
    cycle, step = divmod(number, 3)
    stage = PROJECTS[topic][step]
    extra = {}
    if topic == "story":
        draft = verse((cycle * 17 + 3) % 150)
        verb = VERBS[cycle % len(VERBS)]
        changed = draft.replace("，留在", "，" + verb)
        final = changed.replace("把", "请把", 1) if cycle % 2 else changed.replace("，", "", 1)
        text = (draft, f"把“留在”换成“{verb}”，试读这一版。{changed}", final)[step]
        title = "一行小稿"
    elif topic == "tea":
        title = "纸上茶桌"
        variable, left, right, keep = TEA[cycle]
        text = (f"在纸上只比较{variable}。甲写{left}，乙写{right}，保持{keep}相同。",
                f"交换顺序重新列了一次。先看{right}的乙，再看{left}的甲，猜想先不改。",
                f"核对了{variable}的对照表，给{keep}补上相同条件。没有实际品尝，结果一栏仍然空着。")[step]
    elif topic == "learn":
        title, texts = puzzle(cycle)
        text = texts[step]
    elif topic == "play":
        title = "藏在行首的词"
        word = ACROSTICS[cycle]
        left, right = (LINES[c] for c in word)
        text = (f"选了“{word}”来写两行藏头诗。我想让两句单独读也说得通。",
                f"先写下“{left}”。第二句要从“{word[1]}”开始。",
                f"{left}。\n{right}。")[step]
        extra["answer"] = word
    else:
        key, first, second = PAIRS[cycle]
        work = LIBRARY[key]
        left, right = work.pages[first], work.pages[second]
        title = f"重读《{work.title}》"
        text = (f"挑出“{left.detail}”和“{right.detail}”两处，想看看它们怎么联系起来。",
                f"把两段读后感放到了一起。前一段是“{left.reading}”后一段是“{right.reading}”",
                f"这次从“{left.detail}”读到“{right.detail}”，最想留在页边的是这句。{right.reading}")[step]
        extra.update(reread=key, version=work.version)
    return {"kind": "write" if topic == "story" else "workshop", "topic": topic, "project": title,
            "step": step + 1, "cycle": cycle, "stage": stage, "note": text,
            "feeling": "满足" if step == 2 else "好奇", **extra}
