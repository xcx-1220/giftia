"""共读、独立收藏与合稿。全部使用虚构材料、隔离身份和本机时钟，不接通任何模型。"""

from __future__ import annotations

import json
import sqlite3
import sys
import unittest
from contextlib import closing
from copy import deepcopy
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from psyche_replay import OWNER
from verify_growth import act, add, book, tick
from verify_hobbies import BASE, isolated, live, solve, visible
from verify_projects import post

from giftia import aesthetics, crafts
from giftia.appraisal import perceive
from giftia.hobbies import exercise, reference, selected, versions
from giftia.hobby_practice import Practice
from giftia.provenance import anchors, fingerprint
from giftia.psyche import Decision
from giftia.reading_room import MAX_CHARS, pages
from giftia.shared_reading import structure
from giftia.studio import Stale

TITLE = "风从铅字盒里来"
STORY = """一　写错了的橱窗

最初，是街角修伞店的老师傅指出那个字不对。他刚给一把蓝格子伞换好珠尾，撑开来试，伞面映出对面一溜细长的白影子。风把他的伞往上抬了一下，他隔着半条街叫我，说你们那个「晴」字，把左边写成眼睛了。

我站到门外去看。晴天照相馆，五个反写的字，是我昨晚拿水粉在玻璃内侧描的。我在镜子里对了三次，还是给日头添了一横。玻璃下面，新印的营业时间已经贴得很平。街上有个抱着花的小孩停下脚，仰脸看了一会儿，说眼睛照相馆也好啊。

我姐姐从暗房里探出头来。她刚洗完一叠照片，袖口湿到胳膊肘。她看了一眼表，又看了一眼我。那是我这个暑假来店里的第一天，跑了三个地方才买齐颜料。她没有笑，只拿了块小小的海绵，递给我。

我说，等等，能不能先给我拍一张？姐姐这才笑了。她说这可是你自己提的，洗出来不许怪我。她往后退了半步，隔着玻璃举起相机。我站在写错的那个字底下，手里还捏着海绵，冲她做了个鬼脸。修伞师傅在后面大声说，往左一点，挡着字了。

多出来的那一横比别处厚。水拍在上面，一道白色细流从窗户上淌到裙边。我蹲在那里，一面接着往下掉的水，一面看对面那一排店铺。师傅把伞扣起来，拿拇指捋平伞带，那条街就在布的褶子里一点一点消失了。

晚上收店，姐姐在账本里写了两卷胶片、九张证件照、一张小孩抱着花的半身像。她说还有一张，收了钱，没拍。我这才看见柜台边放着一个摊开的信封。里面有一小块木质的东西，四面沾着干涸的黑墨。我拿到灯下看了半天，才看出是个倒过来的「风」。

二　反着读

那枚木头字是铅印铺的徐婆婆送来的。她上个月关了店，想把最后一盒字拍张照片寄给老同事。姐姐带我去看，铺子里的机器已经搬走，墙上留着四方的浅色印子。靠门有一条长凳，摆着几只盛水的搪瓷盆。太阳照在水里，屋顶上晃动着一圈圈很淡的波纹。

徐婆婆把我们领到窗边，掀开盖在桌上的一块绒布。铅字盒比我想的宽，一格一格排得满满当当。她说大字排招牌，小字排信纸，木头的那几个专用来印长长的横幅。她把留在姐姐那里的「风」放回去，盒子正中还空着小小的一格。

婆婆有一本厚厚的字样簿，封面用旧挂历包着，只露出半个烫金的年份。她抽出其中一页叫我比一比。一样的「风」，有的中间两笔收得很紧，有的那一撇几乎伸出了方框。我把它们描在指尖上，指甲缝里也沾了点儿黑色。她说要拿松节油才洗得掉。

我问她缺的是什么字。她想了好久，摇摇头。又说，得找一本旧账来看看。

那天有风，窗台上放着的纸从我们中间飞过去，轻轻落在搪瓷盆里。我刚动了一下，婆婆摆手说不要紧。水上慢慢浮起几条蓝线。那是一张汽车时刻表，早班车从六点四十改到七点十分，用蓝铅笔圈了起来。她把湿透的纸摊在窗台上，像替一本旧书翻过一页。

姐姐说要等下午的斜光，才照得清楚刻进木头里的笔画。我坐在长凳上试着反过来读这些字。一开始还得拿一面小镜子，读多了，手指移到哪里，那个字就自己转过身来。读到最后一排，我倒有点不想知道空格里原来放着什么了。

三　隔壁的声音

下午有一阵急雨。我们把机器搬到桌子中央，窗户只关了一半，能听见巷子口有人捡掉落在地上的汽水瓶盖。铝片在青石板上跳了两下，停住。紧接着，又是两下。隔着雨幕，我想起小时候楼下那台灌汽水的机器，脚一踩，玻璃瓶口就多了一朵皱巴巴的铁皮花。

婆婆找到了那本账。前面几页记得很细，每个字后面跟着一个数，偶尔有小小的墨点。最末一页夹着一张手画的方格纸。我把它和盒子并起来放，姐姐举着灯，我们三个挨着脑袋，把一排排字从右往左轻声念了一遍。

少掉的是一枚标点。那一格里画了一个圆圈，右下角留了一点儿没连上。

我说是句号吧。婆婆问我见过木头刻的句号没有。她把账本翻到封底，里面一张叠了好几层的纸，打开以后比桌面还宽。纸上是整整齐齐的奖状样稿，最下面一行套印着红色的小圆圈，一个大，一个小，中间夹着两根细线。

姐姐认出了那种花边。她念小学的头一年，参加学校的跳绳比赛，拿过一张这样的奖状。后来搬家，妈妈把那张奖状连同几本旧课本一起收进纸箱，再也没能找到。她在样稿上一个个读过去，遇到一个四个字的名字，忽然停了半拍，说这不是隔壁卖豆浆的阿姨吗。

原来那个小圆圈是枚花边，要和旁边那两根细线一起用。我把字盒翻过来摸，木板底下有两粒干透的米饭，一小团棉线，一枚薄得发亮的纽扣。什么都没摸到。婆婆却在扣子上看了好一会儿，把它塞进上衣的第二个口袋。

雨势渐渐小了，斜光没有来。姐姐只好和婆婆商量明天再拍。走到门口，婆婆忽然开口说，你们明天带一张白纸来吧，厚一点的。我问多大。她用两只手在空中比了一个长方形，差不多正好容下一个人张开手掌。

四　最后印一次

次日清早，我们到的时候，徐婆婆已经挽起袖子，把一小块玻璃擦得干干净净。一条软木辊横放在上面，边沿一团黑乎乎的油墨，凑近能闻到一点松节油的气味。窗外的树梢上，一只麻雀把尾巴翘得很高，低头啄着半个果子。

她说，等我试一试。先把字倒出来，一个接一个卡进小木框，当中垫几片硬纸。空出来的地方她照旧空着。我想伸手帮忙，姐姐把照相机交给了我。其实我从来没拿过她那台沉甸甸的老机器，手指碰到快门，紧张得立刻缩了回来。

婆婆在玻璃上把墨擀匀了。辊子走过去，木框里的字面一齐亮起来。她把纸对好，从旁边摸了一把磨得光溜溜的木勺，在纸背上一点一点压过去。揭开纸的时候有一声极轻的响动，像谁在屋子里偷偷撕开一封信。

透过取景框，我看见一串歪歪扭扭的字，念出来是「风从西街来」。最后还有一小截花边，两条平行的细线，绕过一段空白，拐进薄薄的纸边。我按下快门。镜头正中是婆婆沾着油墨的手指，还有刚刚空下来的那一格。

隔壁的小男孩提着一袋冻得硬邦邦的冰棍来敲门，说是他妈妈请的。我们三个把木框挪到高处，排成一排坐在门槛上吃冰棍。婆婆把吃完的木片擦干净，插进木框旁边的缝里，试了试，正合适。我这才明白她桌上那只玻璃罐里为什么攒了那么多小木片。

等我们把白纸横放在窗下，我才看出来，这串字里有两个笔画已经不太清楚了。婆婆倒很满意，拿来一块红色印泥，让我把小指头在上面轻轻一沾，再点到空出来的地方。我没有立刻照做。我想，原本那个小圈要是还在，大约也只会有一颗豆子那么大。

姐姐拍了两张，婆婆又让她停一停。屋里静了好久。我把沾着印泥的手悬在纸上，等她点头。窗外传来修伞师傅和人讨价还价的声音。婆婆忽然改口说，先留着吧。你的手洗了再去摸相机。

五　一张没有寄出去的照片

那天收工早。姐姐在暗房里待到晚饭凉透，出来时头发湿漉漉地贴在额角。她把那几张样片用夹子挂在细绳上。木框、账本、搪瓷盆、纸上的花边，都显得比我记得的小一些。唯独那双手，照片里连指腹上一条横着的旧伤也看得一清二楚。

她问我想放大哪一张。我毫不犹豫地指了那张手。她说她会选窗边的字盒，因为阳光刚好从左边照进去，那些反着的字都在影子里变成正的了。我凑近去看，一排影子长，一排影子短，果然能拼出两个认得的字。

我们各自挑了一张，第二天给婆婆送过去。婆婆的老同事住在很远的北方，信封上那串地址她写过上百遍，铅笔一落下就再也没停过。她把姐姐选的照片放进信封，在背面写上日期。我的那一张，她夹进了旧账本里。

我不太服气，想问她为什么。话到嘴边，又没说出来。后来是姐姐替我问的。婆婆想了一会儿，说那个人没见过我现在的手，倒是天天和这些歪歪斜斜的字打交道。给她看这盒字，就像把桌子搬回从前的位置。

我只好把相片纸袋叠起来，塞进书包最底下。回店的时候，街角的修伞铺没人，竹架上晾着四五把撑开的伞。地上积了一层很浅的水。那些颜色泡在一起，走过去一步就散开，过一会儿又慢慢聚拢。

那枚纽扣的来历，我是在很久以后才听说的。姐姐说，徐婆婆一直想给旧账本钉个搭扣，怕夹在里面的纸掉出来。那天她翻遍了抽屉，偏偏没有找到一个大小合适的。听完我有点想笑，原来我已经在心里给这枚纽扣编了好几段了不起的往事。

六　开门以前

暑假快结束的时候，徐婆婆又来了一趟照相馆。这次她要拍一张两寸的证件照。姐姐替她梳了梳头，把衣领翻好。我站在旁边举着一块白纸板，让光照进她额头和眼睛之间那一小片阴影里。

拍完照她在橱窗边站着，看我把玻璃上快脱落的那几个字补好。她说修伞师傅记错了，当年这条街上真有过一家眼睛照相馆。师傅正在对面剥橘子，听到这话，连橘子皮也顾不上放，走过来和她争了十来分钟。

姐姐把柜台下那一摞旧报纸翻出来。我们找了半天，只在一九八三年的分类广告里找到一家「眼镜照相馆」。那四个字油墨印得太重，镜字的右下方连成一团，像是有一只小小的黑鸟落在纸上。地址在西街十八号，刚好就是徐婆婆原来那间铺子。

两个人都说自己记得差不多对，分了那只橘子，各回各家去了。姐姐把报纸收起来，叫我锁门。我拧紧水粉瓶盖的时候，发现瓶口粘着一枚小小的铜圈，擦干净以后，内沿刻了一道很细的螺纹。

我把它放在柜台的白纸上，蘸了一点剩下的颜料，试着印了一回。纸上多出一个几乎闭合的圆，右下角留着一点儿白。我拿给姐姐看。她说挺好的，明天把那张照片洗一份大的，让婆婆看看，这回要把圆补在什么地方。

第二天我特意起了个大早。天刚蒙蒙亮，街上只有一家卖豆浆的小铺开着灯。我端着两只纸杯，经过那排还没拉开的卷帘门。风从西街那头吹来，吹得杯盖薄薄的一层水汽一闪一闪。等我把钥匙插进锁眼，照相馆的门已经从里面打开了。

七　多出来的一横

橱窗里摆着一张大得出奇的黑白照片。照片最上面是倒过来的店名，中间是我自己，手里捏着海绵。玻璃反光，修伞铺的竹架和屋里的木头柜台叠在一起。隔着两排收起来的伞，还可以认出一个推着自行车的人，正伸长脖子往这边看。

我把豆浆搁下，凑近去辨认那个人的脸。姐姐笑着在我身后说，别白费劲了，能看清你那颗掉了一半的虎牙就已经很不容易了。桌上还放着一叠刚刚裁齐的小照片，每一张都是这条街上不同的时候。

有一张拍的是修伞师傅关店。他一手提着长钩，另一只手叉着腰，回过头来跟谁说话。还有一张上面什么人也没有，只拍到巷子里伸出去的一根晒衣绳，绳上的三个木头夹子，有一只张开了嘴。我认得这张，夹子下面本来挂着一块刚洗过的蓝方巾，快门响之前的一秒被风吹走了。

姐姐说，婆婆寄来的回信到了。其实是封转交给我们的信。北方那位老同事在信纸末尾说，收到照片的晚上，她翻出一袋从前印坏的标签，每一张底下都印着两个圆圈。她挑了张边角最干净的，夹在回信里寄了过来。

我拿出那个涂了颜料的铜圈，往标签上一比，大了一点儿。婆婆当时空下来的地方正好能容得下。姐姐把那张印着字的厚纸放到我面前，说昨天已经问过了，怎么印都行。

我举起铜圈，又停住了。柜台下面有一只小玻璃罐，我把铜圈放进去，盖好盖子。然后用一张新的白纸盖住旧纸，轻轻拓下那几行字，在新纸上补了一个不太圆的圈。

放学回来的小孩挤在橱窗外，看那张我拿着海绵的照片。有人说，你看，那个晴字多了一横。我听见他身边的同伴十分肯定地回答，当然啦，这是眼睛照相馆呀。"""


