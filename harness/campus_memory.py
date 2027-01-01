"""Server-owned shared notebook. Imported saves are untrusted, including the game's own prose."""
from hashlib import sha256
import re

PLACES = dict(bridge="长桥接银杏", lake="明远湖拍照", tea="i 创街泡茶", book="图书馆装订短篇",
              meal="青春广场拼餐", loom="一教绣书签", play="二号运动场打羽毛球", boat="白石桥玩纸船")
DAYS = ("", "09.11", "09.17", "09.24", "10.03", "10.12", "10.18", "10.23", "10.31", "11.06", "11.14", "11.22", "11.29", "自由散步")
TEAS = ("竹叶青", "茉莉花茶", "红茶")
EXTRAS = ("原味", "桂花", "方糖", "窗台薄荷")
TEA_MENU = {tea + " · " + add: tea + ("，没有加配料" if not j else "，加了" + add)
            for tea in TEAS for j, add in enumerate(EXTRAS)}
DISHES = ("麻婆豆腐", "清炒西兰花", "萝卜鸡汤", "番茄炒蛋", "宫保鸡丁", "白米饭", "土豆烧牛肉", "小汤圆", "拍黄瓜")
FLOWERS = ("三色堇", "小雏菊", "金盏菊")
CROPS = ("小萝卜", "薄荷", "樱桃番茄", "草莓", "小雏菊", "金盏菊", "向日葵", "三色堇")
CRAFTS = ("小兔便当", "草莓冰饮", "日落花框", "口袋花束", "窗边香囊", "粉红印章", "晚风凉面", "双色信纸")
YARD_END = ("两座窗台", "下午三点换班", "雨停以后也有空", "第四把椅子")
YARD_WEEKS = ("一", "二", "三", "四", "五", "六", "七", "八", "九", "十", "十一", "十二")
YARD_STORY = (
    ("一份没写完的租约", "画了两只挨着的花盆", "写下等下一双手", "让认领表的最后一行先空着"),
    ("六点四十的轮值表", "轮流带一周的闹钟", "做了换班的可撕纸条", "一起去吃热早饭"),
    ("把远的那头给我", "量了行李箱能放的花盆", "想听汐音的第一期节目", "说起想念，也想听她讲实习的城市"),
    ("小满的收据", "把露水封在玻璃片上", "做了轮流写的天气簿", "在屋檐下等三滴真雨"),
    ("借给凌晨的十分钟", "录了两只饭盒之间的声音", "请郭叔讲雾里的故事", "一路录下回去的声音"),
    ("黄线以内", "量了门宽，一人推一头", "和维修队一起改线路", "先问了汐音想负责什么"),
    ("蓝碗裂开的时候", "用蓝铅笔画了碗的弧线", "买了两只不同的杯子", "在池边陪汐音难过了一会儿"),
    ("空椅子练习", "约了只投不催的信箱", "约好周五交换一分钟声音", "商量好想发就发、有空再看"),
    ("第一位来认地的人", "给郭叔留了带轮子的箱子", "找下午三点的接班人", "让郭叔自己填轮值表"),
    ("节目表里没有你的名字", "署名为暂时借帽子的人", "在片尾谢过录音的人", "决定保留一段私下的录音"),
    ("行李限重", "想秋天去听一次现场", "还想留在花圃管一季", "给汐音看了自己的申请稿"),
    ("最后一格写什么", "选了把能带走的带走", "把钥匙交给下一班", "把地还给一场雨"),
)
CORD = ("松绿", "姜黄", "蔷薇", "湖蓝")
PROJECTS = ("小剧场", "种子架", "听音角")
BORROWERS = ("小满", "郭叔", "邱婆婆", "阿芮", "林桐", "周师傅")
VISITS = ((0, 1, 2), (3, 4, 5), (0, 2, 4), (1, 3, 5), (2, 3, 4), (0, 1, 5),
          (1, 2, 3), (0, 4, 5), (2, 3, 5), (0, 1, 4), (0, 2, 5), (1, 3, 4))
TITLES = ("声音采集课", "楼上种四季", "坐车到尽头", "借来的光", "布头有春天", "空房间的狗",
          "灶上两只碗", "小城怎样盖", "水岸来客", "明天会下雨吗", "拆开再装好", "幕后十分钟")
