#!/usr/bin/env python3
"""Build words.js from the vocabulary markdown, with simple grade-9 examples."""

import json
import re
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VOCAB = ROOT.parent / "上海市高考英语考纲词汇（2024年版，不含初中词汇）.md"
IPA_FILE = Path("/tmp/en_US_ipa.txt")
OUT = ROOT / "words.js"

POS = r"abbr|adj|adv|art|aux|conj|det|int|modal|neg|num|pl|prep|pron|vi|vt|n|v"
HEAD = re.compile(
    rf"^- (.+?) ((?:(?:{POS})\.)(?:\s*&\s*(?:{POS})\.)*.*)$",
    re.I,
)
SENSE = re.compile(
    rf"(?:^|(?<=\s))((?:(?:{POS})\.)(?:\s*&\s*(?:{POS})\.)*)\s+",
    re.I,
)

# Short sentences a Shanghai grade-9 student can read. Chinese follows the sentence.
OVERRIDES = {
    "aboard": ("We climbed aboard the school bus.", "我们上了校车。"),
    "alongside": ("Tom sat alongside Lucy.", "汤姆坐在露西旁边。"),
    "amid": ("The cat sat amid the books.", "猫坐在那些书中间。"),
    "amongst": ("She sat amongst her friends.", "她坐在朋友们中间。"),
    "aside": ("Please put the bag aside.", "请把包放到一边。"),
    "beneath": ("The cat is beneath the desk.", "猫在书桌下面。"),
    "beyond": ("The shop is beyond the school.", "商店在学校那边。"),
    "considering": ("Considering the rain, we stayed at home.", "考虑到下雨，我们待在家里。"),
    "despite": ("We went out despite the rain.", "尽管下雨，我们还是出门了。"),
    "goodbye": ("We said goodbye to our teacher.", "我们跟老师说了再见。"),
    "goodby": ("We said goodby to our friends.", "我们跟朋友说了再见。"),
    "granted": ("Granted, the test was hard.", "诚然，这次测验很难。"),
    "instantly": ("He answered instantly.", "他马上就回答了。"),
    "oneself": ("One should trust oneself.", "一个人应该相信自己。"),
    "regarding": ("I have a question regarding the homework.", "关于作业，我有一个问题。"),
    "thus": ("It was late, thus we went home.", "天晚了，因此我们回家了。"),
    "towards": ("She walked towards the classroom.", "她朝教室走去。"),
    "unlike": ("Unlike Tom, Lucy likes math.", "和汤姆不同，露西喜欢数学。"),
    "upon": ("The book is upon the desk.", "书在书桌上面。"),
    "versus": ("It is Class One versus Class Two.", "这是一班对二班。"),
    "via": ("We went home via the park.", "我们经过公园回了家。"),
    "vice versa": ("I help Tom, and vice versa.", "我帮助汤姆，他也帮助我。"),
    "whatever": ("Whatever you choose, I will help.", "无论你选什么，我都会帮忙。"),
    "whenever": ("Come whenever you are free.", "你什么时候有空就来。"),
    "wherever": ("Sit wherever you like.", "你喜欢坐哪儿就坐哪儿。"),
    "whoever": ("Whoever finishes first can leave.", "谁先做完，谁就可以离开。"),
    "Anno Domini": ("The year 2020 is 2020 Anno Domini.", "2020年就是公元2020年。"),
    "Bachelor of Science": ("She wants a Bachelor of Science degree.", "她想拿到理学学士学位。"),
    "compact disk": ("This song is on a compact disk.", "这首歌在一张光盘上。"),
    "et cetera": ("We need pens, books, et cetera.", "我们需要笔、书等等。"),
    "intelligence quotient": ("The test shows your intelligence quotient.", "这个测验能看出你的智商。"),
    "unidentified flying object": ("They saw an unidentified flying object.", "他们看见了一个不明飞行物。"),
    "Zip Code": ("Please write the Zip Code clearly.", "请把邮政编码写清楚。"),
}


def split_senses(gloss: str):
    marks = list(SENSE.finditer(gloss))
    senses = []
    for index, mark in enumerate(marks):
        end = marks[index + 1].start() if index + 1 < len(marks) else len(gloss)
        meaning = gloss[mark.end() : end].strip()
        if meaning:
            senses.append({"pos": mark.group(1), "meaning": meaning})
    return senses


def parse_vocab():
    items = []
    for line in VOCAB.read_text(encoding="utf-8").splitlines():
        matched = HEAD.match(line)
        if not matched:
            continue
        word, gloss = matched.group(1), matched.group(2)
        senses = split_senses(gloss)
        if not senses:
            senses = [{"pos": "", "meaning": gloss}]
        items.append({"word": word, "senses": senses})
    return items


def load_ipa():
    table = {}
    if not IPA_FILE.exists():
        return table
    for line in IPA_FILE.read_text(encoding="utf-8", errors="ignore").splitlines():
        if "\t" not in line:
            continue
        word, ipa = line.split("\t", 1)
        table.setdefault(word.casefold(), ipa.split(",")[0].strip())
    return table


def lookup_ipa(table, word):
    keys = [word.casefold(), word.casefold().replace("-", ""), word.casefold().replace(" ", "")]
    for key in keys:
        if key in table:
            return table[key]
    return ""