def together(s, item, version, spot):
    return act(s, item, "project_duet", number=version, spot=spot, consent=True)


def current(s, original):
    return next(i for i in s.view("")["items"] if i["id"] == original["id"])


def piece(s, original):
    return next(i for i in visible(s) if i["id"] == original["id"])


def sample_start(r):
    s = live(r, 96)
    cloth = visible(s, "weave")[0]
    tune = visible(s, "melody")[0]
    puzzle = visible(s, "nonogram")[0]
    together(book(r), cloth, 1, 1)
    together(book(r), tune, 2, 3)
    together(book(r), puzzle, 1, 1)
    return cloth, tune, puzzle


def export_sample():
    folder = BASE / "projects-ui"
    folder.mkdir(parents=True, exist_ok=True)

    def write(s, suffix):
        for route, value in (("studio", s.view("")), ("room", s.room())):
            (folder / (route + suffix + ".json")).write_text(
                json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8"
            )

    with isolated() as r:
        sample_start(r)
        write(book(r), "-pending")
        for _ in range(21):
            tick(r)
        result = book(r)
        write(result, "-gift")
        sheet = add(result, STORY, TITLE)
        for _ in range(8):
            if current(book(r), sheet)["read"] >= 3:
                break
            tick(r)
        act(book(r), sheet, "reading_mark", page=4)
        act(book(r), sheet, "reading_talk", page=2, topic="pause")
        earlier = next(t for t in visible(book(r), "melody") if not t["duet"]["branch"])
        together(book(r), earlier, 1, 1)
        book_now = book(r)
        write(book_now, "")
        print("题名、字数、页长", TITLE, len(STORY), [len(p) for p in pages(STORY)])
        print("共读", next(row for row in book_now.reading_progress() if row["partner"]))
        print(
            "合稿",
            [
                (
                    p["title"],
                    p["duet"]["branch"]["state"],
                    p["duet"]["branch"]["favorite"],
                    bool(p["duet"]["branch"]["keepsake"]),
                )
                for p in visible(book_now)
                if p["duet"]["branch"]
            ],
        )
        print("合成快照", folder)


