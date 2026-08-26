#!/usr/bin/env python3
"""
批量生成所有天数的单词朗读音频，每个单词间隔 10 秒
用法: python3 批量生成所有天数音频.py [start_day] [end_day]
       例如: python3 批量生成所有天数音频.py 1 10  # 生成 D1 ~ D10
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from pydub import AudioSegment

DAILY_DIR = Path("/Users/rxgyg/Documents/Kimi/Workspaces/中考英语/每日单词")
OUTPUT_DIR = Path("/Users/rxgyg/Documents/Kimi/Workspaces/中考英语/单词朗读音频")
PLUGIN_ROOT = Path("/Users/rxgyg/Library/Application Support/kimi-desktop/daimon-share/daimon/runtime/kimi-code/home/plugins/managed/audio_generation")
SILENCE_MS = 10_000  # 10 seconds
VOICE_ID = "05Cdh2gw2NMzDvykn1nm"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

def parse_words(path):
    """Parse Dn.txt into (word, meaning) list."""
    text = path.read_text(encoding="utf-8")
    entries = []
    current_word = None
    current_meaning = ""

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("-"):
            continue

        content = stripped[1:].strip()
        pos_pattern = re.match(
            r'^(prep\.|adv\.|n\.|v\.|adj\.|conj\.|pron\.|int\.|aux\.|link\.|vi\.|vt\.|num\.|modal\.|interj\.|abbr\.|det\.|art\.)',
            content, re.IGNORECASE
        )

        if pos_pattern:
            meaning_part = re.sub(r'^[a-zA-Z\.\s&]+\s+', '', content, count=1, flags=re.IGNORECASE)
            if current_word is not None:
                current_meaning += "；" + meaning_part
        else:
            if current_word is not None:
                entries.append((current_word, current_meaning))

            match = re.match(r'^([a-zA-Z/\-\.\(\)0-9]+)\s+[a-zA-Z\.\s&]+\s+(.*)$', content)
            if match:
                current_word = match.group(1)
                current_meaning = match.group(2)
            else:
                match2 = re.match(r'^([A-Z\.\(\)a-z]+)\s+(.*)$', content)
                if match2:
                    current_word = match2.group(1)
                    current_meaning = match2.group(2)
                else:
                    parts = content.split(None, 1)
                    current_word = parts[0] if parts else ""
                    current_meaning = parts[1] if len(parts) > 1 else ""

    if current_word is not None:
        entries.append((current_word, current_meaning))
    return entries

def generate_speech(text, output_path):
    """Call TTS tool to generate speech."""
    cmd = [
        "python3", str(PLUGIN_ROOT / "scripts/audio_generation_tool.py"),
        "speech",
        "--text", text,
        "--voice-id", VOICE_ID,
        "--output", str(output_path)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"TTS error: {result.stderr}")
        return False
    return True

def process_day(day_file):
    """Generate audio for a single day file."""
    day_num = day_file.stem
    output_path = OUTPUT_DIR / f"{day_num}单词朗读_间隔10秒.mp3"

    if output_path.exists():
        print(f"[{day_num}] Already exists, skipping.")
        return True

    entries = parse_words(day_file)
    if not entries:
        print(f"[{day_num}] No words found.")
        return False

    print(f"[{day_num}] Generating {len(entries)} words...")

    tmp_dir = Path(tempfile.mkdtemp(prefix=f"{day_num.lower()}_audio_"))
    word_files = []

    for i, (word, meaning) in enumerate(entries, 1):
        meaning_clean = meaning.replace("……", "").replace("...", "")
        speech_text = f"{word}，{meaning_clean}。"

        word_mp3 = tmp_dir / f"word_{i:02d}.mp3"
        if not generate_speech(speech_text, word_mp3):
            print(f"  Failed: {speech_text}")
            continue
        word_files.append(word_mp3)

    if not word_files:
        print(f"[{day_num}] No audio files generated!")
        return False

    final_audio = AudioSegment.empty()
    silence = AudioSegment.silent(duration=SILENCE_MS)

    for i, word_mp3 in enumerate(word_files):
        word_audio = AudioSegment.from_mp3(str(word_mp3))
        final_audio += word_audio
        if i < len(word_files) - 1:
            final_audio += silence

    final_audio.export(str(output_path), format="mp3")
    duration = len(final_audio) / 1000
    print(f"[{day_num}] Done! {duration:.1f}s -> {output_path.name}")

    for f in word_files:
        f.unlink()
    tmp_dir.rmdir()

    return True

def main():
    # Parse command line args
    start_day = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    end_day = int(sys.argv[2]) if len(sys.argv) > 2 else 87

    day_files = sorted(DAILY_DIR.glob("D*.txt"), key=lambda p: int(p.stem[1:]))
    total = len(day_files)

    # Filter by range
    filtered = [f for f in day_files if start_day <= int(f.stem[1:]) <= end_day]

    print(f"Total files: {total}, Processing: D{start_day} ~ D{end_day} ({len(filtered)} files)")
    print(f"Output directory: {OUTPUT_DIR}")
    print("=" * 50)

    success = 0
    skipped = 0
    failed = 0

    for day_file in filtered:
        day_num = day_file.stem
        output_path = OUTPUT_DIR / f"{day_num}单词朗读_间隔10秒.mp3"

        if output_path.exists():
            skipped += 1
            continue

        if process_day(day_file):
            success += 1
        else:
            failed += 1

    print("=" * 50)
    print(f"Batch done: {success} generated, {skipped} skipped, {failed} failed.")
    print(f"Total MP3s in output: {len(list(OUTPUT_DIR.glob('*.mp3')))}")

if __name__ == "__main__":
    main()
