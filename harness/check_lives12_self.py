"""从两次翻末页到下一次真实选页。记录反例、时间、心情、权限和重复讲述。"""

from __future__ import annotations

from argparse import ArgumentParser
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import verify_studio_11 as studio
from check_lives12 import SCRATCH, save
from psyche_replay import START
from verify_growth import act, add, book
from verify_studio_12 import choices, permitted

from giftia.reading_room import pages
from giftia.routine import rhythm

BOOKS = {
    "晒相室": (
        "谁调换了吊在绳上的照片？目击者递来两份证词，暗房门口还有一串没擦干的脚印。"
        "在这座小城里，照相馆一共只有两家。街坊们照全家福都喜欢上桥北去。桥南这家生意清淡，老板索性把二楼租给了戏班。"
        "小演员们常常从化妆镜里朝我使眼色。我在这儿做了三个月的学徒，最拿手的活儿是搬梯子。"
        "刚刚排完那场戏，一个戴白胡子的孩子就蹦蹦跳跳跑来借梯子。跟在后头的是他的弟弟，个子高些，脸上还有一层金粉。"
        "窗外天色已经暗了。两个人仰着脸，在招牌底下商量了半晌。走在前头的那个终于脱掉了戏鞋，赤脚踏上横档。"
        "我本想问清楚他们在找什么。偏巧门外有人来修电扇，只好先过去开门。"
        "跟在修理工身后的小黄狗一见我就往屋里钻。我想弯腰去抱它，它却绕开我的手，直奔柜台后面。"
        "柜台下有只藤编的纸篓，里面塞满了剪下来的废片。小黄狗用爪子拨弄了几下，叼出来一小截胶布。"
        "我认得那是给布景补洞用的东西。上午还看见两个伙计站在台边，把一幅碧绿的山水图往高处挂。"
        "台上的布景有三层，头一层挂在幕布后面，第二层描着桃枝，最后面画的是一只黄鹂。"
        "小狗忽然叫起来，我推开后窗一看，原来台下有人在吹竹哨。弟弟左手牵着风筝线，右手举着哥哥刚摘下来的假胡子。"
        "一阵风过去，胡须飞了起来，几张相片也跟着往上飘。我接住其中的一张，认出那上面是我的脸。"
        "第二天老板打开抽屉，找出一大叠戏单。等我看到背面的小字，才知道昨晚那一场临时换了人。"
        "演捕快的男孩想给新搭档做张海报，趁我去开门的时候从架子上取走了底样。"
        "他把印错的样片留给了我。海报送来那天，出场的人有十七个，角落里还站着一条威风凛凛的狗。"
    ),
    "夜班食堂": (
        "食堂门口有一只搪瓷碗，碗底压着我的工牌。谁把夜班的饭菜全换掉了？这是我碰上的头一桩疑案。"
        "中午下班的时候，师傅刚把豆腐切成小块。他说冰箱最上层还有半盘虾仁，正好够大家分。"
        "然而我赶到取餐口时，一排盘子里整整齐齐地摆着烤馒头。旁边放了半盆乳白色的汤，热气在玻璃上结了一层水珠。"
        "平日里来得最早的胖师傅今天居然没来。卸货的小范抱着纸袋，在长桌尽头慢吞吞地剥一颗煮鸡蛋。"
        "我问他有没有看见送菜的三轮车。他抬起头想了一会儿，指向走廊尽头那块写着值班表的小黑板。"
        "粉笔字已经擦去了一多半，上面只剩四个歪歪扭扭的圆圈。我找到一块抹布，把旁边的窗子也擦了擦。"
        "透过窗户，恰好可以看见院里的晒衣架，一件件白外套随着风摆动。院子最南边通着新落成的车间。"
        "车间有东西两道门。货车只从东门进出，西门留给骑自行车的工人。两扇门都是深绿色的，隔远了看不出分别。"
        "我拐进一条窄道，差点撞上拎着工具箱的老梁。他刚从配电室出来，帽子边沿还沾着几根枯草。"
        "他一见我就笑，说刚才也有人来打听晚饭的事，问到一半看见墙上贴的通知，又掉头跑了。"
        "墙上只剩几片透明胶，通知不知道什么时候被风吹走了。我回想这一整天见过的人，大家似乎都赶着要去哪儿。"
        "老梁指了指手表。距离开工还剩二十分钟，我决定去宿舍一趟，顺便把晾干的衬衣收回来。"
        "楼梯口黑漆漆的，二楼每个房间却都亮着灯。走廊中央摆着几只大桶，许多人排着队，手里拿着勺子。"
        "一个刚入厂的姑娘把最后一份青菜端给我，还提醒我去隔壁领点心。"
        "我打开铝饭盒，里面装着热乎乎的家常菜。原来锅炉出了故障，大伙儿临时借用楼上的灶台，做完便就地开饭。"
        "面包房也赶着送来一批试吃品，接货的孩子找不到人，就全摆在了外头。"
        "回去的路上我从口袋里摸出一张餐券，背面用红铅笔写着一个房间号。那是我自己早上记下的。"
    ),
    "旱冰场": (
        "儿童旱冰场闭馆前丢了一辆玩具车，保安请小侦探帮忙。谁拿走了那辆车？"
        "我把头盔摘下来，站到一旁看热闹。看门的阿姨从抽屉里拿出一本登记簿，蘸了点水翻到最末一行。"
        "下午五点入场的孩子有三个，出场的倒有四个。多出来的小孩是谁呢？"
        "阿姨摇摇头。她常坐在屋檐下修鞋带，进进出出的人多，一个都没认全。"
        "场地四周挂着五颜六色的小旗，靠近售票亭的那几面被太阳晒得褪了色。几只鸽子在旗子底下散步。"
        "一阵哨声响起，鸽子扑棱着翅膀飞走了。教练收起地上的锥筒，隔着栏杆问大家要不要再滑一圈。"
        "台阶上有个扎马尾的女孩，正低头往鞋面上贴闪闪发亮的贴纸。她说自己是从另外一边的游泳池绕过来的。"
        "游泳池每周换一次水。到了换水那天，来这里上课的人就改去操场跑步。"
        "带队的老师认得她。他还记得上周四放学后，有人把一桶水洒在门外，好几双胶鞋都湿透了。"
        "我跑去更衣室，推开最里面的柜门。那里只有几块叠得方方正正的毛巾和一本卷了边的杂志。"
        "窗子开着，杂志的封面被风吹了起来。靠里的空白页上画着一个穿斗篷的男孩，手里攥着两根又长又细的绳子。"
        "那个男孩露出一颗豁牙。我记得前两天路口有人发戏票，票面上也有一张这样灿烂的笑脸。"
        "我从书包的侧兜里找出一张没用过的票根，照着上面的箭头，穿过长廊，绕到隔壁屋子后面。"
        "我沿着墙根往回走，瞧见一排空饮料瓶。瓶子后面露出了一个红色的轮子。"
        "顺着绳子往上看，一位大人正弯腰往低处拉，笑得眼泪都快出来了。"
        "傍晚剧团在体育馆彩排，临时向隔壁借了几件道具。搬运工把箱子放上推车，没留意箱底还粘着一样东西。"
        "出来时多的那人正是小演员。他从舞台底下钻过来，想看看外头为什么这么吵。"
        "草坪上有人鼓起了掌。披风一甩，他总算把台词从头到尾说完了。"
    ),
    "温室的傍晚": (
        "园丁抬起一块青石板，下面露出半截白线。谁动了兰花架？这件悬疑故事发生在城市的最西边。"
        "花房的大门很窄，进门时得侧过身去。墙角堆着一排红陶盆，最底下那只已经裂开了。"
        "清晨我来得很早，园丁还在灶上煮粥。他说昨晚刮了一整夜风，葡萄架的叶子落得满地都是。"
        "我拿起扫帚清出一条小路，又把一段断枝挪到树下。树梢的鸟儿叫了两声，朝围墙的另一边飞去。"
        "墙外是一所小学，孩子们排着队，轮流给新栽的小树浇水。有个孩子提的桶太大，走两步就得放下来歇会儿。"
        "他看见我，跑过来问院子里能不能借到木板。我带他绕到工具房，替他找了两块差不多长的松木。"
        "放学的铃声在头顶响起。孩子走后没多久，负责检查水管的人来了，带来一本摊开的手册。"
        "那是去年印的园区平面图，东面的暖棚还没画上去。检查员对着地图绕了几圈，最后停在一座小桥边。"
        "桥下没有水，只有半筐颜色深浅不一的卵石。工人打算把它们铺在池塘边上，修一条弯弯曲曲的小径。"
        "岸边有人在吹肥皂泡，泡泡顺着小径往上飘，最后落在一辆自行车的车把上。"
        "自行车后座捆着一团毛毯，毛毯里有个木头盒子，插销上别着一支铅笔。几片刚剪下的叶子从缝里露出来。"
        "坐在附近长椅上的老人说他常来这里画画，画过梧桐、樱树和小径边的蒲公英。那支铅笔是昨天借出去的。"
        "车主提着两袋肥料回来，指了指轮胎旁一道浅浅的印子。我蹲下身，用手指丈量那两条平行的细沟。"
        "原来小院的客人推着婴儿车，在通道里转不开身。值班员临时腾出一条路，到换班的时候忘了把东西归位。"
        "太阳慢慢落了下去，远处传来孩子们喊号子的声音。拐角处，几个小家伙抬着一顶临时搭起来的轿子。"
        "他们把一只玩具老虎安放在正中间，围着操场走了一圈。晚上开门的是另一位师傅，他带来了一大盘刚洗好的李子。"
    ),
}