class Reading(unittest.TestCase):
    def test_long_pages_keep_exact_input_and_never_enter_the_model(self):
        self.assertGreater(len(STORY), 3600)
        self.assertEqual("".join(pages(STORY)), STORY)
        self.assertTrue(all(650 <= len(page) <= 1000 for page in pages(STORY)[:-1]))
        for content in ("春" * MAX_CHARS, ("长段。\n" * 15_000)[:MAX_CHARS], "短" * 800 + "\n" * 5000 + "末日"):
            self.assertEqual("".join(pages(content)), content)
            self.assertTrue(all(page.strip() for page in pages(content)))
        with isolated() as r:
            s = book(r)
            with self.assertRaises(ValueError):
                add(s, "春" * (MAX_CHARS + 1))
            item = add(s, STORY, TITLE)
            self.assertEqual(item["readPages"], pages(STORY)[:1])
            self.assertEqual(item["reading"]["pages"], pages(STORY))
            self.assertFalse(item["reading"]["canAuthor"])
            self.assertEqual(item["reading"]["partner"], 0)
            self.assertFalse(item["reading"]["canTalk"])
            s = book(r)
            before = s.snapshot
            for _ in range(3):
                self.assertEqual(s.room()["bookmark"]["hint"], "第 1 页")
                self.assertNotIn(STORY[-26:], str(s.living_history()))
                self.assertNotIn(TITLE, str(s.living_history()))
                self.assertEqual(s.view("")["items"][0]["read"], 1)
            self.assertEqual(before, book(r).snapshot)
            with self.assertRaises(ValueError):
                act(s, item, "author", allow=True, consent=True, model="fiction-v1")
            for _ in range(18):
                tick(r)
            r.restart()
            s = book(r)
            self.assertEqual(current(s, item)["read"], item["pages"])
            self.assertEqual(current(s, item)["readPages"], pages(STORY))
            self.assertIsNone(s.commission("fiction-v1"))
            self.assertEqual(r.calls, 0)

    def test_three_positions_pause_and_authorized_rewind(self):
        with isolated() as r:
            item = add(book(r), STORY, TITLE)
            a, b = book(r), book(r)
            act(a, item, "reading_mark", page=4)
            with self.assertRaises(Stale):
                act(b, item, "reading_mark", page=4)
            with self.assertRaises(ValueError):
                act(book(r), item, "reading_talk", page=2, topic="pause")
            tick(r)
            tick(r)
            s = book(r)
            before = s.project_version()
            act(s, item, "reading_talk", page=2, topic="echo")
            self.assertNotEqual(before, s.project_version())
            self.assertEqual([(p["partner"], p["read"], p["together"]) for p in s.reading_progress()], [(4, 3, 2)])
            discussion = current(s, item)["reading"]["talks"][0]
            self.assertIn(discussion["quote"], pages(STORY)[1])
            self.assertNotIn(STORY[-24:], str(discussion))
            with self.assertRaises(ValueError):
                act(s, item, "reading_talk", page=2, topic="turn")
            act(s, item, "reading_talk", page=1, topic="turn")
            act(s, item, "reading_toggle", allow=False)
            hidden = current(book(r), item)
            self.assertFalse(hidden["reading"]["talks"])
            self.assertFalse(hidden["reading"]["canMark"])
            self.assertEqual(hidden["reading"]["partner"], 4)
            self.assertFalse(book(r).living_history())
            with self.assertRaises(ValueError):
                act(book(r), item, "reading_talk", page=3, topic="pause")
            r.restart()
            act(book(r), item, "reading_toggle", allow=True)
            self.assertEqual(current(book(r), item)["reading"]["talks"][0], discussion)
            act(book(r), item, "reading_mark", page=1)
            self.assertEqual([x["page"] for x in current(book(r), item)["reading"]["talks"]], [1])
            with self.assertRaises(ValueError):
                act(book(r), item, "reading_talk", page=2, topic="turn")
            act(book(r), item, "reading_mark", page=3)
            act(book(r), item, "reading_forget", page=1)
            self.assertFalse(current(book(r), item)["reading"]["talks"])
            act(book(r), item, "reading_talk", page=3, topic="pause")
            act(book(r), item, "pause")
            tick(r, 50)
            self.assertEqual(current(book(r), item)["read"], 3)
            self.assertFalse(current(book(r), item)["reading"]["talks"])
            act(book(r), item, "resume")
            self.assertEqual(current(book(r), item)["reading"]["together"], 3)
            act(book(r), item, "abandon")
            act(book(r), item, "resume")
            self.assertEqual(current(book(r), item)["reading"]["partner"], 0)
            self.assertFalse(current(book(r), item)["reading"]["talks"])
            act(book(r), item, "remove")
            self.assertNotIn(TITLE, book(r).snapshot)
            self.assertNotIn(item["id"], book(r).snapshot)

    def test_abandon_clears_only_this_book_and_does_not_turn_a_disabled_switch_back_on(self):
        with isolated() as r:
            s = book(r).use_route("synthetic-writer")
            first = add(s, STORY[:320], "写错的橱窗")
            act(s, first, "reading_mark", page=1)
            act(s, first, "reading_talk", page=1, topic="echo")
            act(s, first, "author", allow=True, model="fiction-v1", consent=True)
            self.assertTrue(s.view("fiction-v1")["items"][0]["approved"])
            act(s, first, "reading_toggle", allow=False)
            r.now += timedelta(days=1)
            s = book(r)
            other = add(s, STORY[-320:], "第二张照片")
            act(s, other, "reading_mark", page=1)
            act(s, other, "reading_talk", page=1, topic="turn")
            independent = current(s, other)["reading"]
            act(s, first, "abandon")
            act(s, first, "resume")
            r.restart()
            s = book(r).use_route("synthetic-writer")
            result = s.view("fiction-v1")["items"][0]
            self.assertIs(result["author"], False)
            self.assertFalse(result["approved"])
            self.assertEqual(result["text"], first["text"])
            self.assertFalse(result["reading"]["enabled"])
            act(s, first, "reading_toggle", allow=True)
            reading = current(s, first)["reading"]
            self.assertEqual((reading["partner"], reading["together"], reading["talks"]), (0, 0, []))
            self.assertEqual(current(s, other)["reading"], independent)
            self.assertFalse(r.calls)

    def test_full_shelf_roundtrip_with_one_copy_per_volume(self):
        from web_studio import compact_view

        from giftia.studio import LIMIT

        with isolated() as r:
            texts = [(f"第 {i + 1} 册。\n" + STORY * 15)[:MAX_CHARS] for i in range(LIMIT)]
            for i, body in enumerate(texts):
                add(book(r), body, f"书架试装第{i + 1}册")
            r.restart()
            s = book(r)
            before = s.snapshot
            with self.assertRaises(ValueError):
                add(s, STORY, TITLE)
            full = s.view("")
            short = compact_view(full)
            self.assertEqual([i["text"] for i in full["items"]], texts)
            self.assertEqual(sum(map(len, texts)), LIMIT * MAX_CHARS)
            self.assertTrue(all("text" not in i and "readPages" not in i for i in short["items"]))
            for raw, small in zip(full["items"], short["items"]):
                volume = small["reading"]["pages"]
                self.assertEqual(small["reading"]["canAuthor"], False)
                self.assertEqual("".join(volume), raw["text"])
                self.assertEqual(volume[: small["read"]], raw["readPages"])
            self.assertLess(len(json.dumps(short)), 0.55 * len(json.dumps(full)))
            self.assertNotIn(STORY[:40], str(s.room()))
            self.assertEqual(before, book(r).snapshot)

    def test_forged_marks_scope_and_malformed_archive_do_not_write(self):
        with isolated() as r:
            item = add(book(r), STORY, TITLE)
            s = book(r)
            for values in (
                {"page": True},
                {"page": "1"},
                {"page": -1},
                {"page": item["pages"] + 1},
                {"page": 1, "read": 1},
                {"page": 1, "title": "造假"},
            ):
                with self.assertRaises(ValueError):
                    act(s, item, "reading_mark", **values)
            with self.assertRaises(Stale):
                act(s, {"id": "missing"}, "reading_mark", page=1)
            with self.assertRaises(ValueError):
                act(s, item, "reading_toggle", allow=1)
            act(s, item, "reading_mark", page=1)
            for values in (
                {"page": True, "topic": "turn"},
                {"page": 1, "topic": []},
                {"page": 1, "topic": "续写这篇"},
                {"page": 1, "topic": "echo", "quote": "任意内容"},
            ):
                with self.assertRaises(ValueError):
                    act(s, item, "reading_talk", **values)
            act(s, item, "reading_talk", page=1, topic="pause")
            old = s.snapshot
            corrupt = json.loads(old)
            corrupt["longReadingV1"]["body"]["items"]["only"][0]["readingV1"]["mark"]["page"] = 4
            raw = json.dumps(corrupt, ensure_ascii=False)
            s.journal.store.state_set(s.key, raw)
            broken = book(r)
            self.assertTrue(broken.unverified)
            bad_view = broken.view("")
            self.assertTrue(bad_view["archiveUnavailable"])
            self.assertFalse(bad_view["canWrite"] or bad_view["canRead"] or bad_view["items"] or bad_view["projects"])
            self.assertTrue(all(broken.room()[k] is None for k in ("bookmark", "draft", "project")))
            self.assertFalse(broken.reading_progress())
            with self.assertRaises(Stale):
                broken.save()
            self.assertEqual(book(r).snapshot, raw)
            s.journal.store.state_set(s.key, old)
            r.service.bind("different-synthetic-owner")
            new = r.service.hub.studio("different-synthetic-owner")
            new.journal.store.state_set(new.key, old)
            transferred = r.service.hub.studio("different-synthetic-owner")
            self.assertNotIn(TITLE, str(transferred.view("")))
            self.assertFalse(transferred.reading_progress())
            with self.assertRaises(PermissionError):
                r.service.hub.studio(OWNER)

    def test_only_real_delivered_exchange_and_retraction(self):
        with isolated() as r:
            item = add(book(r), STORY, TITLE)
            act(book(r), item, "reading_mark", page=4)
            line = f"一起聊聊《{TITLE}》第 1 页的停顿。"
            absent = r.say(f"一起聊聊《{TITLE}》第 5 页的停顿。", "第 5 页可以停一下。")
            self.assertNotIn(STORY[-28:], absent)
            self.assertEqual(r.service.hub.last_decision.missing, "page")
            for reply in ("嗯。", "这一页我还没读到。", "第 3 页，我会停一下。"):
                r.say(line, reply)
                self.assertFalse(current(book(r), item)["reading"]["talks"])
            cue = r.say(line, "我会放慢一点，停一拍再接着读。", key="turn")
            self.assertNotIn(TITLE, cue)
            self.assertNotIn(item["steps"][0]["quote"], cue)
            self.assertIn("第 1 页", cue)
            history = book(r).living_history()
            self.assertEqual(history[-1]["action"], "talk")
            self.assertTrue(history[-1]["joint"])
            self.assertEqual(len(history[-1]["sources"]), 2)
            self.assertEqual(current(book(r), item)["reading"]["talks"][0]["via"], "chat")
            r.restart()
            s = book(r)
            self.assertEqual(s.living_history(), history)
            pair = history[-1]["sources"]
            guesses = [(i, i + 1) for i in range(10_000, 10_480, 2)]
            guesses.extend([pair, pair, (pair[1], pair[0]), ([], None), (False, 1), (2, 2**64)])
            db = s.journal.store
            with patch.object(db, "messages_by_ids", wraps=db.messages_by_ids) as batch:
                self.assertEqual(set(s.portfolio.messages(guesses)), {pair})
                self.assertEqual(batch.call_count, 3)
                self.assertTrue(all(len(call.args[0]) <= 200 for call in batch.call_args_list))
            r.service.retract(OWNER, "turn")
            with self.assertRaises(Stale):
                s.portfolio.messages(guesses)
            self.assertFalse(book(r).portfolio.messages(guesses))
            r.restart()
            self.assertFalse(current(book(r), item)["reading"]["talks"])
            self.assertEqual(current(book(r), item)["reading"]["partner"], 4)

    def test_no_cached_bookcase_survives_a_change_of_partner_even_with_same_second_and_no_chat(self):
        with isolated() as r:
            owner = "synthetic-second"
            r.service.bind(owner)
            s = r.service.hub.studio(owner)
            item = add(s, STORY, TITLE)
            act(s, item, "reading_mark", page=1)
            act(s, item, "reading_talk", page=1, topic="pause")
            self.assertTrue(s.living_history())
            self.assertEqual(s.reading.book(item), pages(STORY))
            previous = s.snapshot
            r.service.bind(OWNER)
            self.assertFalse(book(r).items)
            self.assertFalse(s.current())
            for get in (
                lambda: s.view(""),
                lambda: s.data,
                lambda: s.items,
                lambda: s.snapshot,
                lambda: s.find(item["id"]),
                lambda: s.reading.book(item),
                lambda: s.reading.view(item),
                lambda: s.reading.match(item, 1),
                lambda: s.answer("共读到第几页？", perceive("共读到第几页？", r.now), Decision()),
                lambda: s.commission("fiction-v1"),
                s.living_history,
                s.reading.history,
                s.reading_progress,
                s.hobby_history,
                s.hobby_choices,
                s.portfolio.view,
                s.portfolio.public,
                lambda: s.portfolio.origin({}),
                lambda: s.portfolio.topic({}),
                lambda: list(s.portfolio.encounters()),
                lambda: s.portfolio.messages([]),
                lambda: s.portfolio.message((1, 2)),
                lambda: s.reading.resolve({}),
                lambda: s.hobbies.resolve({}),
                s.hobbies.public,
                s.hobbies.view,
                s.project_opening,
                s.quiet_days,
                s.room,
                s.advance,
                s.adopt,
                s.next_item,
            ):
                with self.assertRaises(PermissionError):
                    get()
            with self.assertRaises(Stale):
                act(s, item, "reading_mark", page=2)
            r.service.bind(owner)
            again = r.service.hub.studio(owner)
            self.assertNotEqual(again.key, s.key)
            self.assertFalse(again.items)
            self.assertFalse(s.current())
            with self.assertRaises(Stale):
                again.reading.book(item)
            # Journal 也可以由本地工具独立创建，旧入口仍按真实时期核验。
            del s.journal.current_key
            del again.journal.current_key
            self.assertTrue(again.current())
            self.assertFalse(s.current())
            with self.assertRaises(PermissionError):
                s.view("")
            self.assertEqual(again.journal.store.state_get(s.key, ""), previous)
            self.assertEqual(r.calls, 0)

    def test_similar_titles_dates_and_hidden_future(self):
        with isolated() as r:
            item = add(book(r), STORY, TITLE)
            act(book(r), item, "reading_mark", page=1)
            act(book(r), item, "reading_talk", page=1, topic="turn")
            r.now += timedelta(days=10)
            self.assertIn("2026-12-19", r.say(f"上上周《{TITLE}》我们聊到第几页？"))
            r.say(f"昨天《{TITLE}》我们聊到第几页？")
            self.assertEqual(r.service.hub.last_decision.missing, "period")
            add(book(r), STORY + "街口的牌子现在已经重新写过了。", TITLE)
            marker = r.say(f"《{TITLE}》上次读到哪里？")
            self.assertNotIn("第 1 页", marker)
            self.assertEqual(r.service.hub.last_decision.missing, "book")
            self.assertIsNone(book(r).reading.cue("帮我把《风从铅字盒里来》翻译一下。"))

    def test_words_in_a_title_do_not_change_the_requested_date_or_page(self):
        with isolated() as r:
            name = "昨天，第八页"
            item = add(book(r), STORY, name)
            read = book(r).reading
            self.assertIn("自己读了 1 页", read.cue(f"《{name}》你读到第 1 页了吗？")[0].cue)
            self.assertEqual(read.cue(f"聊聊《{name}》第 1 页的停顿。")[0].missing, "page")
            act(book(r), item, "reading_mark", page=1)
            read = book(r).reading
            answer, key = read.cue(f"《{name}》第 1 页你会在哪里停？")
            self.assertEqual(key.page, 1)
            self.assertNotIn(name, answer.cue)
            self.assertEqual(read.cue(f"聊聊《{name}》第一百页的停顿。")[0].missing, "page")
            self.assertIsNone(read.cue("你觉得我们一起看的电影怎么样？"))
            self.assertIsNone(read.cue("你怎么看我和同学一起读的这本书？"))
            self.assertIn("自己读了 1 页", read.cue("共读现在第几页了？")[0].cue)

    def test_a_question_can_lead_to_one_independent_rereading(self):
        self.assertEqual(structure("她没有说出口。"), ("voice", -1))
        self.assertEqual(structure("她亲口说出了答案。"), ("voice", 1))
        self.assertEqual(structure("她听见一段沉默。"), ("space", -1))
        with isolated() as r:
            item = add(
                book(r),
                "沉默凝在黏着水汽的玻璃上。眼前的无声亮片又落了下来。她在一段沉默里留下两张座位卡。",
                "玻璃门",
            )
            r.say("你写句子时会喜欢留白吗？", "我自己喜欢留白，让那两个字慢一点。", key="wonder")
            tick(r)
            s = book(r)
            self.assertEqual(len(s.reading.view(s.find(item["id"]))["returns"]), 1)
            event = s.living_history()[-1]
            self.assertEqual(
                (event["action"], event["motif"], event["direction"], event["lean"]), ("again", "space", -1, 0)
            )
            self.assertIn(event["sources"], anchors(s.journal.state, "wonder"))
            self.assertEqual(s.room()["desk"]["activity"], "read")
            before = s.project_version()
            self.assertFalse(s.advance())
            post(s, "links", allow=False)
            self.assertFalse(current(s, item)["reading"]["returns"])
            self.assertNotEqual(before, s.project_version())
            post(s, "links", allow=True)
            self.assertEqual(book(r).living_history()[-1], event)
            r.service.retract(OWNER, "wonder")
            r.restart()
            s = book(r)
            self.assertEqual(len(s.reading.notes[item["id"]]), 1)
            self.assertFalse(current(s, item)["reading"]["returns"])
            self.assertNotIn(event["token"], str(s.living_history()))
            s.save()
            self.assertNotIn(event["token"], s.snapshot)

    def test_rereading_prefers_exact_subject_and_requires_a_real_signal_for_associations(self):
        ending = "终章留到第二天才拆封。最后一句依稀可辨，故事到这个结尾便告一段落，也许还会有后续。"
        silence = "沉默凝在黏着水汽的玻璃上。眼前的无声亮片又落了下来。她在一段沉默里留下两张座位卡。"
        neutral = "声音在长廊里回响。她听见一段声音，在湖水的余晖里也能听到。有人走到跟前，门前的风铃发出清脆的声响。"
        for shelf, result in (((ending, silence), ["ending"]), ((silence,), ["space"]), ((neutral,), [])):
            with self.subTest(expected=result), isolated() as r:
                for number, text in enumerate(shelf):
                    if number:
                        r.now += timedelta(days=1)
                    add(book(r), text, f"档案{number}")
                r.say(
                    "你会喜欢一个圆满的结局吗？", "我自己喜欢把故事的结局说清楚，末尾那一句我想写完。", key="wonder"
                )
                tick(r)
                records = book(r).living_history()
                observed = [n for n in records if n["action"] == "again" and n["sources"]]
                self.assertEqual([n["motif"] for n in observed], result)
                self.assertTrue(all(n["lean"] == 0 and not n["joint"] for n in observed))
                if text == neutral:
                    self.assertEqual((records[0]["motif"], records[0]["direction"]), ("voice", 0))
                if result == ["space"]:
                    self.assertEqual(observed[0]["direction"], -1)
                    r.service.retract(OWNER, "wonder")
                    r.restart()
                    self.assertNotIn(observed[0], book(r).living_history())

    def test_long_blank_gap_does_not_create_an_empty_note(self):
        for gap in (800, 4_000):
            sample = STORY[:350] + "\n" * gap + STORY[-230:]
            book_pages = pages(sample)
            self.assertEqual("".join(book_pages), sample)
            self.assertTrue(all(page.strip() for page in book_pages))

    def test_more_than_thirty_real_pages_and_no_replay_of_missed_days(self):
        with isolated() as r:
            content = (STORY * 15)[:MAX_CHARS]
            item = add(book(r), content, "分册校验")
            self.assertGreater(item["pages"], 30)
            tick(r, 90)
            self.assertLessEqual(current(book(r), item)["read"], 2)
            for n in range(130):
                if n % 22 == 0:
                    r.restart()
                tick(r)
                s = book(r)
                if len(s.reading.notes[item["id"]]) == item["pages"]:
                    break
            read = s.reading.notes[item["id"]]
            self.assertEqual([row["page"] for row in read], list(range(1, item["pages"] + 1)))
            self.assertEqual(len({row["at"][:10] for row in read}), len(read))
            self.assertTrue(all(row["quote"] in page for row, page in zip(read, pages(content))))
            self.assertEqual(r.calls, 0)