DATES = ("09.15", "09.22", "09.29", "10.06", "10.13", "10.20", "10.27", "11.03", "11.10", "11.17", "11.24", "12.01")
STORIES = ("《只在周三靠岸》", "《第七个抽屉》", "《迟到的雪》")
SPRING = (
    ("03.08", "旧电话归还日", "整理社团值班室的电话线，收下三粒种子"),
    ("03.13", "借我半扇窗", "一起在窗边育苗，把种子分给三只纸杯"),
    ("03.21", "走错的第七步", "把走散的两张底片配回一对"),
    ("03.29", "四点钟有阵雨", "沿着雨天的路找到屋檐"),
    ("04.05", "一张借据", "把修鞋婆婆和小皮鞋的故事排成八段"),
    ("04.14", "缺席的合影", "整理春游时拍下的照片"),
    ("04.23", "第二次发芽", "给幼苗换盆，给两盆苗分水"),
    ("05.04", "第九十九把伞", "一起理顺借伞摊的拉绳"),
    ("05.13", "暂不刊登", "校对写着借晴天的小铺和一条小狗的故事"),
    ("05.24", "坏掉的星期六", "试着看懂换乘路线"),
    ("06.08", "旅行前的倒数", "收好这个学期各自留下的相片"),
    ("06.21", "两张返程票", "在车站写下了暑假的行李签"),
)
STAMP = ("叶子", "音符", "茶杯", "风", "书", "心")
INK = ("青黛", "柿红", "秋棠", "鸢蓝")
CHANNELS = tuple(PLACES) + ("garden", "studio", "club", "library")
ASK = re.compile(r"江安慢信|校园游戏|窗下有块地|周六不用打卡|共享厨房|江安.{0,6}(游戏|存档|手账|故事|育苗|[棋灯伞]|晚班)|慢信.{0,6}(进度|手账|里|结局)|等风的人|借一盏灯|游戏.{0,12}(江安|记得|一起|明远湖|手账|琴房|书签|我们|三月|晚班|存档|剧情|窗台|春天|对弈|上次)")
FORGET = re.compile(r"忘掉|忘了吧|忘记|不再记|撤回|删除|清空|放下这|别再提|不要再提|不提|不想提|别提|别记|不要记|不要聊|不许说|别再说|不要告诉|别告诉|不想聊|别聊|别把|不要把|取消互通|关闭互通|不再分享")
CUE = re.compile("还记得|记不记得|记得吗|那[次天盆杯本盘朵场枚张条盏段首个回晚顿年]|上次|当时|以前我们|我们一起|咱俩|咱们|后来|你送我|送你的|送给你|哪种|哪本|什么颜色|叫什么|第几|第[一二三四五六七八九十百0-9]+(?:[周班次话]|个周六)|游戏里")
WORDS = {
    "bridge": ("长桥", "银杏", "接叶"),
    "lake": ("明远湖", "拍照", "合照", "照片", "相机", "胶片", "底片"),
    "book": ("图书馆", "装订", "短篇", "散页", "书页"),
    "tea": ("泡茶", "喝茶", "泡的茶", "泡了什么茶", "泡的是什么茶", "茶里", "加了什么", "什么茶", "哪种茶", "茶叶", "花茶", "杯茶", "茶底", "配料", "茶汤", "茉莉", "桂花", "薄荷茶") + TEAS,
    "meal": ("周六", "共享厨房", "一起做饭", "厨房", "饭票", "食堂", "午餐", "点的菜", "吃的什么", "一起点菜", "吃了什么", "点了", "拼餐", "一餐厅", "青春广场") + DISHES,
    "boat": ("纸船", "白石桥", "渡轮", "银杏号"),
    "play": ("羽毛球", "运动场", "回球"),
    "loom": ("刺绣", "绣", "书签", "一教"),
    "yard": ("花圃", "窗下有块地", "雨图", "种了", "收成", "收获", "浇遍", "种券", "采摘", "做手工", "委托", "香囊", "便当", "花束", "拼贴", "小画") + CROPS + CRAFTS,
    "garden": ("窗台", "幼苗", "种花", "薄荷", "纸杯", "发芽", "种子", "花盆", "育苗") + FLOWERS,
    "gift": ("书签", "送的礼物", "送给你的礼物", "压花", "书里", "绳子", "绳色", "哪朵花", "什么花", "夹在") + FLOWERS,
    "picnic": ("野餐", "橘子", "格子布"),
    "winter": ("广播", "录音", "环境声", "冬日节目", "声音剪辑", "电话线", "留白", "剪辑"),
    "studio": ("明信片", "琴房", "钢琴", "合奏", "声轨"),
    "spring": ("行李签", "返程票", "借伞", "春游", "换乘", "车站", "春季", "归还日"),
    "library": ("晚班", "值的班", "值班", "借书", "图书室", "选书", "推荐了", "借了") + BORROWERS + TITLES + PROJECTS,
    "club": ("五子棋", "黑白棋", "下棋", "对弈", "棋局", "印章", "练习簿"),
}
MAX_CARDS = 180


def index(n, length):
    return type(n) is int and 0 <= n < length


def choice(seq, n, default=""):
    return seq[n] if index(n, len(seq)) else default


def exact(mapping, key, default=""):
    return mapping.get(key, default) if type(key) is str else default


def obj(v):
    return v if type(v) is dict else {}


def array(v):
    return v if type(v) is list else []