def first_meaning(senses):
    raw = senses[0]["meaning"] if senses else ""
    part = re.split(r"[；;]", raw)[0]
    part = re.sub(r"[（(].*?[）)]", "", part)
    part = re.split(r"[，,]", part)[0].strip(" .")
    return part or "这个意思"


def primary_pos(senses):
    pos = senses[0]["pos"] if senses else ""
    return pos.split("&")[0].strip().lower()


def article(word):
    head = word.lower()
    if head.startswith(("uni", "use", "eu", "one")):
        return "a"
    return "an" if head[:1] in "aeiou" else "a"


def is_person(meaning):
    if "国家" in meaning:
        return False
    return meaning.endswith(("人", "者", "员", "家", "师", "手", "官", "犯"))


def is_place(meaning):
    return meaning.endswith(("国", "城", "市", "岛", "山", "河", "湖", "海", "洲", "省", "镇", "村")) or any(
        key in meaning for key in ("地方", "地区", "地点")
    )


def choose(word, options):
    return options[zlib.crc32(word.encode("utf-8")) % len(options)]


def adj_zh(meaning):
    return meaning if meaning.endswith("的") else meaning + "的"


def make_example(word, senses):
    if word in OVERRIDES:
        return OVERRIDES[word]
    meaning = first_meaning(senses)
    pos = primary_pos(senses)
    if pos.startswith("adj"):
        return choose(word, [
            (f"The teacher said it was {word}.", f"老师说它是{adj_zh(meaning)}。"),
            (f"I think this one is {word}.", f"我觉得这个是{adj_zh(meaning)}。"),
            (f"Can you see that it is {word}?", f"你能看出它是{adj_zh(meaning)}吗？"),
            (f"In the story, it is {word}.", f"在这个故事里，它是{adj_zh(meaning)}。"),
        ])
    if pos.startswith("vt") or pos == "v.":
        return choose(word, [
            (f"Tom didn't want to {word} it.", f"汤姆不想{meaning}它。"),
            (f"Please don't {word} it.", f"请不要{meaning}它。"),
            (f"Lucy tried to {word} it yesterday.", f"露西昨天试着{meaning}它。"),
            (f"We may {word} it after class.", f"我们放学后可能会{meaning}它。"),
        ])
    if pos.startswith("vi"):
        return choose(word, [
            (f"It began to {word} after class.", f"放学后它开始{meaning}。"),
            (f"We saw it {word} yesterday.", f"我们昨天看见它{meaning}了。"),
            (f"It can {word} very quickly.", f"它可以很快地{meaning}。"),
            (f"Sometimes it will {word}.", f"有时候它会{meaning}。"),
        ])
    if pos.startswith("adv"):
        if meaning.endswith("地"):
            return choose(word, [
                (f"Tom spoke {word}.", f"汤姆{meaning}说。"),
                (f"Lucy answered {word}.", f"露西{meaning}回答。"),
                (f"Please read it {word}.", f"请{meaning}读。"),
                (f"He told the story {word}.", f"他{meaning}讲了这个故事。"),
            ])
        return choose(word, [
            (f"You can use {word} in this sentence.", f"你可以在这个句子里用“{meaning}”。"),
            (f"We learned how to use {word} today.", f"我们今天学习了怎么用“{meaning}”。"),
        ])
    if is_person(meaning):
        a = article(word)
        return choose(word, [
            (f"Tom wants to be {a} {word}.", f"汤姆想成为一名{meaning}。"),
            (f"Lucy met {a} {word} at school.", f"露西在学校遇到了一名{meaning}。"),
            (f"My uncle is {a} {word}.", f"我叔叔是一名{meaning}。"),
            (f"We talked to {a} {word} yesterday.", f"我们昨天和一名{meaning}谈了谈。"),
        ])
    if is_place(meaning):
        return choose(word, [
            (f"We visited the {word} last summer.", f"去年夏天我们去了{meaning}。"),
            (f"I want to see the {word} one day.", f"我想有一天去看看{meaning}。"),
            (f"Our teacher showed us the {word} on the map.", f"老师在地图上给我们看了{meaning}。"),
            (f"The {word} is far from our school.", f"{meaning}离我们学校很远。"),
        ])
    return choose(word, [
        (f"Our teacher talked about the {word} in class.", f"老师在课上讲到了{meaning}。"),
        (f"I read about the {word} in a book.", f"我在一本书里读到了{meaning}。"),
        (f"My friend asked me about the {word}.", f"朋友问了我关于{meaning}的事。"),
        (f"We learned the {word} in English class.", f"我们在英语课上学习了{meaning}。"),
    ])


def main():
    items = parse_vocab()
    ipa = load_ipa()
    missing_ipa = 0
    for item in items:
        item["phonetic"] = lookup_ipa(ipa, item["word"])
        english, chinese = make_example(item["word"], item["senses"])
        item["example"] = english
        item["exampleZh"] = chinese
        if not item["phonetic"]:
            missing_ipa += 1
    payload = json.dumps(items, ensure_ascii=False, separators=(",", ":"))
    OUT.write_text("window.WORD_LIST = " + payload + ";\n", encoding="utf-8")
    print(f"wrote {OUT} words {len(items)} missing_ipa {missing_ipa}")


if __name__ == "__main__":
    main()