class Workbench(unittest.TestCase):
    def test_each_heard_or_seen_part_is_the_real_unchanged_part(self):
        examples = ((3, 2, 1), (1, 4, 0, 2, 1, 0, 1, 3), (3, 6, 10, 2, 2))
        for kind in crafts.KINDS:
            for pattern in examples:
                first = crafts.draft(kind, pattern)
                for work in (first, crafts.second_look(first)[0]):
                    backup = deepcopy(work)
                    points = crafts.choices(work)
                    self.assertEqual(len(points), len(crafts.units(work)))
                    for invalid in (0, 1.0, "1", True, len(points) + 1):
                        self.assertIsNone(crafts.answer(work, invalid))
                    actual = []
                    for option in points:
                        spot = option["index"]
                        if not (trial := crafts.answer(work, spot)):
                            continue
                        changed, note = trial
                        self.assertTrue(note and crafts.valid(changed, kind))
                        self.assertNotEqual(work, changed)
                        self.assertEqual(crafts.units(work)[spot - 1], crafts.units(changed)[spot - 1])
                        actual.append(fingerprint(changed))
                        if kind == "nonogram" and spot == 1:
                            self.assertEqual(solve(changed), [changed["rows"]])
                        if gift := crafts.answer(changed, spot, gift=True):
                            self.assertEqual(crafts.units(work)[spot - 1], crafts.units(gift[0])[spot - 1])
                            self.assertNotEqual(changed, gift[0])
                    self.assertEqual(work, backup)
                    self.assertGreater(len(set(actual)), 1)

    def test_reading_changes_a_tie_without_exposing_the_page_or_rewriting_the_work(self):
        def run(r, talk):
            # 单独固定素材和机会。使用同一道已做的数题，生成同样两稿，只换一条实际交流。
            line = "钟表铺的柜台前却传来完全不同的脚步。她听进了那一下转折，又把钥匙留给了同行的人。"
            item = add(book(r), line, "楼上的钟表铺")
            s = book(r)
            s.journal.data["projects"]["learn"] = 9
            s.journal.save()
            self.assertEqual(s.living_history()[0]["motif"], "contrast")
            act(s, item, "reading_mark", page=1)
            if talk:
                act(s, item, "reading_talk", page=1, topic="turn")
            for action in ("idea", "draft", "revise", "compare", "keep"):
                r.now += timedelta(days=2)
                s = book(r)
                practice = Practice(s.hobbies)
                practice.perform("melody", action, practice.live[0] if practice.live else None, exercise(5))
                s.save()
            s = book(r)
            p = s.hobbies.public()[0]
            self.assertEqual(p["steps"][0]["goal"], 0)
            return item, p

        with isolated() as r:
            _, baseline = run(r, False)
        with isolated() as r:
            item, influenced = run(r, True)
            self.assertEqual(
                [row["artifact"] for row in versions(baseline)], [row["artifact"] for row in versions(influenced)]
            )
            self.assertEqual((selected(baseline), selected(influenced)), (2, 1))
            s = book(r)
            end = influenced["steps"][-1]
            self.assertEqual(end["source"]["type"], "reading")
            self.assertNotIn(item["title"], str(s.living_history()))
            self.assertNotIn(item["text"], str(s.hobbies.data))
            # 用的是「她选的」初稿，来源既要有这份音符也要有选它的那一次取舍。
            origin = reference(influenced, versions(influenced)[0], picked=end)
            r.now += timedelta(days=2)
            s = book(r)
            Practice(s.hobbies).perform("weave", "idea", None, origin)
            s.save()
            r.now += timedelta(days=2)
            s = book(r)
            child = s.hobbies.public()[-1]
            Practice(s.hobbies).perform("weave", "draft", child, None)
            s.save()
            together(book(r), child, 1, 2)
            visible_now = visible(book(r))
            act(book(r), item, "reading_toggle", allow=False)
            self.assertFalse(visible(book(r)))
            act(book(r), item, "reading_toggle", allow=True)
            self.assertEqual(visible(book(r)), visible_now)
            act(book(r), item, "reading_forget", page=1)
            r.restart()
            s = book(r)
            self.assertNotIn(child["id"], s.snapshot)
            self.assertNotIn(end["seal"], s.snapshot)
            self.assertEqual(len(visible(s)), 1)
            self.assertEqual(versions(s.hobbies.public()[0]), versions(influenced))
            self.assertFalse(selected(s.hobbies.public()[0]))


