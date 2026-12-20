"""词表冻结后写的另一组问法。保留命中、拒答、错误首位与干扰样本。"""
from dataclasses import replace
import json
from statistics import median
from time import perf_counter

from verify_experience import doc, SETTINGS, STAGE, START
from giftia.memory import CONFIDENCE_CITE
from giftia.retrieval import retrieve
from giftia.semantic import dense_hits, load, root

# 预先固定想找的记录。错误不是用来逐题添加同义词的依据。
SAMPLES = (
    ("毕业证书装在书架底层的牛皮纸袋里。", "我拿到学位的那张纸收在哪儿？"),
    ("去年冬天和外婆在院子里包了韭菜馅的饺子。", "姥姥那回和我一起做的面食里面放了什么？"),
    ("出门前把快递交给了物业的陈叔。", "我寄出去的那个包裹托谁保管了？"),
    ("小夏在阳台上种了一盆向日葵。", "家里那种追着太阳转的花是谁栽的？"),
    ("弟弟第一次游完全程时用了十二分钟。", "我家老二从泳池这头到那头花了多久？"),
    ("卧室床头的台灯接触不良，拍一下才能亮。", "睡前看书的那个照明设备出了什么毛病？"),
    ("上次在海边等到凌晨四点才看到日出。", "看太阳从海面升起来那趟我们等到几点？"),
    ("那条蓝围巾是外公亲手织的。", "冬天缠在脖子上的蓝色礼物是谁做的？"),
    ("阿岚把单车停在校门东侧的树下。", "阿岚的自行车最后停在哪一边？"),
    ("我最怕坐过山车下坡时突然失重。", "游乐园里让我害怕的那个项目叫什么？"),
    ("入冬之前要给小满准备一副毛线手套。", "我答应天气冷了给小满买什么保暖用的东西？"),
    ("和阿南下棋时，我总喜欢先动右边的马。", "对弈的时候我通常先把哪颗棋子挪走？"),
    ("妈妈退休那天我们送了她一台缝纫机。", "母亲结束职业生涯时收到的礼物是什么？"),
    ("每次打雷，布丁都躲到客厅的沙发下面。", "布丁听见雷声会去哪儿避一避？"),
    ("修好自行车之后，原本打算去河堤骑行。", "两轮车弄好以后，计划沿着什么地方兜风？"),
    ("最后一起吃饭的那家店在钟楼背面，招牌是番茄牛腩。", "聚餐时那道店里的拿手菜是什么？"),
)
EMPTY = ("我的护照号码是多少？", "上次配眼镜测出来的度数是多少？", "我的银行卡放哪个抽屉了？",
         "你知道火星上的重力加速度吗？", "高考语文考了几分？", "大熊猫的主食我说过吗？",
         "上一次租船是几点还的？", "别再提那条围巾了。")
DOCS = [doc(i, text) for i, (text, _) in enumerate(SAMPLES)]


def compare(cfg):
    result = {"right": 0, "miss": 0, "wrong": 0, "extra": 0, "mistakes": []}
    costs = []
    for i, query in enumerate([q for _, q in SAMPLES] + list(EMPTY)):
        t = perf_counter()
        hits = retrieve(DOCS, query, query, STAGE, cfg, START)
        costs.append((perf_counter() - t) * 1000)
        top = hits[0].memory["id"] if hits else None
        if i >= len(SAMPLES):
            if top is None:
                continue
            result["extra"] += 1
        elif i == top:
            result["right"] += 1
            continue
        else:
            result["miss" if top is None else "wrong"] += 1
        result["mistakes"].append((i, top))
    result["median_ms"] = round(median(costs), 2)
    result["first_ms"] = round(costs[0], 2)
    return result


def verify_visibility(cfg):
    # 读过一句话之后，换人、撤回、更正或出现两个同文主体，都不能从缓存把旧归属带回来。
    sentence, query = SAMPLES[0]
    first = doc(401, sentence, scope="private", subject_id="甲")
    other = doc(402, sentence, scope="private", subject_id="乙")
    unrelated = DOCS[1:]

    def hits(*rows):
        return dense_hits([*rows, *unrelated], query, STAGE, cfg, START)

    result = hits(first)
    assert result and result[0].memory is first and result[0].confidence != CONFIDENCE_CITE
    assert not hits() and not hits(dict(first, summary="我今天带了两把雨伞。"))
    assert not hits(first, other)
    assert hits(other)[0].memory is other
    assert not dense_hits([first, *unrelated], query, STAGE, replace(cfg, min_raw_score=.1), START)


if __name__ == "__main__":
    sparse = compare(replace(SETTINGS.memory, neural_recall=False))
    cfg = replace(SETTINGS.memory, neural_recall=True)
    dense = compare(cfg)
    print("sparse", json.dumps(sparse))
    print("dense", json.dumps(dense))
    if load(root()) is None:
        assert sparse["mistakes"] == dense["mistakes"]
        print("未安装编码器，仅验证回退路径。")
    else:
        assert dense["right"] > sparse["right"] and dense["wrong"] == dense["extra"] == 0
        verify_visibility(cfg)
        print("已验证换人、移除、更正、归属冲突、可信度与关键词门槛。")
