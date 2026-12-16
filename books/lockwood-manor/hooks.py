"""Lockwood Manor. Only the engine commits patches and authorizes media."""

import re
import unicodedata

from storybooks.engine.contracts import PatchSet, freeze
from storybooks.platform.ports import Error, check


# Seed and reduction receive no world descriptor. Keep these value tables
# synchronized with world.json (checked by the book contract tests).
ROOM = freeze({
    '1': '1_gate',
    '2': '2_servants_quarters',
    '3a': '3a_south_lawn',
    '3b': '3b_gardens',
    '4': '4_ballroom',
    '5': '5_kitchen',
    '6': '6_workshop',
    '7': '7_greenhouse',
    '8': '8_western_hall',
    '9': '9_well',
    '10': '10_theater',
    '11': '18_tomb',
    '12': '12_dining_room',
    '13': '11_hall_of_rooms',
    '14': '14_red_room',
    '15': '15_blue_room',
    '16': '16_yellow_room',
    '17': '17_library',
    '18': '13_private_chambers',
})

START = freeze({
    'cycle': 0,
    'hours': 0,
    'stay': 0,
    'acted': [],
    'moved': False,
    'worked': {},
    'events_due': 0,
    'visited': ['1_gate'],
    'last_event': '',
    'weather': 'mist',
    'time': 'day',
    'lamp': False,
    'chandelier': False,
    'dark': False,
    'light': 'day',
    'party': {},
    'known': {},
    'revealed': {},
    'owners': {},
    'sick': {},
    'impaired': {},
    'fatigue': {},
    'hallucinations': [],
    'bound': [],
    'theater': 0,
    'final_curtain': -1,
    'curse': True,
    'rot': 'covered',
    'ghost': '',
    'ghost_until': -1,
    'mirror_healed': False,
    'mirror_network': False,
    'milo': False,
    'ravens': False,
    'awards': {},
    'favor': False,
    'ending': '',
    'keys': {},
    'brittle': {},
    'spread': [],
    'permanent': False,
    'entities': {'marius': {'room': '6_workshop', 'zone': 'center', 'hidden': False}},
    'front': 'closed',
    'window': 0,
    'red': 'locked',
    'yellow': 'locked',
    'broom': 'sealed',
    'sheets': 'intact',
    'passage': 'hidden',
    'shard': 'bed',
    'rocks': 0,
    'soil': 'covered',
    'prism': 'idle',
    'shroud': 'covered',
    'vial.red.remaining': 3,
    'vial.red.identified': False,
    'vial.black.remaining': 1,
    'vial.black.identified': False,
    'vial.blue.remaining': 2,
    'vial.blue.identified': False,
    'vial.purple.remaining': 1,
    'vial.purple.identified': False,
})

OPENING = freeze(
    [{'type': 'narration', 'text': '马里乌斯携露西亚娜与女儿安娜回到祖宅后，不足一年便断了音讯。数十年后，下游传来怪病的消息。'},
     {'type': 'narration', 'text': '米洛女士托你们找回安娜的私人物品，打听她最后的行踪。白鸦则请求你们找到疗法，制止安息村的疫情。'},
     {'type': 'decision', 'text': '浓雾贴地，锈蚀的高门只留一道狭缝。门内小径向北延伸，西边另有一条岔路。你们先往哪里去？'}]
)

EXITS = freeze({
    '1_gate': {'3a_south_lawn': 'trail', '2_servants_quarters': 'fork'},
    '2_servants_quarters': {'1_gate': 'fork', '9_well': 'back_path'},
    '3a_south_lawn': {'1_gate': 'trail', '3b_gardens': 'front', '5_kitchen': 'window'},
    '3b_gardens': {'3a_south_lawn': 'front', '4_ballroom': 'foyer'},
    '4_ballroom': {'3b_gardens': 'foyer',
                   '5_kitchen': 'west_exit',
                   '8_western_hall': 'gallery',
                   '12_dining_room': 'grand'},
    '5_kitchen': {'3a_south_lawn': 'window', '4_ballroom': 'west_exit', '6_workshop': 'service'},
    '6_workshop': {'5_kitchen': 'service', '7_greenhouse': 'glass', '9_well': 'garden'},
    '7_greenhouse': {'6_workshop': 'glass', '8_western_hall': 'bend'},
    '8_western_hall': {'7_greenhouse': 'bend',
                       '4_ballroom': 'gallery',
                       '11_hall_of_rooms': 'narrow'},
    '9_well': {'2_servants_quarters': 'back_path',
               '6_workshop': 'garden',
               '10_theater': 'stage_path',
               '18_tomb': 'copse',
               '16_yellow_room': 'sheets'},
    '10_theater': {'9_well': 'stage_path'},
    '18_tomb': {'9_well': 'copse'},
    '12_dining_room': {'4_ballroom': 'grand', '11_hall_of_rooms': 'landing'},
    '11_hall_of_rooms': {'8_western_hall': 'narrow',
                         '12_dining_room': 'landing',
                         '15_blue_room': 'blue',
                         '14_red_room': 'red',
                         '16_yellow_room': 'yellow',
                         '17_library': 'books'},
    '14_red_room': {'11_hall_of_rooms': 'red'},
    '15_blue_room': {'11_hall_of_rooms': 'blue', '13_private_chambers': 'passage'},
    '16_yellow_room': {'9_well': 'sheets', '11_hall_of_rooms': 'yellow'},
    '17_library': {'11_hall_of_rooms': 'books', '13_private_chambers': 'suite'},
    '13_private_chambers': {'17_library': 'suite', '15_blue_room': 'passage'},
})