class Collaboration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        BASE.mkdir(parents=True, exist_ok=True)
        folder = TemporaryDirectory(dir=BASE, prefix="projects-branches-")
        cls.addClassCleanup(folder.cleanup)
        cls.store = {n: Path(folder.name) / f"{n}.db" for n in (96, 99, 103, 117)}
        with isolated() as r, patch("socket.socket.connect", side_effect=AssertionError("unexpected connection")):
            cls.cloth, cls.tune, cls.game = sample_start(r)
            for n in range(96, 118):
                if n != 96:
                    tick(r)
                if n in cls.store:
                    with closing(sqlite3.connect(cls.store[n])) as output:
                        r.service.db.backup(output)

    def saved(self, n):
        return isolated(self.store[n], n)

    def test_concrete_disagreement_retains_original_and_allows_a_joint_gift(self):
        with self.saved(117) as r:
            s = book(r)
            after = s.living_history()
            self.assertEqual(r.calls, 0)
            self.assertTrue(all(not row["lean"] for row in after if row["action"] not in ("keep", "decide")))
            by_kind = {}
            for old in (self.tune, self.game, self.cloth):
                updated = piece(s, old)
                block = updated["duet"]["branch"]
                by_kind[updated["kind"]] = block
                self.assertEqual(block["state"], "chosen")
                self.assertEqual(old["steps"], updated["steps"][: len(old["steps"])])
                source = next(step["artifact"] for step in old["steps"] if step.get("version") == block["version"])
                joint = block["steps"][0]["artifact"]
                self.assertTrue(crafts.valid(joint, updated["kind"]))
                spot = block["spot"] - 1
                self.assertNotEqual(joint, source)
                self.assertEqual(crafts.units(joint)[spot], crafts.units(source)[spot])
                dates = [block["at"][:10]] + [step["at"][:10] for step in block["steps"]]
                self.assertEqual(dates, sorted(set(dates)))
                if old is self.game:
                    self.assertEqual(solve(joint), [joint["rows"]])
            song = by_kind["melody"]
            self.assertEqual(
                (song["version"], song["spot"], song["favorite"], song["favoriteVersion"]), (2, 3, "other", 1)
            )
            self.assertIn("10 个半音", song["steps"][1]["note"])
            first, last = [step["artifact"] for step in self.tune["steps"] if "artifact" in step]
            self.assertEqual((crafts.measure(first), crafts.measure(last)), (1, 0))
            self.assertTrue(any(value == 10 for _, value, _ in aesthetics.features(first)))
            gift = by_kind["weave"]["keepsake"]
            self.assertNotEqual(gift["artifact"], by_kind["weave"]["steps"][0]["artifact"])
            desk = s.room()["project"]
            self.assertEqual(
                (desk["variant"], desk["id"], desk["artifact"]), ("gift", self.cloth["id"], gift["artifact"])
            )
            self.assertIn("心意", s.project_opening().cue)
            r.restart()
            with self.assertRaises(Stale):
                s.room()
            self.assertEqual(book(r).living_history(), after)
            self.assertIn("第 2 稿的第 3 小节", r.say("我们一起改的曲子，你最后选了哪一稿？"))
            self.assertIn("10 个半音", r.say("为什么你会选《两行音符以后》的第一稿？"))
            self.assertIn("10 个半音", r.say("你为什么喜欢《两行音符以后》？"))
            self.assertIn("第 1 行", r.say("你给我的心意是什么？"))
            s = book(r)
            unknown = s.hobbies.cue("你那首小曲《两行音符以后又加了一节》写完了吗？", False, False, "")
            self.assertEqual(unknown.missing, "work")
            self.assertNotIn("10 个半音", unknown.cue)
            self.assertIsNone(s.reading.cue("你觉得书房的共创小曲怎么样？"))
            self.assertIsNone(s.hobbies.duets.cue("帮我把我们一起改的小曲重新编一下"))
            self.assertIsNone(s.hobbies.duets.cue("我们一起改的脚本现在怎样？"))
            self.assertIsNone(s.hobbies.duets.cue("你知道共同创作的署名怎么算吗？"))

    def test_early_trial_requires_real_invitation_and_still_has_its_own_judgment(self):
        with self.saved(99) as r:
            before = book(r)
            self.assertEqual(piece(before, self.tune)["duet"]["branch"]["state"], "waiting")
            self.assertTrue(before.hobbies.index[self.tune["id"]]["duetV1"]["steps"][0].get("artifact"))
            self.assertNotIn("make", [row["action"] for row in before.living_history() if row["domain"] == "duet"])
            self.assertNotIn("duet_make", [row["chosen"] for row in before.hobby_choices()])
            original = piece(before, self.tune)["kept"]
            r.say("我在窗下坐了一阵。", "给你看一段还没写完的草稿，远处有一道低矮的墙。")
            r.now += timedelta(minutes=1)
            r.say("我想看这样的半成品。", "嗯，我记下啦。", key="approval")
            r.now += timedelta(minutes=1)
            s = book(r)
            self.assertEqual(s.mind.later.bias("draft"), 1)
            self.assertEqual(piece(s, self.tune)["duet"]["branch"]["state"], "tried")
            self.assertIn("duet_make", [row["chosen"] for row in s.hobby_choices()])
            trial = next(row for row in s.living_history() if row["domain"] == "duet" and row["action"] == "make")
            self.assertEqual(trial["sources"], s.mind.later.sources("draft"))
            self.assertEqual(piece(s, self.tune)["kept"], original)
            r.service.retract(OWNER, "approval")
            r.restart()
            s = book(r)
            self.assertEqual(piece(s, self.tune)["duet"]["branch"]["state"], "waiting")
            self.assertNotIn(trial["token"], str(s.living_history()))
            self.assertNotIn("duet_make", [row["chosen"] for row in s.hobby_choices()])
            self.assertEqual(piece(s, self.tune)["kept"], original)

    def test_disagreement_can_be_offered_but_the_feedback_does_not_decide(self):
        with self.saved(103) as r:
            baseline = book(r)
            chosen = piece(baseline, self.tune)["duet"]["branch"]["favoriteVersion"]
            self.assertFalse(list(baseline.hobbies.duets.openings()))
            r.say("你想怎么选？", "我倒是不太同意你，还是想留一点不同。")
            r.now += timedelta(minutes=1)
            r.say("我尊重你和我的分歧。", "嗯。", key="opinion")
            r.now += timedelta(minutes=1)
            s = book(r)
            self.assertEqual(s.mind.later.bias("opinion"), 1)
            self.assertEqual(piece(s, self.tune)["duet"]["branch"]["favoriteVersion"], chosen)
            self.assertIn("不同的选择", s.project_opening().cue)
            self.assertTrue(set(s.mind.later.sources("opinion")) <= set(s.project_opening().sources))
            r.service.retract(OWNER, "opinion")
            s = book(r)
            self.assertFalse(list(s.hobbies.duets.openings()))
            self.assertEqual(piece(s, self.tune)["duet"]["branch"]["favoriteVersion"], chosen)

    def test_pin_withdraw_and_repeated_request_are_distinct(self):
        with self.saved(117) as r:
            s = book(r)
            previous, history = piece(s, self.cloth), s.hobby_history()
            self.assertEqual(s.room()["project"]["variant"], "gift")
            act(s, self.cloth, "project_pin", number=2)
            self.assertTrue(s.room()["project"]["pinned"])
            self.assertNotIn("variant", s.room()["project"])
            self.assertEqual(piece(s, self.cloth)["duet"], previous["duet"])
            act(s, self.cloth, "project_pin", number=0)
            self.assertEqual(s.room()["project"]["variant"], "gift")
            stale = book(r)
            before = s.project_version()
            act(s, self.cloth, "project_withdraw")
            self.assertNotEqual(before, s.project_version())
            with self.assertRaises(Stale):
                act(stale, self.cloth, "project_withdraw")
            r.restart()
            s = book(r)
            self.assertEqual(s.hobby_history(), history)
            self.assertIsNone(piece(s, self.cloth)["duet"]["branch"])
            self.assertNotIn("variant", s.room()["project"])
            self.assertNotIn(previous["duet"]["branch"]["keepsake"]["title"], str(s.living_history()))
            self.assertNotIn("给你留了一份", r.say("你给我的心意是什么？"))
            self.assertTrue(piece(book(r), self.cloth)["duet"]["canStart"])

    def test_pause_counts_towards_the_four_open_offers(self):
        with self.saved(96) as r:
            s = book(r)
            other = next(p for p in visible(s) if p["duet"]["canStart"])
            together(s, other, 1, 1)
            self.assertEqual(s.hobbies.duets.occupied(), 4)
            act(s, self.cloth, "project_pause")
            r.restart()
            s = book(r)
            self.assertEqual(s.hobbies.duets.occupied(), 4)
            self.assertFalse(s.hobbies.duets.pending(s.hobbies.index[self.cloth["id"]]))
            act(s, self.cloth, "project_withdraw")
            self.assertEqual(s.hobbies.duets.occupied(), 3)

    def test_invalid_payload_stop_and_expiration(self):
        with self.saved(96) as r:
            s = book(r)
            other = next(p for p in visible(s, "melody") if not p["duet"]["canWithdraw"])
            before = s.snapshot
            for changes in (
                {"number": True},
                {"spot": 0},
                {"spot": 9},
                {"spot": "3"},
                {"number": 3},
                {"consent": 1},
                {"consent": False},
                {"label": "指定她选"},
                {"artifact": {}},
                {"versionNumber": 1},
                {"kept": 1},
                {"lean": 1},
            ):
                with self.assertRaises(ValueError):
                    act(s, other, "project_duet", **dict({"number": 1, "spot": 1, "consent": True}, **changes))
            with self.assertRaises(ValueError):
                act(s, other, "project_duet", number=1, spot=1)
            with self.assertRaises(ValueError):
                together(s, self.tune, 1, 1)
            self.assertEqual(s.snapshot, before)
            with self.assertRaises((ValueError, Stale)):
                together(s, {"id": f"{0:032x}"}, 1, 1)
            r.say("暂停共同创作")
            stopped = book(r)
            self.assertEqual(stopped.rules.get("duet"), "pause")
            self.assertIsNone(piece(stopped, self.tune)["duet"]["branch"])
            self.assertNotIn("duet", [row["domain"] for row in stopped.living_history()])
            with self.assertRaises(ValueError):
                together(stopped, other, 1, 1)
            tick(r, 40)
            r.say("恢复共同创作")
            s = book(r)
            for p in (self.tune, self.cloth, self.game):
                b = piece(s, p)["duet"]["branch"]
                self.assertEqual(b["state"], "expired")
                self.assertFalse(b["steps"])
            self.assertFalse(any(s.hobbies.duets.pending(p) for p in s.hobbies.public()))

    def test_tampering_fails_closed_and_preserves_verified_prefix(self):
        with self.saved(117) as r:
            s = book(r)
            raw = json.loads(s.snapshot)
            original = piece(s, self.cloth)
            for kind in ("spot", "source", "make", "decide", "give"):
                changed = deepcopy(raw)
                record = next(p for p in changed["hobbiesV1"]["tracks"] if p["id"] == self.cloth["id"])
                b = record["duetV1"]
                if kind in ("spot", "source"):
                    b[kind] = 2 if kind == "spot" else "made-up"
                else:
                    row = next(row for row in b["steps"] if row["kind"] == kind)
                    row["note"] = "虚构的留念"
                s.journal.store.state_set(s.key, json.dumps(changed, ensure_ascii=False))
                r.restart()
                checked = book(r)
                seen = piece(checked, self.cloth)
                self.assertEqual(seen["steps"], original["steps"])
                self.assertNotIn("虚构的留念", str((checked.room(), checked.view(""), checked.living_history())))
                if kind in ("spot", "source"):
                    self.assertIsNone(seen["duet"]["branch"])
                else:
                    self.assertIsNone(seen["duet"]["branch"]["keepsake"])
                if kind == "give":
                    self.assertEqual(seen["duet"]["branch"]["steps"], original["duet"]["branch"]["steps"][:2])
                s = checked

    def test_each_parent_link_is_checked_before_sharing_or_editing(self):
        with self.saved(117) as r:
            s = book(r)
            shelf = s.view("")
            root = next(p for p in shelf["projects"] if p["id"] == self.game["origin"]["id"])
            source = s.find(root["steps"][0]["sourceId"])
            act(s, source, "pause")
            self.assertFalse(
                {self.game["id"], self.tune["id"], self.cloth["id"]} & {p["id"] for p in visible(book(r))}
            )
            self.assertNotIn("duet", [r["domain"] for r in book(r).living_history()])
            self.assertNotIn(self.cloth["id"], str(book(r).room()))
            act(book(r), source, "resume")
            self.assertEqual(book(r).view("")["projects"], shelf["projects"])
            for switch, fields, restore in (
                ("project_hobbies", {"allow": False}, {"allow": True}),
                ("reflection", {"mode": "shadow"}, {"mode": "active"}),
                ("links", {"allow": False}, {"allow": True}),
            ):
                post(book(r), switch, **fields)
                self.assertNotIn("duet", [row["domain"] for row in book(r).living_history()])
                post(book(r), switch, **restore)
                self.assertEqual(book(r).view("")["projects"], shelf["projects"])
            act(book(r), self.cloth, "project_pause")
            self.assertEqual(
                piece(book(r), self.cloth)["duet"],
                {"canWithdraw": True, "canStart": False, "branch": None, "choices": []},
            )
            act(book(r), self.cloth, "project_withdraw")
            act(book(r), self.cloth, "project_resume")
            self.assertIsNone(piece(book(r), self.cloth)["duet"]["branch"])
            act(book(r), source, "remove")
            r.restart()
            s = book(r)
            for p in (self.game, self.tune, self.cloth):
                self.assertNotIn(p["id"], s.snapshot)
            self.assertNotIn("duet", [r["domain"] for r in s.living_history()])


if __name__ == "__main__":
    if sys.argv[1:] == ["--sample"]:
        export_sample()
    else:
        unittest.main()