# Plot decisions are separately opt-in. The codes mirror story.js, winter.js, spring.js and lamp.js.
AUTUMN_END = {
    "date": ("晚一点回去", "秋天两个人说了心意，从此走过长桥多花七分钟"),
    "wait": ("下次再问我", "说出喜欢后，汐音想再相处一阵，下个星期三她先去占了座"),
    "zine": ("第二位作者", "决定一起署名，把第一本册子寄给图书馆"),
    "inside": ("只有两册", "只做两本小册子，书脊没有定价，留给彼此"),
    "pals": ("固定的空座", "约好做朋友，课表换了三回，还给彼此留着同一格空白"),
    "letter": ("寄往以后", "留了两个信封，约好过完这个冬天再互相写信"),
    "duet": ("一人一只耳机", "一人戴一只耳机，反复听了二十四秒的江安"),
}
WINTER_END = {
    "voices": ("耳机的另一边", "让两个人的声音都留在了播出的校园节目里"),
    "field": ("无人的江安", "节目只放了环境声，开学后却有许多人说听见了自己"),
    "home": ("限量两席", "把没进节目单的版本留给彼此，在两间卧室同时播放"),
    "live": ("第三把椅子", "留下旧电话，三月的第一位听众自己拉开椅子坐了下来"),
}
SPRING_END = {
    "together": ("夏天有两把钥匙", "暑假一起留在江安，先回去的人决定晚饭吃什么"),
    "parallel": ("两本值班簿", "留在江安各忙各的，走廊两头总有一扇窗开着"),
    "radio": ("隔一站，听见你", "在不同城市过暑假，把两地的雨声接在同一副耳机里"),
    "private": ("没有邮戳的一封信", "各自过了一个夏天，迟到的信封里放了九张车票"),
    "table": ("老位置，靠窗", "分别旅行，回来后坐回老位置，用两只碗分了一份抄手"),
    "trip": ("下一站不换乘", "两张回程票夹在不同的书里，在同一站下车赴约"),
}
LAMP_END = {
    "reading": ("请翻到第十三页", "办了第一次公开朗读会，窗外有人推开窗想再听一次"),
    "seed": ("长出来的书", "把种子夹进手抄本，请读者在扉页记下发芽的日子"),
    "night": ("闭馆以后也能听", "在走廊挂了一副耳机，闭馆后还能听见汐音读书"),
    "keep": ("两名保管人", "把写给彼此的两页留在铁皮盒里，每月开盒读信再添两封"),
}
WISHES = ((8,10,4), (3,11,2), (0,1,7), (6,5,9), (2,8,4), (9,7,0),
          (4,3,11), (10,6,5), (11,2,1), (5,3,0), (7,6,10), (1,9,5))
SPRING_PICKS = (
    ("收下一只纸杯，给汐音留了两只", "把三粒种子缝进纸袋", "把旧笔袋交给汐音，自己抱箱子"),
    ("约好三杯幼苗轮流坐窗边", "想带一杯回去，隔几天对照身高", "决定先问问林桐愿不愿意照料一杯"),
    ("两个人一起站进玻璃的倒影里", "等汐音走完第七步再拍", "把相机交给汐音，请她来拍"),
    ("想在夏天一起做一件两个人都愿意做的事", "夏天想留些时间给自己，还没想好怎么过", "夏天想回家安静一阵"),
    ("约好等汐音说可以了才动笔改稿", "想当听众，听汐音自己读", "决定让稿子在汐音那里再睡两个晚上"),
    ("把合影的说明交给汐音写", "请汐音分最后一块蛋糕", "约汐音安静地多走一站路"),
    ("决定给多出来的小苗单独腾个窝", "给小苗起名十七，准备带给林桐", "先给小苗插个问号，等它长出样子"),
    ("约好周六一起去帮忙洗照片", "分头教洗照片、打听搪瓷杯能不能修", "准备把洗照片的步骤画下来"),
    ("在图书馆认真谈了彼此的心意", "想再多磨蹭五分钟，一起慢慢走", "决定也把自己的答案写下来"),
    ("约好下周一起去图书室看一眼", "把票留到开学，约一次旅行", "两人一人收一张票，不限归期"),
    ("约好每周拍一次同一时刻的天空，汐音选了下午五点", "约好各找一件会发出声音的东西", "暑假不留作业，想分享时再分享"),
    ("想为彼此单独留一段相处的时间", "想把夏天攒下的东西摊开给对方看", "想空手见面，汐音说只带一把伞"),
)


WORDS["plot"] = ("蓝碗", "水开之前", "两条鱼的湖", "周六不用打卡", "结局", "决定", "约定", "当时选", "暑假", "想约", "表白", "告白", "回信", "铁皮盒", "五点",
                 "第七步", "多走一站", "谁来拍", "多出来的小苗", "一起留校", "分支", "哪条线", "后来怎么样") + tuple(
                    title for entries in (AUTUMN_END, WINTER_END, SPRING_END, LAMP_END) for title, _ in entries.values())


