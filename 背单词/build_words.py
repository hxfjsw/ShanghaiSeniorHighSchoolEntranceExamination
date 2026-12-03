#!/usr/bin/env python3
"""Build words.js from the vocabulary markdown and the handwritten examples."""

import json
import re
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

EXAMPLE_FILES = [
    "examples.jsonl",
    "examples_b.jsonl",
    "examples_c.jsonl",
    "examples_d.jsonl",
    "examples_e.jsonl",
    "examples_f.jsonl",
    "examples_g.jsonl",
    "examples_h.jsonl",
    "examples_i.jsonl",
]


def load_examples():
    examples = {}
    for name in EXAMPLE_FILES:
        path = ROOT / name
        for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            parts = line.split("\t")
            if len(parts) != 3 or not all(parts):
                raise SystemExit(f"{name}:{line_no} needs word, English, and Chinese")
            word, english, chinese = parts
            if word in examples:
                raise SystemExit(f"duplicate example for {word} in {name}:{line_no}")
            examples[word] = (english, chinese)
    return examples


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


def main():
    items = parse_vocab()
    examples = load_examples()
    ipa = load_ipa()
    missing_ipa = 0
    for item in items:
        word = item["word"]
        if word not in examples:
            raise SystemExit(f"missing example for {word}")
        item["phonetic"] = lookup_ipa(ipa, item["word"])
        english, chinese = examples.pop(word)
        item["example"] = english
        item["exampleZh"] = chinese
        if not item["phonetic"]:
            missing_ipa += 1
    if examples:
        extra = ", ".join(list(examples)[:8])
        raise SystemExit(f"examples not in the vocabulary list: {extra}")
    payload = json.dumps(items, ensure_ascii=False, separators=(",", ":"))
    OUT.write_text("window.WORD_LIST = " + payload + ";\n", encoding="utf-8")
    print(f"wrote {OUT} words {len(items)} missing_ipa {missing_ipa}")


if __name__ == "__main__":
    main()