BRANCHES = (
    "same",
    "repeat",
    "withdraw",
    "counter",
    "other",
    "feeling",
    "evening",
    "eveningSad",
    "route",
    "unlicensed",
    "day91",
    "retell",
)


def step(r, item, *, mood=None):
    s = book(r)
    with patch.object(s.mind, "feelings_at", return_value=mood or {}):
        assert s.available() and s.step(s.find(item["id"]))
        s.save()
    r.restart()
    return choices(book(r), item)


def encounter(r, title, hour, *, stop=False):
    r.now = (r.now + timedelta(days=1)).replace(hour=15)
    item = permitted(r, BOOKS[title], title)
    if not book(r).reading.notes[item["id"]]:
        step(r, item)
    if stop:
        return item
    r.now = (r.now + timedelta(days=1)).replace(hour=hour)
    step(r, item)
    return item


def describe(s):
    q = s.trials.question()
    if q is None:
        return None
    return {
        "say": q.say(),
        "test": q.test,
        "counts": {
            k: len(getattr(q, k))
            for k in ("peeks", "checks", "stayed", "experiments", "results")
        },
        "reasons": {a.name: [len(a.supports), len(a.contrary)] for a in q.alternatives},
    }


def compare(folder, hour):
    origin = folder / f"origin-{hour}.db"
    with studio.isolated() as r:
        # 先产生独立反例，再暂停这一本。反例发生时还没有「想先看谜底」这条假设。
        counter = encounter(r, "晒相室", 15)
        counter_visit = choices(book(r), counter)
        act(book(r), counter, "reading_toggle", allow=False)
        other = add(book(r), studio.LOOM, "窗下的织机")
        first = encounter(r, "夜班食堂", hour)
        second = encounter(r, "旱冰场", hour)
        target = encounter(r, "温室的傍晚", 15, stop=True)
        assert not choices(book(r), target)
        initial = {
            "counter": counter_visit,
            "sources": [choices(book(r), b) for b in (first, second)],
            "original": describe(book(r)),
            "next": target["title"],
        }
        day = (r.now - START).days
        studio.snapshot(r, origin)
    arms = {}
    for key in BRANCHES:
        with studio.isolated(origin, day) as r:
            if key == "withdraw":
                act(book(r), first, "reading_browse", allow=False)
            if key == "counter":
                act(book(r), counter, "reading_toggle", allow=True)
            if key == "other":
                act(book(r), other, "reading_toggle", allow=False)
            if key == "unlicensed":
                act(book(r), target, "reading_browse", allow=False)
            if key == "route":
                r.cfg = replace(r.cfg, model=replace(r.cfg.model, name="synthetic-B"))
                r.restart()
            repeated = []
            if key == "retell":
                for _ in range(10):
                    r.now += timedelta(seconds=15)
                    r.say("你喜欢推理故事吗？", "我每次都会先翻结局。")
                    repeated.append(r.service.hub.last_reply_text)
            clock = 19 if key in ("evening", "eveningSad") else 15
            mood = {"悲伤": 1} if key in ("feeling", "eveningSad") else {}
            r.now = START.replace(hour=clock) + timedelta(
                days=day + (91 if key == "day91" else 1)
            )
            before = describe(book(r))
            visit = step(r, target, mood=mood)
            after = describe(book(r))
            progress = len(book(r).reading.notes[target["id"]])
            arms[key] = {
                "hour": clock,
                "mood": mood,
                "energy": rhythm(r.now, feelings=mood).energy,
                "before": before,
                "visit": visit,
                "after": after,
                "readPages": progress,
                "retold": repeated,
            }
            if key == "same":
                # 完成顺读并回查。试验本身不能充当第三次独立判断。
                for _ in range(len(pages(BOOKS[target["title"]]))):
                    r.now += timedelta(days=1)
                    if len(step(r, target)) >= 2:
                        break
                initial["afterReading"] = {
                    "visits": choices(book(r), target),
                    "conclusion": describe(book(r)),
                }
    return {"initial": initial, "outcomes": arms}


def run(path):
    SCRATCH.mkdir(parents=True, exist_ok=True)
    assert all(len(pages(text)) >= 3 for text in BOOKS.values())
    with (
        TemporaryDirectory(dir=SCRATCH) as tmp,
        patch.object(studio, "BASE", Path(tmp)),
    ):
        result = {str(hour): compare(Path(tmp), hour) for hour in (15, 21)}
    save(
        path / "self.json",
        {
            "externalCalls": 0,
            "books": BOOKS,
            "unrelated": studio.LOOM,
            "trials": result,
        },
    )
    for hour, case in result.items():
        print(hour, case["initial"]["original"])
        for key, row in case["outcomes"].items():
            print(key, [visit["kind"] for visit in row["visit"]], row["readPages"])


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    run(cli.parse_args().out)
