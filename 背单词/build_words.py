#!/usr/bin/env python3
"""Build words.js from the vocabulary markdown and the handwritten examples."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VOCAB = ROOT.parent / "上海市高考英语考纲词汇（2024年版，不含初中词汇）.md"
DAILY = ROOT.parent / "每日单词"
IPA_FILE = Path("/tmp/en_US_ipa.txt")
OUT = ROOT / "words.js"

POS = r"abbr|adj|adv|art|aux|conj|det|int|interj|modal|neg|num|pl|prep|pron|vi|vt|n|v|link"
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
    candidates = [word]
    if "/" in word:
        candidates.extend(part.strip() for part in word.split("/") if part.strip())
    for candidate in candidates:
        plain = re.sub(r"\(.*?\)", "", candidate)
        keys = [
            candidate.casefold(),
            plain.casefold(),
            plain.casefold().replace("-", ""),
            plain.casefold().replace(" ", ""),
            plain.casefold().replace(".", ""),
        ]
        for key in keys:
            if key in table:
                return table[key]
    return ""


POS_MARK = re.compile(
    rf"(?:(?:{POS})\.)(?:\s*&\s*(?:(?:{POS})\.))*",
    re.I,
)
def normalize_daily(content):
    return content.replace("aux. v.", "v.").replace("aux .v.", "v.")


def tidy_pos(pos):
    return re.sub(r"\s+", " ", pos).strip()


def clean_note(note):
    note = note.strip()
    if re.fullmatch(r"\([^()]*\)", note):
        return note[1:-1].strip()
    note = re.sub(r"\(([^()]*)\)", r"\1；", note)
    note = re.sub(r"\s+", " ", note).strip(" ；")
    return note


def attach_note(meaning, note):
    note = clean_note(note)
    if not note or note in meaning:
        return meaning
    return f"{meaning}（{note}）" if meaning else f"（{note}）"


def append_meaning(sense, extra):
    extra = extra.strip()
    if not extra:
        return
    previous = sense["meaning"]
    if not previous:
        sense["meaning"] = extra
        return
    if previous.endswith((",", "，")):
        sense["meaning"] = previous + " " + extra
    else:
        sense["meaning"] = previous + extra


def split_word(head):
    matched = re.match(r"^([^\s(]+(?:\([A-Za-z.]{1,3}\))?)\s*(.*)$", head.strip())
    if not matched:
        return head.strip(), ""
    return matched.group(1), matched.group(2).strip()


def parse_daily():
    files = sorted(DAILY.glob("D*.txt"), key=lambda path: int(path.stem[1:]))
    if not files:
        raise SystemExit(f"no daily word files in {DAILY}")
    lines = []
    for path in files:
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("-"):
                lines.append(normalize_daily(stripped.lstrip("-").strip()))

    items = []
    current = None
    pending_note = ""

    def flush_note():
        nonlocal pending_note
        if pending_note and current and current["senses"]:
            current["senses"][0]["meaning"] = attach_note(current["senses"][0]["meaning"], pending_note)
        pending_note = ""

    def start_entry(content):
        nonlocal current, pending_note
        flush_note()
        pos_at = POS_MARK.search(content)
        if pos_at and pos_at.start() > 0:
            word, note = split_word(content[: pos_at.start()].strip())
            current = {
                "word": word,
                "senses": [{"pos": tidy_pos(pos_at.group(0)), "meaning": content[pos_at.end() :].strip()}],
            }
            pending_note = note
        else:
            word, rest = split_word(content)
            note = ""
            meaning = rest
            wrapped = re.match(r"^(\([^)]*\))\s*(.*)$", rest)
            if wrapped:
                note = wrapped.group(1)
                meaning = wrapped.group(2).strip()
            senses = []
            if meaning:
                senses.append({"pos": "", "meaning": attach_note(meaning, note)})
                note = ""
            current = {"word": word, "senses": senses}
            pending_note = note
        items.append(current)

    for content in lines:
        pos_line = re.match(rf"^(?:(\([^)]*\))\s+)?({POS_MARK.pattern})\s*(.*)$", content, re.I)
        starts_entry = bool(re.match(r"^[^\s(（\u4e00-\u9fff]", content)) and not content.startswith("being,")
        if pos_line and current is not None:
            own_note = pos_line.group(1) or ""
            if own_note or current["senses"]:
                flush_note()
            note = own_note or pending_note
            pending_note = ""
            current["senses"].append({
                "pos": tidy_pos(pos_line.group(2)),
                "meaning": attach_note(pos_line.group(3).strip(), note),
            })
            continue
        if starts_entry:
            start_entry(content)
            continue
        if current is None:
            raise SystemExit(f"daily list has a stray line: {content}")
        if not current["senses"]:
            current["senses"].append({"pos": "", "meaning": attach_note("", pending_note + content)})
            pending_note = ""
            continue
        append_meaning(current["senses"][-1], content)

    flush_note()
    for item in items:
        for sense in item["senses"]:
            if sense["pos"]:
                continue
            if item["word"] in {"A.M.", "P.M."}:
                sense["pos"] = "abbr."
            elif item["word"] == "P.E.":
                sense["pos"] = "n."
            elif item["word"] == "born":
                sense["pos"] = "adj."
    broken = [item["word"] for item in items if not item["word"] or not item["senses"]]
    if broken:
        raise SystemExit(f"daily entries missing a word or meaning: {broken[:8]}")
    return items


def with_speech(items, examples, ipa, require_examples):
    missing_ipa = 0
    for item in items:
        word = item["word"]
        item["phonetic"] = lookup_ipa(ipa, word)
        if require_examples:
            if word not in examples:
                raise SystemExit(f"missing example for {word}")
            english, chinese = examples.pop(word)
            item["example"] = english
            item["exampleZh"] = chinese
        else:
            item["example"] = ""
            item["exampleZh"] = ""
        if not item["phonetic"]:
            missing_ipa += 1
    return missing_ipa


def main():
    senior = parse_vocab()
    junior = parse_daily()
    examples = load_examples()
    ipa = load_ipa()
    senior_missing = with_speech(senior, examples, ipa, True)
    junior_missing = with_speech(junior, examples, ipa, False)
    if examples:
        extra = ", ".join(list(examples)[:8])
        raise SystemExit(f"examples not in the vocabulary list: {extra}")
    payload = json.dumps({"junior": junior, "senior": senior}, ensure_ascii=False, separators=(",", ":"))
    OUT.write_text("window.WORD_LISTS = " + payload + ";\n", encoding="utf-8")
    print(
        f"wrote {OUT} junior {len(junior)} missing_ipa {junior_missing}; "
        f"senior {len(senior)} missing_ipa {senior_missing}"
    )


if __name__ == "__main__":
    main()