WORDS["plot"] += YARD_END + tuple(ch[0] for ch in YARD_STORY) + ("认领表", "实习", "剧情", "最后一格")


def yard_cards(w, story, card):
    day = w.get("day")
    if not index(day, 85):
        return
    picks = array(w.get("picks"))
    for i, numeral in enumerate(YARD_WEEKS[:1+day//7]):
        report = obj(choice(array(w.get("reports")), i))
        date = "花圃第" + numeral + "周"
        parts = []
        for key, words, group in (("sow", "种了", CROPS), ("cut", "收获了", CROPS), ("made", "一起做了", CRAFTS),
                                  ("given", "汐音收下了拼贴画", CRAFTS), ("kept", "搭档留下了拼贴画", CRAFTS),
                                  ("help", "汐音帮忙", ("浇遍干土", "采摘", "换种券"))):
            mask = report.get(key)
            if index(mask, 1 << len(group)) and mask:
                parts.append(words + "、".join(c for k, c in enumerate(group) if mask & (1 << k)))
        for key, phrase in (("visits", "完成了{}份委托"), ("rain", "解开了{}张雨图")):
            count = report.get(key)
            if index(count, min(7, day-i*7+1)+1) and count:
                parts.append(phrase.format(count))
        if parts:
            card("yard", date, "窗下有块地 · 第" + numeral + "周", date + "，" + "，".join(parts))
        if not story or (i == 11 and day < 83):
            continue
        pick = choice(picks, i)
        if index(pick, 3):
            ch = YARD_STORY[i]
            card("plot", date, ch[0], "在花圃《" + ch[0] + "》里，" + ch[pick+1])
    if story and day == 84 and len(picks) == 12 and all(index(n, 3) for n in picks):
        counts = [picks[:-1].count(i) for i in range(3)]
        last = picks[-1]
        title = YARD_END[3 if max(counts) - counts[last] >= 4 else last]
        card("plot", "花圃终信", title, "在花圃《窗下有块地》走到结局《" + title + "》")


def plot_cards(s, flags, spring, winter, card):
    def ending(date, entries, key):
        if row := exact(entries, key):
            card("plot", date, row[0], date + "结局《" + row[0] + "》里，" + row[1])

    autumn = s.get("ending")
    if s.get("phase") != "epilogue":
        ending("秋日篇", AUTUMN_END, autumn)
    if winter.get("ep") == 6:
        key = flags.get("ws")
        if key == "air" and index(winter.get("gap"), 7):
            key = "voices" if flags.get("wd") == "answer" and winter["gap"] >= 3 else "field"
        ending("冬日篇", WINTER_END, key)
    n = spring.get("ep")
    if not index(n, 13):
        return
    picks = [exact({"0":0, "1":1, "2":2}, flags.get("spr"+str(j)), None) for j in range(24)]
    for i, phrases in enumerate(SPRING_PICKS[:n]):
        if line := choice(phrases, picks[2*i+1]):
            date, title, _ = SPRING[i]
            card("plot", date, title+" · 决定", "在《"+title+"》里，"+line)
    if n != 12 or None in picks:
        return
    if picks[22] == 0:
        result = "together" if sum(picks[j] == 0 for j in (5,9,15,21)) >= 2 else "parallel"
    elif picks[22] == 1:
        result = "private" if 2 in (picks[21], picks[23]) else "radio"
    else:
        date = autumn == "date" or (autumn != "pals" and flags.get("wr") == "two" and
                (flags.get("wk") == "listen" or flags.get("wh") == "split" or flags.get("wd") == "answer"))
        rel = obj(spring.get("start")).get("rel") or ("date" if date else "pals" if autumn == "pals" else "wait")
        together = rel == "date" or (rel != "pals" and picks[17] == picks[19] == 0)
        result = "trip" if together and picks[23] == 0 else "table"
    ending("春季篇", SPRING_END, result)
    room = obj(spring.get("room"))
    past = array(room.get("past"))
    if room.get("day") != 12 or len(past) != 12 or flags.get("lamp11") not in ("0", "1", "2"):
        return
    hours = [0, 0, 0]
    for entry, wishes in zip(past, WISHES):
        project, books = obj(entry).get("project"), array(obj(entry).get("books"))
        if not index(project, 3) or len(books) != 3 or not all(index(x, 12) for x in books):
            return
        hours[project] += 1 + int(sum(i == j for i, j in zip(books, wishes)) >= 2)
    best = ("reading", "seed", "night")[hours.index(max(hours))]
    ending("图书室晚班", LAMP_END, {"0":"reading", "1":best, "2":"keep"}[flags["lamp11"]])


def describe(save, story=False):
    """Derive date and content exclusively from bounded fields or known menu choices."""
    s = obj(save)
    flags = obj(s.get("flags"))
    result = {}

    def card(group, date, title, detail):
        # A week grows in place. Hiding that page also covers future additions to it.
        payload = (group, date, title) if group == "yard" else (group, date, title, detail)
        code = sha256("\0".join(payload).encode()).hexdigest()[:24]
        result[code] = dict(id=code, kind=group, date=date, title=title, detail=detail)

    seen = {k: 0 for k in PLACES}
    for i, row in enumerate(array(s.get("pages"))[:800]):
        p = obj(row)
        k = p.get("id")
        if not exact(PLACES, k):
            continue
        date = choice(DAYS, p.get("day", i+1), "自由散步")
        detail = "一起在" + PLACES[k]
        if k == "meal":
            picks = array(p.get("dishes"))
            if len(picks) == 3 and all(index(v, 9) for v in picks) and len(set(picks)) == 3:
                detail = "在西园一餐厅点了" + "、".join(DISHES[v] for v in picks)
        elif k == "tea":
            tea = exact(TEA_MENU, p.get("title"))
            if tea:
                detail = "两个人在 i 创街泡了" + tea
        elif k == "book" and p.get("good") is True and p.get("title") in STORIES:
            detail = "一起把汐音的短篇" + STORIES[STORIES.index(p["title"])] + "装订成册"
        elif k == "bridge" and p.get("good") is True:
            detail = f"在长桥接住了{5+seen[k]%3}片银杏叶"
        elif k == "play" and p.get("good") is True:
            detail = f"在二号运动场打羽毛球，来回接了{4+seen[k]%3}次"
        elif k == "boat" and p.get("good") is True:
            detail = "让「" + ("小纸船", "课表渡轮", "银杏号")[seen[k] % 3] + "」停在白石桥的影子里"
        elif k == "loom" and p.get("good") is True:
            detail = "在一教连廊绣了一枚" + ("心形", "小茶杯", "小银杏")[seen[k] % 3] + "书签"
        elif k == "lake":
            photo = obj(choice(array(s.get("photos")), p.get("photo")))
            if index(photo.get("model"), 6):
                detail = "在明远湖拍照，汐音也入镜了"
        seen[k] += 1
        card(k, date, PLACES[k], detail)
    if s.get("photos"):
        card("lake", "相册", "校园照片", "把校园照片收进了相册")
    if index(s.get("bloom"), 1000001) and s["bloom"] >= 4:
        card("garden", "窗边", "窗台上的薄荷", "养大了窗台的薄荷，可以摘两片泡茶了")
    b = obj(s.get("botany"))
    gift = obj(b.get("gift"))
    if gift:
        flower = choice(FLOWERS, gift.get("flower"))
        color = choice(CORD, gift.get("color"))
        note = "做了" + (color + "色挂绳的" if color else "") + flower + "压花书签"
        page = exact({"start":"第一页", "last":"结尾前一页", "random":"随手翻到的一页"}, flags.get("bookmark"))
        if page:
            note += "，送给汐音，夹在" + page
        card("gift", choice(DAYS, gift.get("day"), "窗边"), "压花书签", note)
    if len(array(s.get("basket"))) == 3:
        picnic = exact({"half":"分了一只橘子", "extra":"在格子布上写下十三", "sky":"一起躺下看天"}, flags.get("orange"))
        card("picnic", "明远湖", "湖边野餐", "一起在湖边野餐" + ("，"+picnic if picnic else ""))
    track = array(obj(s.get("tape")).get("track"))
    if len(track) == 6 and any(exact(PLACES, k) for k in track):
        card("studio", "琴房", "声音明信片", "在练琴房编排过声音明信片，用到了" +
             "、".join(dict.fromkeys(PLACES[k] for k in track if exact(PLACES, k))) + "的声音")
    w = obj(s.get("winter"))
    if index(w.get("ep"), 7) and w["ep"] >= 2:
        detail = "为冬日校园节目整理过环境声"
        if w["ep"] >= 4 and index(w.get("gap"), 7) and w["gap"]:
            detail += f"，剪辑时留了{w['gap']}秒的停顿"
        card("winter", "冬日篇", "请在嘀声后留言", detail)
    spring = obj(s.get("spring"))
    n = spring.get("ep")
    if index(n, 13):
        for j, (date, title, detail) in enumerate(SPRING[:n]):
            if j == 11:
                ticket = obj(choice(array(spring.get("records")), j))
                ink, stamp = choice(INK, ticket.get("ink")), choice(STAMP, ticket.get("stamp"))
                if ink and stamp:
                    detail += "，选的是" + ink + "色和" + stamp + "印章"
            card(("winter", "garden", "lake", "spring", "book", "lake", "garden", "spring", "book",
                  "spring", "lake", "spring")[j], date, title, detail)
        room = obj(spring.get("room"))
        d = room.get("day")
        if n == 12 and index(d, 13):
            for j, entry in enumerate(array(room.get("past"))[:d]):
                books = array(obj(entry).get("books"))
                project = choice(PROJECTS, obj(entry).get("project"))
                if project and len(books) == 3 and all(index(k, 12) for k in books) and len(set(books)) == 3:
                    picks = "，".join(BORROWERS[g]+"选了《"+TITLES[v]+"》" for g, v in zip(VISITS[j], books))
                    # Recommendations, not assertions that the readers accepted.
                    card("library", "次年 "+DATES[j], f"图书室第{j+1}次晚班",
                         "在图书室值晚班，给读者选书。给" + picks.replace("，", "，给") + "，收工前布置了" + project)
        games = obj(spring.get("games"))
        score = array(games.get("results"))
        if len(score) == 6 and all(index(v, 100000) for v in score):
            for j, kind in enumerate(("五子棋", "黑白棋")):
                a, b, c = score[3*j:3*j+3]
                if a+b+c:
                    card("club", "课后", kind, f"一起下了{a+b+c}局{kind}，搭档赢{a}局、平{b}局、汐音赢{c}局")
    weekends = array(obj(s.get("weekend")).get("past"))[:8]
    for i, row in enumerate(weekends):
        dish = choice(DISHES, obj(row).get("dish"))
        pick = obj(row).get("pick")
        if dish and index(pick, 2):
            day = "第" + "一二三四五六七八"[i] + "个周六"
            card("meal", day, "共享厨房 · "+dish, day+"和汐音在江安的共享厨房一起做了"+dish)
            if story:
                decisions = (("特意留出了那一天", "约好困了就回去"), ("在盒上画了鸟", "约好周三周五轮流来"),
                             ("说好迟到要先讲", "先把湿鞋烤干"), ("背对背听她读稿", "边洗碗边听她读稿"),
                             ("把两只蓝碗放在一起", "每周交换蓝碗"), ("请小满添一扇窗", "给故事里的人放假"),
                             ("给她装上路上的饭", "请她回来讲一个电影镜头"),
                             ("留下钥匙，迎来《水开之前》", "带碗去湖边，迎来《两条鱼的湖》"))
                card("plot", day, "周六不用打卡 · "+day, day+"在共享厨房，"+decisions[i][pick])
    yard_cards(obj(s.get("yard")), story, card)
    if story:
        plot_cards(s, flags, spring, w, card)
    return result


def sync(ledger, save):
    """Keep past routes, never promote a second copy on each autosave."""
    now = describe(save, ledger.get("story", False))
    archived = {c["id"]: c for c in ledger.get("cards", [])}
    previous = set(ledger.get("current", []))
    muted = set(ledger.get("muted", []))
    for key, row in now.items():
        if key in muted:
            continue
        if key not in previous or key not in archived:
            archived.pop(key, None)
        archived[key] = row
    ledger["cards"] = list(archived.values())[-MAX_CARDS:]
    ledger["current"] = [k for k in now if k in archived and k not in muted][-MAX_CARDS:]


def cards(ledger):
    current = set(ledger.get("current", []))
    return [dict(item, current=item["id"] in current) for item in reversed(ledger.get("cards", []))]


def recall(ledger, text):
    """Use a few relevant entries in ordinary dialogue, keeping story time and reality separate."""
    if FORGET.search(text) or re.search("现实[中里]|线下|真的去过|不是游戏|不要剧透", text):
        return ""
    request = ASK.search(text)
    tags = {tag for tag, keys in WORDS.items() if any(k in text for k in keys)}
    if not request and tags == {"plot"} and not re.search("游戏|结局|分支|江安|剧情|读档|图书室|回信|第七步|铁皮盒", text):
        return ""
    if not request and not (tags and CUE.search(text)):
        return ""
    weekend = re.search(r"第([一二三四五六七八1-8])个?周六", text)
    if weekend:
        number = weekend[1]
        which = "一二三四五六七八"[int(number)-1] if number.isdigit() else number
    yard = bool("yard" in tags and re.search("花圃|窗下有块地|雨图", text))
    when = re.search(r"第(十二|十一|[一二三四五六七八九十]|1[012]|[1-9])周", text) if yard else None
    if when:
        number = when[1]
        yard_date = "花圃第"+(YARD_WEEKS[int(number)-1] if number.isdigit() else number)+"周"
    matches = []
    for item in cards(ledger):
        if yard and (not item["date"].startswith("花圃") or when and item["date"] != yard_date):
            continue
        if yard and item["kind"] == "plot" and "plot" not in tags:
            continue
        if weekend and item["date"] != "第"+which+"个周六":
            continue
        if ("共享厨房" in text or "周六不用打卡" in text) and not item["date"].endswith("个周六"):
            continue
        group = item["kind"]
        exact_match = sum(len(k) for k in WORDS[group] if k in text and k in item["detail"])
        title = item["title"] in text
        score = 5 * (group in tags) + exact_match + 14 * title
        if not score and tags:
            continue
        if item["date"] in text:
            score += 12
        if re.search("以前那条分支|先前那条|读档前|另一个结局", text):
            score += 10 * (not item["current"])
        else:
            score += 2 * item["current"]
        matches.append((score, item))
    if not matches:
        return ""
    lines = []
    for _, item in sorted(matches, key=lambda pair: -pair[0])[:5 if request else 2]:
        route = "当前故事" if item["current"] else "以前玩过的分支"
        lines.append(f"〔{route}·{item['date']}〕{item['detail']}。")
    return ("\n【《江安慢信》游戏手账】搭档同意你们在聊天里回忆这些一起玩过的片段。"
            "这是游戏经历，不代表现实见面、现实关系或承诺。不同分支不可拼成同一段经历。"
            "只使用与这句话有关的一两处细节，自然地说出是在游戏里。若在说现实或把握不准，先确认，不要强扯。"
            "不补写对方的原话、题字、动机、输赢或没有记录的细节。不要把游戏事件记成现实事实。\n" + "\n".join(lines))


def evidence_line(context):
    # If ordinary chat cannot vouch for a detail, never lift its no-guess guard on model prose.
    lines = [row for row in context.splitlines() if row.startswith(("〔当前故事·", "〔以前玩过的分支·"))]
    if not lines:
        return ""
    item = lines[0]
    prefix = "在《江安慢信》以前那条分支里，" if "以前玩过" in item else "《江安慢信》的手账上还记着呢。"
    return prefix + item.split("〕", 1)[-1]


# Chat → game. Only fixed identifiers leave the matcher. A selected invitation is handled separately.
HOBBIES = (
    ("book", r"读书|看书|共读|小说|短篇|阅读|图书馆|散文|推理书"),
    ("tea", r"泡茶|喝茶|茶叶|薄荷茶|茉莉|红茶|竹叶青|杯茶|桂花茶"),
    ("garden", r"种花|养花|种薄荷|园艺|浇花|小雏菊|金盏菊|三色堇|养薄荷|向日葵|樱桃番茄|小萝卜|(?:种|栽|养).*草莓"),
    ("photo", r"摄影|拍照|拍张|拍合照|拍照片|镜头|胶片|明远湖"),
    ("music", r"弹琴|钢琴|作曲|旋律|听歌|听音乐|练琴"),
    ("meal", "做饭|厨房|白米饭|食堂|拼餐|一起吃饭|一餐厅|小汤圆|鸡汤|番茄炒蛋|宫保鸡丁|麻婆豆腐|土豆烧牛肉|西兰花|拍黄瓜"),
    ("play", "打球|打羽毛球|羽毛球拍"), ("boat", "叠船|纸船|白石桥"),
    ("loom", "刺绣|绣书签|绣花"), ("bridge", "银杏叶|捡银杏|接银杏|走长桥"),
    ("club", "下棋|黑白棋|五子棋|对弈"), ("library", "值晚班|图书室|看话剧|小剧场|听音角|种子架"),
)
DETAILS = {
    "tea": (("tea", TEAS), ("extra", ("原味", "桂花", "方糖", "薄荷茶"))),
    "meal": (("meal", DISHES),), "garden": (("seed", FLOWERS), ("crop", CROPS)),
    "club": (("chess", ("五子棋", "黑白棋")),), "library": (("project", PROJECTS),)
}
NEGATE = re.compile("不想|不爱|不愿|不去|不喜欢|不喝|不吃|不看|不玩|不碰|讨厌|反感|过敏|忌口|别再|不要|不再|算了|不打|别去|不约|别提|不感兴趣|拒绝|改天|没兴趣|从不")
INTENT = re.compile("我想|想和你|想去|想吃|想喝|想看|想种|想学|想养|想打|喜欢|要去|爱喝|爱吃|爱看|爱听|爱玩|平时|偏爱|一起|下次|约好|最爱|陪我|想要|要不|我们去|咱们去|我爱|我在|最近在|好想|可以去|带我|陪你")
PERSON = re.compile("朋友|同事|同学|别人|听说|他想|她想|她喜欢|他喜欢|哥哥|妹妹|妈妈|爸爸|据说|转发")
SENSITIVE = re.compile("密码|口令|凭据|账号|密钥|令牌|验证码|身份证|手机号|电话号|真名|不要记录|保密|隐私|私密|不告诉|不想分享|https?://|@|[0-9]{7,}|[a-zA-Z0-9_-]{28,}", re.I)
GAME_LINE = re.compile("江安慢信|窗下有块地|游戏里|校园游戏|游戏中|游戏手账")


def themes(lines):
    topics, prefs, skipped = [], {}, set()
    for _, text in lines:
        if SENSITIVE.search(text) or GAME_LINE.search(text):
            continue
        for part in reversed(re.split("[。！？!?\n；;]", text)):
            if PERSON.search(part):
                continue
            for key, pattern in HOBBIES:
                if key in skipped or not re.search(pattern, part):
                    continue
                phrase = re.sub(r"(?:不要|不想|别|不)加(?:方糖|糖|桂花|薄荷)", "", part) if key == "tea" else part
                if NEGATE.search(phrase) or FORGET.search(part):
                    skipped.add(key)
                    continue
                if not INTENT.search(part):
                    continue
                if key not in topics:
                    topics.append(key)
                if key == "tea" and re.search("不加糖|不加方糖|不要加糖|不要加方糖|无糖|不加配料|原味", part) and "桂花" not in phrase:
                    prefs.setdefault("extra", 0)
                for slot, options in DETAILS.get(key, ()):
                    for i, name in enumerate(options):
                        if name in phrase:
                            prefs.setdefault(slot, i)
                            break
    return {"topics": topics[:5], "prefs": {k: v for k, v in prefs.items()
            if any(k == slot for t in topics[:5] for slot, _ in DETAILS.get(t, ()))}}


class Incoming:
    """Only ordinary owner utterances plus evidence still visible to the current private view."""
    def __init__(self, history):
        from giftia.forms_of_address import Guard
        self.h = history
        self.state = history.owner_state()
        self.guard = Guard(self.state)
        self.blocked = history.store.forgotten_sources(history.instance, "private", "")
        self.min_memory = history.store.meta_get_int("handler_bound_mem_id")

    def safe(self, ids, text):
        from giftia.studio_guard import hidden
        return (ids and self.blocked.isdisjoint(ids) and not self.guard.contains(text)
                and not hidden(self.state, list(ids)) and not SENSITIVE.search(text))

    def utterances(self, source=None):
        h = self.h
        where = " AND u.id=?" if source is not None else ""
        rows = h.store._rows(f"""SELECT u.id,u.content,r.id AS reply FROM harness_turns t
            JOIN messages u ON u.id=t.input_id JOIN messages r ON r.id=t.reply_id
            WHERE t.principal=? AND t.binding=? AND t.purpose='ordinary-chat'
            AND {h.allowed("u")} AND u.role='user' AND {h.allowed("r")} AND r.role='assistant' {where}
            AND NOT EXISTS (SELECT 1 FROM memory_evidence e
                  JOIN memories m ON m.id=e.memory_id LEFT JOIN memory_annotations a ON a.memory_id=m.id
                  WHERE e.message_id IN (u.id,r.id) AND (m.forgotten<>0 OR m.sealed<>0 OR m.merged_into<>0
                    OR m.id<=? OR COALESCE(a.policy,'normal')<>'normal'))
            ORDER BY u.id DESC LIMIT 48""",
            (h.principal, h.binding, *h.bounds, *h.bounds, *((source,) if source is not None else ()), self.min_memory))
        for row in rows:
            text = row["content"].strip()
            if 0 < len(text) <= 400 and self.safe([row["id"], row["reply"]], text):
                yield row["id"], text

    def options(self):
        return [dict(source=n, text=text) for n, text in self.utterances()
                if len(text) <= 120 and not FORGET.search(text) and not GAME_LINE.search(text)][:10]

    def invitation(self, pin):
        if not pin:
            return None
        for n, text in self.utterances(pin["source"]):
            if (len(text) <= 120 and not FORGET.search(text) and not GAME_LINE.search(text)
                    and sha256(text.encode()).hexdigest() == pin["digest"]):
                return dict(source=n, text=text, place=pin["place"])
        return None

    def ideas(self):
        h = self.h
        rows = h.store._rows(f"""SELECT mem.id,mem.summary FROM memories mem
            LEFT JOIN memory_annotations a ON a.memory_id=mem.id
            WHERE mem.instance_no=? AND mem.scope='private' AND mem.subject_id='' AND mem.id>?
            AND mem.forgotten=0 AND mem.sealed=0 AND mem.merged_into=0 AND COALESCE(a.policy,'normal')='normal'
            AND EXISTS (SELECT 1 FROM memory_evidence e WHERE e.memory_id=mem.id AND e.role='user')
            AND NOT EXISTS (SELECT 1 FROM memory_evidence e LEFT JOIN messages m ON m.id=e.message_id
                WHERE e.memory_id=mem.id AND (m.id IS NULL OR e.role<>m.role OR NOT ({h.allowed('m')})))
            ORDER BY mem.id DESC LIMIT 64""", (h.instance, self.min_memory, *h.bounds))
        phrases = list(self.utterances())
        for row in rows:
            text = row["summary"]
            if not any(re.search(pattern, text) for _, pattern in HOBBIES):
                continue
            evidence = h.store._rows("""SELECT e.message_id,e.role,m.content FROM memory_evidence e JOIN messages m
                ON m.id=e.message_id WHERE e.memory_id=?""", (row["id"],))
            ids = [x["message_id"] for x in evidence]
            if not self.safe(ids, text):
                continue
            # A summary never turns the assistant's words into the partner's preference.
            for x in evidence:
                if x["role"] == "user" and self.safe(ids, x["content"]):
                    phrases.append((x["message_id"], x["content"][:400]))
        return themes(sorted(set(phrases), reverse=True))
