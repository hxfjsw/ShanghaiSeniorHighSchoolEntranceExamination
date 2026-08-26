#!/usr/bin/env python3
"""
生成 D2 单词朗读音频，每个单词间隔 10 秒
"""
import re
import subprocess
import tempfile
from pathlib import Path
from pydub import AudioSegment

D2_PATH = Path("/Users/rxgyg/Documents/Kimi/Workspaces/中考英语/每日单词/D2.txt")
OUTPUT_PATH = Path("/Users/rxgyg/Documents/Kimi/Workspaces/中考英语/D2单词朗读_间隔10秒.mp3")
PLUGIN_ROOT = Path("/Users/rxgyg/Library/Application Support/kimi-desktop/daimon-share/daimon/runtime/kimi-code/home/plugins/managed/audio_generation")
SILENCE_MS = 10_000  # 10 seconds
VOICE_ID = "05Cdh2gw2NMzDvykn1nm"

def parse_words(path):
    """Parse D2.txt into (word, meaning) list."""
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
    print(f"  Generated: {output_path}")
    return True

def main():
    entries = parse_words(D2_PATH)
    print(f"Parsed {len(entries)} words from D2.txt")

    tmp_dir = Path(tempfile.mkdtemp(prefix="d2_audio_"))
    word_files = []

    # Generate audio for each word
    for i, (word, meaning) in enumerate(entries, 1):
        meaning_clean = meaning.replace("……", "").replace("...", "")
        speech_text = f"{word}，{meaning_clean}。"

        word_mp3 = tmp_dir / f"word_{i:02d}.mp3"
        print(f"[{i}/{len(entries)}] Generating: {speech_text}")
        if not generate_speech(speech_text, word_mp3):
            print(f"Failed to generate audio for word {i}")
            continue
        word_files.append(word_mp3)

    if not word_files:
        print("No audio files generated!")
        return

    # Build final audio: word + silence + word + silence + ...
    print("\nBuilding final audio with 10s gaps...")
    final_audio = AudioSegment.empty()
    silence = AudioSegment.silent(duration=SILENCE_MS)

    for i, word_mp3 in enumerate(word_files):
        word_audio = AudioSegment.from_mp3(str(word_mp3))
        final_audio += word_audio
        if i < len(word_files) - 1:
            final_audio += silence

    # Export
    final_audio.export(str(OUTPUT_PATH), format="mp3")
    print(f"\nDone! Saved to: {OUTPUT_PATH}")
    print(f"Total duration: {len(final_audio) / 1000:.1f} seconds")

    # Cleanup temp files
    for f in word_files:
        f.unlink()
    tmp_dir.rmdir()

if __name__ == "__main__":
    main()