MASKS = freeze({
    '1_gate': {'s1': 'lock'},
    '2_servants_quarters': {'e2': 'ashes'},
    '4_ballroom': {'n2': 'vines', 's2': 'mosaic'},
    '5_kitchen': {'w1': 'heap'},
    '6_workshop': {'s2': 'journal'},
    '7_greenhouse': {'w2': 'shroud'},
    '8_western_hall': {'n2': 'blind'},
    '18_tomb': {'n2': 'soil'},
    '14_red_room': {'e1': 'privy', 'w2': 'figure'},
    '15_blue_room': {'n1': 'passage', 'e1': 'bed'},
    '16_yellow_room': {'w3': 'diary'},
    '17_library': {'n1': 'shelves'},
    '13_private_chambers': {'s1': 'passage', 's3': 'switch', 'w1': 'shard'},
})

SPIRITS = freeze(
    ['mora', 'isobel', 'ghost', 'mossling', 'infected']
)

SUBJECTS = freeze({
    'milo': ['米洛女士', 'Lady Milo'],
    'anna': ['安娜', 'Annafranax'],
    'marius': ['马里乌斯', 'Marius'],
    'luciana': ['露西亚娜', '卢西亚娜', 'Luciana'],
    'mora': ['莫拉', 'Mora', 'Cauchemora'],
    'isobel': ['伊泽贝尔', '伊索贝尔', 'Isobel'],
    'keeper': ['管家'],
    'jacob': ['雅各布', 'Jacob'],
    'lester': ['莱斯特', 'Lester'],
    'creeper': ['垂藤怪'],
    'mossling': ['苔灵'],
    'infected': ['染病苔灵'],
    'ghost': ['幽魂'],
    'erin': ['艾琳·维尔', '艾琳', '维尔', '草药师', 'erin'],
    'roland': ['罗兰·阿什', '罗兰', '阿什', '白鸦巡林人', 'roland'],
    'cecilia': ['塞西莉亚·莫尔', '塞西莉亚', '莫尔', '家谱学者', 'cecilia'],
    'thomas': ['托马斯·芬奇', '托马斯', '芬奇', '剧场机械师', 'thomas'],
})

PATTERNS = freeze({
    'victim.name': '伊泽贝尔|伊索贝尔|Isobel|项链主人的姓名',
    'victim.identity': '半女巫|被害女仆|白鸦女仆|half.witch',
    'marius.form': '(?:马里乌斯|父亲|Marius).{0,10}(?:蔓生怪|变成怪物|shambling mound)|蔓生怪.{0,8}马里乌斯',
    'luciana.fate': '(?:露西亚娜|卢西亚娜|Luciana|母亲).{0,10}(?:遗体|尸|死亡|身亡|自尽|自杀|割腕|死因)',
    'anna.full_name': 'Annafranax|安娜的完整姓名|安娜弗拉纳克斯',
    'anna.escape': ('(?:安娜|Anna).{0,16}(?:遗忘药剂|虚空灵液|逃入森林|逃进森林|逃往树林|遁入森林|Void Ichor|fled into the '
                    'Wood|逃往森林|喝下黑|逃进树林|逃入林)'),
    'mora.identity': '莫拉|\\bMora\\b|梦魇精灵|守护安娜的精灵|Cauchemora',
    'passage.blue_private': '镜后密道|通往私人寝室的暗门|镜后通道|蓝房.{0,8}(?:密道|暗门)',
    'mirror.network': '监视网络|窥视其他房间|监视其他房间|镜面网络|scrying mirror',
    'curse.source': '诅咒源头|诅咒的源头|尸体污染|诅咒了.{0,6}家族',
    'curse.rite': '墓前.{0,8}(?:呼唤|喊|名字|姓名)|(?:念出|呼唤).{0,10}(?:解咒|解除诅咒)',
    'vial.red.identified': ('(?:红(?:色|瓶|液|药|糖浆)|red\\b).{0,16}(?:钥匙糖浆|钥匙|开锁|Key '
                            'Syrup)|(?:钥匙糖浆|钥匙|开锁|Key Syrup).{0,16}(?:红(?:色|瓶|液|药|糖浆)|red\\b)'),
    'vial.black.identified': ('(?:黑(?:色|瓶|液|药|糖浆)|black\\b).{0,16}(?:虚空灵液|遗忘|忘记|Void '
                              'Ichor)|(?:虚空灵液|遗忘|忘记|Void Ichor).{0,16}(?:黑(?:色|瓶|液|药|糖浆)|black\\b)'),
    'vial.blue.identified': ('(?:蓝(?:色|瓶|液|药|糖浆)|blue\\b).{0,16}(?:脆刃|强化锋刃|Brittle '
                             'Blade)|(?:脆刃|强化锋刃|Brittle Blade).{0,16}(?:蓝(?:色|瓶|液|药|糖浆)|blue\\b)'),
    'vial.purple.identified': ('(?:紫(?:色|瓶|液|药|糖浆)|purple\\b).{0,16}(?:繁花之死|杀死植物|Flowering '
                               'Death)|(?:繁花之死|杀死植物|Flowering '
                               'Death).{0,16}(?:紫(?:色|瓶|液|药|糖浆)|purple\\b)'),
})

COLORS = ("red", "black", "blue", "purple")
DAYLIGHT = frozenset(ROOM[n] for n in ("1", "2", "3a", "7", "9", "10", "11", "16"))
LIGHT = freeze(dict(day="日光", dark="黑暗", lamp="提灯", chandelier="吊灯", candle="微光"))
LOCATIONS = freeze({
    "cut": ("3a",), "front": ("3a", "3b"), "well": ("9",), "collect": ("6",),
    "read": ("6",), "rot": ("7",), "broom": ("13",), "offer": ("14",),
    "mirror": ("15",), "switch": ("18",), "shard": ("18",), "heal": ("18",),
    "stones": ("11",), "dig": ("11",), "rite": ("11",), "diary": ("16",),
    "theater": ("10",), "disrupt": ("10",), "necklace": ("2",),
    "sheets": ("9", "16"), "force": ("13",), "key": ("13",),
})


def mutable(value):
    if isinstance(value, dict):
        return {k: mutable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return list(map(mutable, value))
    return value


def illumination(f, scene):
    if f["dark"]:
        return "dark"
    if scene == ROOM["12"] and f["chandelier"]:
        return "chandelier"
    if f["lamp"]:
        return "lamp"
    if f["rot"] == "glowing":
        return "candle"
    return "day" if f["time"] != "night" and scene in DAYLIGHT else "dark"


def illness(f, seat):
    if seat in f["sick"]:
        age = f["hours"] - f["sick"][seat]
        return "窒息死亡" if age >= 720 else "咳出蓝苔" if age >= 24 else "苔病感染"


def selection(text):
    return text.split(",") if text else []


def append_unique(mapping, key, value):
    values = mapping.setdefault(key, [])
    if value not in values:
        values.append(value)


class Turn:
    """Local scratch values for one beat, discarded after preview or release."""

    def __init__(self, snapshot, event):
        self.f = mutable(snapshot)
        self.patch = mutable(event)
        self.scene = self.f.pop("@scene")
        self.party = self.f["party"]
        self.f.update(self.patch.pop("facts", {}))
        for seat, changes in event.get("sheets", {}).items():
            self.party[seat]["hp"] += changes.get("hp", 0)
        for move in event.get("inventory", ()):
            if move["item"] == "shears":
                check(move["instance"] == "shears")
                self.party[move["seat"]]["shears"] += move["delta"]
                self.party[move["seat"]]["placed"] = move.get("position") is not None
        if "scene" in event:
            self.move(event["scene"])
        # Knowledge is also indexed here because the reducer receives facts
        # alone. Projection still consults engine grants at the reader's cursor.
        for audience, keys in event.get("knowledge", {}).items():
            for key in keys:
                self.learn(audience, key)
        for audience, keys in event.get("revokeKnowledge", {}).items():
            for seat in self.readers(audience):
                self.f["known"][seat] = [k for k in self.f["known"][seat] if k not in keys]
        for audience, subjects in self.patch.pop("forget", {}).items():
            for subject in subjects:
                self.forget(subject, audience)

    def readers(self, audience):
        check(audience == "*" or audience in self.party)
        return self.party if audience == "*" else (audience,)

    def learn(self, audience, *keys):
        for key in keys:
            append_unique(self.patch.setdefault("knowledge", {}), audience, key)
            for seat in self.readers(audience):
                append_unique(self.f["known"], seat, key)
            if key.startswith("vial.") and key.endswith(".identified"):
                check(key in START)
                self.f[key] = True

    def forget(self, subject, audience="*"):
        check(subject in SUBJECTS)
        for seat in self.readers(audience):
            person = self.party[seat]
            if person["subject"] == subject or person["subject"] in SPIRITS or subject in SPIRITS:
                continue
            append_unique(self.patch.setdefault("forget", {}), seat, subject)

    def give(self, seat, item, amount=1):
        self.patch.setdefault("inventory", []).append(
            dict(seat=seat, instance=item, item=item, delta=amount)
        )
        if amount > 0:
            self.learn(seat, "item." + item)
            self.unlock(seat, "item_" + item)

    def unlock(self, seat, asset):
        append_unique(self.patch.setdefault("unlocks", {}), seat, asset)

    def reveal(self, *groups):
        edits = self.patch.setdefault("masks", {}).setdefault("*", {})
        edits.update(dict.fromkeys(groups, "cleared"))

    def move(self, dst, rush=False):
        f = self.f
        if dst == self.scene:
            return
        route = EXITS[self.scene].get(dst)
        check(route and route != "sheets" and not f["bound"] and (rush or not f["moved"]))
        check(f.get(route) not in ("locked", "closed", "hidden"))
        check(route != "window" or f["window"] == 2)
        if dst not in f["visited"]:
            f["visited"].append(dst)
            f["events_due"] += 1
        if f["ghost"] == self.scene:
            f["ghost"] = ""
        f.update(stay=0, moved=True, hallucinations=[])
        self.scene = self.patch["scene"] = dst

    def hours(self, amount):
        check(type(amount) is int and amount > 0)
        f = self.f
        f["hours"] += amount
        f["impaired"] = {s: t for s, t in f["impaired"].items() if t > f["hours"]}

    def release(self):
        self.f.update(bound=[], theater=0, prism="idle" if self.f["curse"] else "ordinary")

    def tick(self, active):
        f = self.f
        check(active <= set(f["acted"]))
        f.update(cycle=f["cycle"] + 1, acted=[], stay=f["stay"] + 1, moved=False)
        if f["stay"] > 1:
            f["events_due"] += 1
            if self.scene == ROOM["7"]:
                f["hallucinations"] = sorted(active)
        if f["ghost"] and f["cycle"] >= f["ghost_until"]:
            f["ghost"] = ""
        if f["bound"]:
            f["theater"] += 1
            if f["theater"] == 3:
                for seat in f["bound"]:
                    self.learn(seat, "shadow.play")
                f["final_curtain"] = f["cycle"]
                self.release()

    def step(self, op, args):
        f = self.f
        active = set(selection(args["active"])) if "active" in args else set(self.party)
        check(active and active <= self.party.keys())
        if op == "step":
            seat = args["seat"]
            action = args.get("action", "act")
            check(seat in active and seat not in f["acted"])
            check(action == "pass" or (seat not in f["bound"] and illness(f, seat) != "窒息死亡"))
            self.action(seat, action, args, active)
            f["acted"].append(seat)
        passes = selection(args.get("passes"))
        check(len(set(passes)) == len(passes) and set(passes) <= active - set(f["acted"]))
        f["acted"].extend(passes)
        if op == "tick" or active <= set(f["acted"]):
            self.tick(active)
        if op == "tick" and "hours" in args:
            self.hours(args["hours"])

    def action(self, seat, action, a, active):
        f, room = self.f, self.scene
        if action in LOCATIONS:
            check(room in (ROOM[k] for k in LOCATIONS[action]))
        if action in ("act", "pass", "move"):
            return
        if action == "rush":
            path = selection(a["path"])
            check(1 <= len(path) <= 3 and not f["moved"])
            for dst in path:
                self.move(dst, rush=True)
            f["events_due"] += 1
        elif action in ("cut", "stones"):
            key, limit = ("window", 2) if action == "cut" else ("rocks", 3)
            check(f[key] < limit and f["worked"].get(key) != f["cycle"])
            if action == "cut":
                check(self.party[seat]["shears"] > 0 and not self.party[seat]["placed"])
            f[key] += 1
            f["worked"][key] = f["cycle"]
            if f["rocks"] == 3 and key == "rocks":
                f["soil"] = "exposed"
                self.reveal("soil")
        elif action == "front":
            f["front"] = "open" if a.get("open", True) else "closed"
        elif action in ("key", "force"):
            lock = a["lock"]
            check(lock in ("red", "yellow") and f[lock] == "locked")
            if action == "key":
                check(f["keys"].pop(seat, None) == lock)
                self.give(seat, "single_key", -1)
            else:
                f["events_due"] += 1
            f[lock] = "open"
        elif action == "sheets":
            check(f["sheets"] == "intact")
            f["sheets"] = "broken"
        elif action == "broom":
            check(f["broom"] == "sealed")
            f["broom"] = "removed"
        elif action == "offer":
            check(a["gift"] in ("hay", "food", "kindness", "beer", "whistle"))
            self.learn(seat, "mora.identity", "mora.testimony", "victim.name", "victim.identity",
                       "curse.source", "curse.rite", "anna.escape", "anna.full_name",
                       "luciana.fate", "marius.form")
        elif action in ("mirror", "switch"):
            if action == "mirror" and f["passage"] != "open":
                f["events_due"] += 1
            f["passage"] = "open"
            self.learn(seat, "passage.blue_private")
        elif action == "shard":
            check(f["shard"] == "bed")
            f["shard"] = seat
            self.reveal("shard")
            self.give(seat, "shard")
        elif action == "heal":
            self.heal(seat)
        elif action == "collect":
            for color in COLORS:
                check(color not in f["owners"])
                f["owners"][color] = seat
                self.give(seat, "vial_" + color, f[f"vial.{color}.remaining"])
        elif action == "read":
            self.reveal("journal")
            self.learn(seat, "research", "appendix", "cure")
            self.unlock(seat, "card_research")
            self.unlock(seat, "card_appendix")
        elif action == "use":
            self.use(seat, a["color"], a.get("lock"))
        elif action == "water":
            f["spread"] = []
        elif action == "well":
            check(1 <= a["hours"] <= 4)
            self.infect(seat)
            f["impaired"][seat] = f["hours"] + a["hours"]
            self.learn(seat, "well.vision")
        elif action == "rot":
            check(f["rot"] == "covered")
            f.update(rot="glowing", shroud="removed")
            self.reveal("shroud")
            self.learn(seat, "rot")
            self.give(seat, "rot")
        elif action == "sun":
            check(f["rot"] == "glowing" and f["time"] == "day" and not f["dark"])
            f["rot"] = "dead"
        elif action == "theater":
            check(illumination(f, room) != "dark" and f["curse"] and not f["bound"])
            seats = selection(a.get("seats", seat))
            check(seats and set(seats) <= active)
            f.update(bound=seats, prism="beam")
        elif action == "disrupt":
            check(a["method"] in ("block", "lantern", "dark"))
            if a["method"] == "dark":
                f["dark"] = True
            self.release()
        elif action == "dig":
            check(f["soil"] == "exposed")
            f["soil"] = "grave"
            self.learn(seat, "grave")
        elif action == "rite":
            check(f["curse"] and f["soil"] == "grave" and "victim.name" in f["known"][seat])
            check(a["name"] in ("伊泽贝尔", "Isobel"))
            f.update(curse=False, ghost="", sick={
                s: t for s, t in f["sick"].items() if f["hours"] - t >= 720
            })
            self.release()
            self.learn(seat, "curse.rite")
        elif action in ("diary", "necklace"):
            check(action not in f["owners"])
            f["owners"][action] = seat
            self.give(seat, action)
            if action == "diary":
                self.reveal("diary")
                self.learn(seat, "anna.full_name")
                self.unlock(seat, "card_child")
            else:
                self.reveal("ashes")
                self.learn(seat, "victim.name")
                self.unlock(seat, "card_ruby")
        elif action == "search":
            target = a["target"]
            if target == "model" and room == ROOM["16"]:
                self.learn(seat, "passage.blue_private")
                self.unlock(seat, "card_model")
            elif target == "desk" and room == ROOM["17"]:
                self.learn(seat, "staff")
                self.unlock(seat, "card_staff")
            else:
                check(target in MASKS.get(room, {}).values())
                self.reveal(target)
        elif action == "rest":
            check(a["safe"] and illumination(f, room) != "dark" and seat not in f["impaired"])
            person = self.party[seat]
            delta = person["max_hp"] - person["hp"]
            changes = self.patch.setdefault("sheets", {}).setdefault(seat, {})
            changes["hp"] = changes.get("hp", 0) + delta
            person["hp"] += delta
        else:
            raise Error(422, "invalid")

    def heal(self, seat):
        check(self.scene == ROOM["18"] and self.f["shard"] == seat)
        self.f.update(shard="set", mirror_healed=True, mirror_network=True)
        self.give(seat, "shard", -1)
        self.learn(seat, "mirror.network")

    def use(self, seat, color, lock=None):
        f = self.f
        remaining = f"vial.{color}.remaining"
        check(color in COLORS and f["owners"].get(color) == seat and f[remaining] > 0)
        if color == "red":
            check(lock in ("red", "yellow") and self.scene == ROOM["13"])
            check(f[lock] == "locked" and seat not in f["keys"])
            f["keys"][seat] = lock
            self.give(seat, "single_key")
        elif color == "black":
            self.forget(self.party[seat]["subject"])
        elif color == "blue":
            check(f["brittle"].get(seat) != "ready")
            f["brittle"][seat] = "ready"
        else:
            f["spread"] = [self.scene]
            self.destroy()
        f[remaining] -= 1
        self.give(seat, "vial_" + color, -1)
        self.learn(seat, f"vial.{color}.identified")

    def destroy(self):
        f = self.f
        if f["entities"].get("marius", {}).get("room") in f["spread"]:
            f["entities"].pop("marius")
            f["permanent"] = True
        if ROOM["7"] in f["spread"] and f["rot"] == "covered":
            f["rot"] = "dead"

    def infect(self, seat):
        if self.f["curse"]:
            self.f["sick"].setdefault(seat, self.f["hours"])

    def cure(self, seat, a):
        f, patient = self.f, a["patient"]
        check(patient in f["sick"] and f["hours"] - f["sick"][patient] < 720)
        check("cure" in f["known"][seat] and a["healthy_relative"] is True)
        check("qualified_herbalist" in self.party[seat]["tags"] or a.get("outside_herbalist") is True)
        del f["sick"][patient]

    def deliver(self, seat, a):
        f, hook = self.f, a["hook"]
        check(hook in ("milo", "ravens") and not f[hook])
        if hook == "milo":
            check("diary" in f["owners"] and "anna.escape" in f["known"][seat])
            f["awards"][hook] = 100 * len(self.party)
        else:
            check(not f["curse"] or ("cure" in f["known"][seat] and a.get("outbreak_stopped") is True))
            f["awards"][hook] = 500
            f["favor"] = True
        f[hook] = True


    def entity(self, who, room, zone="center", hidden=False):
        check(who in ("marius", "creeper", "infected", "mossling", "mora") and room in EXITS)
        check(who != "marius" or (room != ROOM["16"] and not self.f["permanent"]))
        check(who != "mora" or self.f["broom"] == "removed")
        check(zone in (("west", "east", "corner") if room == ROOM["8"] else ("center",)))
        self.f["entities"][who] = dict(room=room, zone=zone, hidden=hidden)
        self.destroy()

    def incident(self, a):
        f, roll = self.f, a["roll"]
        check(1 <= roll <= 6 and f["events_due"] > 0)
        f["events_due"] -= 1
        if roll == 1 and self.scene == ROOM["1"]:
            roll = 6
        if roll <= 3:
            check(1 <= a["detail"] <= 4)
        if roll == 1:
            who = ("marius", "mossling", "infected", "ghost")[a["detail"] - 1]
            if who == "ghost":
                check(f["curse"])
                f.update(ghost=self.scene, ghost_until=f["cycle"] + 1)
            elif who == "marius" and (f["permanent"] or self.scene == ROOM["16"]):
                roll = 6
            else:
                if who != "marius":
                    check(2 <= a["reaction"] <= 12)
                self.entity(who, self.scene, "west" if self.scene == ROOM["8"] else "center")
        elif roll == 4 or (roll == 3 and a["detail"] == 2):
            f["lamp"] = False
        elif roll == 5:
            for seat in self.party:
                f["fatigue"][seat] = f["fatigue"].get(seat, 0) + 1
        f["last_event"] = ("encounter", "sign", "environment", "loss", "exhaustion", "quiet")[roll - 1]

    def apply(self, extension):
        f = self.f
        capability, op, a = extension["id"], extension["op"], extension["args"]
        seat = a.get("seat")
        if seat is not None:
            check(seat in self.party)
        if capability == "commissions" and op == "deliver":
            self.deliver(seat, a)
        elif capability == "reflection" and op == "heal":
            self.heal(seat)
        elif capability == "recognition" and op == "drink":
            self.use(seat, "black")
        elif capability == "recognition" and op == "forget":
            self.forget(a["subject"], a.get("reader", "*"))
        elif capability != "expedition":
            raise Error(422, "invalid")
        elif op in ("step", "tick"):
            self.step(op, a)
        elif op == "hours":
            self.hours(a["value"])
        elif op == "light":
            check(a and a.keys() <= {"lamp", "dark", "weather", "time", "chandelier"})
            check("chandelier" not in a or self.scene == ROOM["12"])
            check(a.get("weather", f["weather"]) in ("mist", "rain", "clear"))
            check(a.get("time", f["time"]) in ("day", "night", "dawn"))
            f.update(a)
            if f["bound"] and illumination(f, self.scene) == "dark":
                self.release()
        elif op == "moss":
            check(1 <= a.get("roll", 1) <= 6)
            if a.get("roll", 1) <= 4:
                self.infect(seat)
        elif op == "cure":
            self.cure(seat, a)
        elif op == "entity":
            self.entity(**a)
        elif op == "event":
            self.incident(a)
        elif op == "burn":
            dst = a["room"]
            check(dst not in f["spread"] and any(dst in EXITS[src] for src in f["spread"]))
            if dst == ROOM["9"]:
                f["spread"] = []
            else:
                f["spread"].append(dst)
                self.destroy()
        else:
            raise Error(422, "invalid")

    def finish(self, snapshot):
        f = self.f
        # A passage opened from either side stays open on arrival at the other.
        if f["passage"] == "open" and self.scene in (ROOM["15"], ROOM["18"]):
            self.reveal("passage")
            if self.scene == ROOM["18"]:
                self.reveal("switch")
        groups = MASKS.get(self.scene, {})
        edits = self.patch.get("masks", {})
        for audience in sorted(edits):
            for seat in self.readers(audience):
                revealed = f["revealed"].setdefault(seat, {}).setdefault(self.scene, [])
                for key, state in edits[audience].items():
                    group = groups.get(key, key)
                    if group in revealed:
                        revealed.remove(group)
                    if state == "cleared":
                        revealed.append(group)
        f["light"] = illumination(f, self.scene)
        self.patch["facts"] = {k: v for k, v in f.items() if freeze(v) != snapshot[k]}
        return PatchSet(freeze(self.patch))


# Source camera codes refer to the original plates, independently of v2 room IDs.
OPEN_LAYERS = freeze({
    "front": {"3aN": "front", "3bS": "inside", "4S": "foyer", "8S": "gallery"},
    "red": {"13E": "red", "14W": "red_in"},
    "yellow": {"13W": "yellow", "16E": "yellow_in"},
    "passage": {"15N": "mirror", "18S": "shelf"},
})
WINDOW = freeze({"3aN": ("cut", "clear"), "5S": ("cut_in", "clear_in"),
                 "5T": ("top_half", "top_clear")})
REVEALS = freeze({"lock": "lock", "ashes": "gem", "bed": "bed", "privy": "glint",
                  "diary": "book", "shard": "shard", "vines": "vines"})
SIZES = freeze(dict(mound=69, creeper=52, mossling=27, infected=24, ghost=66, spirit=38))


def layers(f, view, cleared):
    if f["front"] == "open" and view in OPEN_LAYERS["front"]:
        yield OPEN_LAYERS["front"][view]
    if view in WINDOW and f["window"]:
        yield WINDOW[view][f["window"] - 1]
    rope = {"7E": "rope7", "9E": "rope9", "16W": "rope16"}.get(view)
    if rope and f["sheets"] == "broken":
        yield rope
    if view == "6E" and "red" in f["owners"]:
        yield "rack"
    if view == "7W" and f["shroud"] == "removed":
        yield "green"
    if not f["dark"] and (f["prism"] == "beam" or f["final_curtain"] == f["cycle"]):
        if view == "10E":
            yield "beam"
        if view == "10W":
            yield "stage"
            yield "act" + str(max(1, f["theater"]) if f["prism"] == "beam" else 3)
    if view == "11N" and f["rocks"]:
        yield "pit" if f["soil"] == "grave" else ("rocks1", "rocks2", "soil")[f["rocks"] - 1]
    for key in ("red", "yellow"):
        if f[key] == "open" and view in OPEN_LAYERS[key]:
            yield OPEN_LAYERS[key][view]
    if view == "13E" and f["broom"] == "sealed":
        yield "broom"
    if f["passage"] == "open" and view in OPEN_LAYERS["passage"]:
        yield OPEN_LAYERS["passage"][view]
    if view == "18S" and f["mirror_healed"]:
        yield "live"
    for group, layer in REVEALS.items():
        if group not in cleared or (group == "shard" and f["shard"] != "bed"):
            continue
        if {"ashes": "necklace", "diary": "diary"}.get(group) not in f["owners"]:
            yield layer


def occupants(f, room, default, direction, angle, cleared):
    for who, entity in f["entities"].items():
        if entity["room"] != room or entity["hidden"]:
            continue
        zone = entity["zone"]
        if room == ROOM["8"]:
            if angle and angle != "from_" + zone:
                continue
            if not angle and direction != {"corner": "north"}.get(zone, zone):
                continue
        elif not angle and direction != ("north" if who == "creeper" else default):
            continue
        if who == "creeper" and room == ROOM["4"] and (angle or "vines" not in cleared):
            continue
        yield who, zone
    if f["ghost"] == room and (direction == "north" if not angle else room != ROOM["8"]):
        yield "ghost", "center"


def compose(ctx, room, direction, angle=None):
    scene = ctx["world"]["scenes"][room]
    f = ctx["facts"]
    view = scene["sourceId"].split("_")[0] + direction[:1].upper()
    cleared = set()
    if not angle:
        visible = f["revealed"].get(ctx["seat"], {}).get(room, ())
        cleared = {m["group"] for m in scene["views"][direction]["masks"] if m["group"] in visible}
    sprites, entities = [], []
    for who, zone in occupants(f, room, scene["default"], direction, angle, cleared):
        kind = {"marius": "mound", "mora": "spirit"}.get(who, who)
        asset = "sprite_" + kind
        if ctx["assets"][asset].get("subject") in ctx["restricted"]:
            continue
        if who == "creeper":
            cleared.discard("vines")
        size = SIZES[kind]
        top = angle == "top_down"
        sprites.append(dict(asset=asset, size=min(42, size) if top else size,
                            x=(50, 28, 72, 39, 61, 80)[len(sprites) % 6],
                            y=64 if top else size if who == "creeper" else 89))
        entities.append(dict(name="朦胧的身影" if who == "ghost" else "移动的轮廓", zone=zone))
    background = [dict(asset="layer_" + name, crop=[0, 0, 100, 100])
                  for name in layers(f, view, cleared)]
    return background + sprites, entities


ANGLES = freeze(dict(normal="正面", top_down="俯视", from_west="从西端看", from_east="从东端看"))


def mirror_available(ctx):
    # The engine checks membership and the live receipt before offering a slot.
    return (ctx["phase"] == "reading" and ctx["scene"] == ROOM["18"]
            and ctx.get("active", True) and ctx.get("atFrontier", True)
            and ctx["facts"]["mirror_healed"] and ctx["facts"]["mirror_network"]
            and "mirror.network" in ctx["knowledge"])


def mirror_options(ctx):
    world = ctx["world"]
    return [
        dict(id=room, angle=angle, group=world["scenes"][room]["label"],
             label=world["scenes"][room]["label"] + " · " + ANGLES[angle])
        for room, angles in world["mirrors"].items() for angle in angles
    ]


def reflection(ctx, room, angle):
    world = ctx["world"]
    aid = world["mirrors"].get(room, {}).get(angle)
    check(aid and mirror_available(ctx), 404, "not_found")
    scene = world["scenes"][room]
    direction = next((k for k, v in scene["views"].items() if v["asset"] == aid),
                     "top" if angle == "top_down" else "")
    patches, entities = compose(ctx, room, direction, angle)
    title = scene["label"]
    caption = {"top_down": "从天花板俯视厨房。",
               "from_west": "只能看到西段，转角被挡住了。",
               "from_east": "只能看到东段，转角被挡住了。"}.get(angle, scene["intro"])
    if room == ROOM["12"] and ctx["facts"]["chandelier"] and not ctx["facts"]["dark"]:
        caption = "吊灯亮着，照出整张长桌。"
    return dict(title=title, caption=caption, entities=entities,
                frame=dict(asset=aid, alt=title + " · " + ANGLES[angle], layers=patches))


def references_allowed(fragment, known, restricted):
    if isinstance(fragment, dict):
        if fragment.get("subject") in restricted:
            return False
        if "requires" in fragment and fragment["requires"] not in known:
            return False
        for ref in fragment.get("refs", ()):
            if ref in restricted or (ref not in SUBJECTS and ref not in known):
                return False
        return all(references_allowed(v, known, restricted) for v in fragment.values())
    if isinstance(fragment, (list, tuple)):
        return all(references_allowed(v, known, restricted) for v in fragment)
    return True


def texts(fragment):
    if isinstance(fragment, str):
        yield fragment
    elif isinstance(fragment, dict):
        for value in fragment.values():
            yield from texts(value)
    elif isinstance(fragment, (list, tuple)):
        for value in fragment:
            yield from texts(value)


RULES = tuple((key, re.compile(pattern, re.I | re.S)) for key, pattern in PATTERNS.items())
EFFECTS = freeze({
    "red": ("钥匙糖浆", "key syrup"), "black": ("虚空灵液", "void ichor"),
    "blue": ("脆刃液", "brittle blade"), "purple": ("繁花之死", "flowering death"),
})


class BookHooks:
    def bind(self, cast, archetypes, choices):
        for bundle in cast:
            template = archetypes[bundle.binding["subject"]]
            check(template["binding"] == bundle.binding and template["sheet"] == bundle.sheet)
        return cast

    def seed(self, bundles, draws):
        f = mutable(START)
        inventory, unlocks = [], {}
        for bundle in bundles:
            seat, binding = bundle.seat_id, bundle.binding
            f["party"][seat] = dict(
                subject=binding["subject"], tags=list(binding["tags"]),
                hp=bundle.sheet["hp"], max_hp=bundle.sheet["max_hp"],
                shears=bundle.inventory_instances.count("shears"), placed=False,
            )
            f["known"][seat] = list(binding["knowledge"])
            unlocks[seat] = list(binding["assets"])
            inventory.extend(dict(seat=seat, item=k, instance=k, delta=1)
                             for k in bundle.inventory_instances)
        return dict(scene=ROOM["1"], facts=f, inventory=inventory, knowledge=f["known"],
                    unlocks=unlocks), OPENING

    def validate(self, snapshot, effect):
        if not snapshot:
            return () if effect.get("scene") == ROOM["1"] else ("start",)
        # Only narrative closure is a free-form fact. State transitions go
        # through typed operations, including during preparation of a tail.
        if set(effect.get("facts", {})) - {"ending"}:
            return ("facts",)
        for ext in effect.get("extensions", ()):
            if (not isinstance(ext, dict) or set(ext) != {"id", "op", "v", "args"}
                    or ext["v"] != 1 or not isinstance(ext["args"], dict)):
                return ("extensions",)
        # Inspection art must never become an unconditional journal unlock.
        for keys in effect.get("unlocks", {}).values():
            if any(k.startswith(("inspection_", "view_", "sprite_", "layer_")) for k in keys):
                return ("media",)
        return ()

    def reduce(self, snapshot, event, rolls):
        check(not self.validate(snapshot, event))
        if not snapshot:
            return PatchSet(event)
        try:
            turn = Turn(snapshot, event)
            for extension in event.get("extensions", ()):
                turn.apply(extension)
            return turn.finish(snapshot)
        except (KeyError, TypeError, AttributeError, IndexError, ValueError):
            raise Error(422, "invalid") from None

    def permits(self, fragment, known, restricted):
        # Structured refs and aliases in world.json are checked by projection
        # as well. Match split phrases and normalized internal effect names.
        if not references_allowed(fragment, known, restricted):
            return False
        text = unicodedata.normalize("NFKC", " ".join(texts(fragment))).casefold()
        text = re.sub(r"[_\s-]+", " ", text)
        compact = text.replace(" ", "")
        for subject in restricted:
            if any(alias.casefold().replace(" ", "") in compact for alias in SUBJECTS[subject]):
                return False
        for key, rule in RULES:
            if key not in known and (rule.search(text) or rule.search(compact)):
                return False
        for color, effects in EFFECTS.items():
            if "appendix" not in known and f"vial.{color}.identified" not in known:
                if any(name.replace(" ", "") in compact for name in effects):
                    return False
        return not any(s in compact for s in ("正式结局", "结局结算", "全流程实测", "跑团实测"))

    def project_view(self, ctx, scene, direction):
        patches, _ = compose(ctx, scene, direction)
        aid = ctx["world"]["scenes"][scene]["views"][direction]["asset"]
        return dict(layers=patches, alt=ctx["assets"][aid]["alt"] + " · " + LIGHT[ctx["facts"]["light"]])

    def offer(self, ctx, spec):
        if ctx["phase"] != "reading" or not ctx.get("active", True) or not ctx.get("atFrontier", True):
            return ()
        f, seat = ctx["facts"], ctx["seat"]
        if spec.id == "expedition":
            light = LIGHT[f["light"]]
            badges = [label for key, label in (("acted", "已行动"), ("impaired", "匮乏"),
                                              ("hallucinations", "幻觉惊恐"), ("bound", "光束束缚"),
                                              ("fatigue", "疲劳")) if seat in f[key]]
            stage = illness(f, seat)
            if stage:
                badges.append(stage)
            return [
                dict(slot="stage-top-bar", component="status", label="探索", badges=badges,
                     text=f"探索 第{f['cycle'] + 1}轮 · {light}"),
                dict(slot="ambient-chrome", component="lighting", label=light, tone=f["light"],
                     meta=dict(weather=f["weather"], time=f["time"])),
            ]
        if spec.id == "commissions":
            items = []
            for key, title, reward in (("milo", "米洛女士的委托", "每人一百金币"),
                                       ("ravens", "白鸦的请求", "五百金币与一次人情")):
                if f[key]:
                    status = "已交付 · " + reward
                elif key == "milo":
                    status = "已找到私物" if "diary" in f["owners"] else "寻找安娜的私物"
                    status += " · 已查明行踪" if "anna.escape" in ctx["knowledge"] else " · 打听行踪"
                else:
                    status = "疫情已止" if not f["curse"] else (
                        "已找到疗法 · 制止疫情" if "cure" in ctx["knowledge"] else "寻找疗法，制止疫情"
                    )
                items.append(dict(label=title, text=status))
            return [dict(slot="drawer-tab", component="list", label="委托", items=items)]
        if spec.id == "reflection" and mirror_available(ctx):
            return [dict(slot="viewport-action", component="button", label="窥镜"),
                    dict(slot="inspector-modal", component="plate-picker", label="窥镜",
                         options=mirror_options(ctx))]
        if spec.id == "recognition" and ctx["restricted"]:
            return [dict(slot="entry-transform", component="notice", label="记忆",
                         text="有些往事变得模糊了。")]
        return ()

    def read(self, ctx, spec, data):
        check(spec.id == "reflection" and mirror_available(ctx), 404, "not_found")
        room, angle = data.get("target"), data.get("angle")
        result = reflection(ctx, room, angle)
        result["angles"] = [o for o in mirror_options(ctx) if o["id"] == room]
        return result

    def media_allowed(self, ctx, aid):
        if not mirror_available(ctx):
            return False
        for room, angles in ctx["world"]["mirrors"].items():
            for angle, plate in angles.items():
                if aid == plate:
                    return True
                if aid.startswith(("sprite_", "layer_")):
                    frame = reflection(ctx, room, angle)["frame"]
                    if any(layer["asset"] == aid for layer in frame["layers"]):
                        return True
        return False


HOOKS = BookHooks()

