const DICTATION_KEY = "vocab-dictation";
const LEVEL_KEY = "vocab-level";
const LEVELS = {
  junior: {
    label: "初中",
    eyebrow: "上海初中英语",
    marks: "junior-vocab-marks",
    index: "junior-vocab-index",
    filter: "junior-vocab-filter",
  },
  senior: {
    label: "高中",
    eyebrow: "上海高考英语",
    marks: "gaokao-vocab-marks",
    index: "gaokao-vocab-index",
    filter: "gaokao-vocab-filter",
  },
};
const FILTERS = [
  ["all", "全部"],
  ["unknown", "不会"],
  ["familiar", "眼熟"],
  ["known", "会"],
  ["unmarked", "未标记"],
];

let level = localStorage.getItem(LEVEL_KEY) === "junior" ? "junior" : "senior";
let words = [];
let marks = {};
let filter = "all";
let order = [];
let cursor = 0;
let started = false;
let speakToken = 0;
let dictation = localStorage.getItem(DICTATION_KEY) === "1";
let revealed = false;

const wordEl = document.querySelector("#word");
const phoneticEl = document.querySelector("#phonetic");
const sensesEl = document.querySelector("#senses");
const exampleEl = document.querySelector("#example");
const exampleZhEl = document.querySelector("#example-zh");
const progressEl = document.querySelector("#progress");
const jumpEl = document.querySelector("#jump");
const jumpFormEl = document.querySelector("#jump-form");
const jumpInputEl = document.querySelector("#jump-input");
const jumpHintEl = document.querySelector("#jump-hint");
const statsEl = document.querySelector("#stats");
const filtersEl = document.querySelector("#filters");
const startEl = document.querySelector("#start");
const eyebrowEl = document.querySelector("#eyebrow");
const levelsEl = document.querySelector("#levels");
const exampleBlockEl = document.querySelector("#example-block");
const cardEl = document.querySelector("#card");
const peekEl = document.querySelector("#peek");
const dictationEl = document.querySelector("#dictation");
const speakWordEl = document.querySelector("#speak-word");
const speakExampleEl = document.querySelector("#speak-example");

function levelKeys() {
  return LEVELS[level];
}

function loadMarks() {
  try {
    return JSON.parse(localStorage.getItem(levelKeys().marks) || "{}");
  } catch {
    return {};
  }
}

function saveMarks() {
  localStorage.setItem(levelKeys().marks, JSON.stringify(marks));
}

function loadLevel() {
  words = (window.WORD_LISTS && window.WORD_LISTS[level]) || [];
  marks = loadMarks();
  filter = localStorage.getItem(levelKeys().filter) || "all";
  eyebrowEl.textContent = levelKeys().eyebrow;
  levelsEl.querySelectorAll("button").forEach((button) => {
    const active = button.dataset.level === level;
    button.classList.toggle("active", active);
    button.setAttribute("aria-selected", active ? "true" : "false");
  });
}

function visibleWords() {
  return words.filter((item) => {
    const mark = marks[item.word];
    if (filter === "all") return true;
    if (filter === "unmarked") return !mark;
    return mark === filter;
  });
}

function rebuildOrder(preferredWord) {
  order = visibleWords();
  const saved = preferredWord || localStorage.getItem(levelKeys().index);
  const found = order.findIndex((item) => item.word === saved);
  cursor = found >= 0 ? found : 0;
}

function renderFilters() {
  filtersEl.replaceChildren();
  for (const [id, label] of FILTERS) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = label;
    button.className = id === filter ? "active" : "";
    button.addEventListener("click", () => {
      filter = id;
      localStorage.setItem(levelKeys().filter, filter);
      rebuildOrder(current()?.word);
      revealed = false;
      render();
      if (started) speakCurrent();
    });
    filtersEl.append(button);
  }
}

function renderStats() {
  const counts = { known: 0, familiar: 0, unknown: 0 };
  for (const mark of Object.values(marks)) {
    if (counts[mark] !== undefined) counts[mark] += 1;
  }
  statsEl.innerHTML = `
    <span>会 ${counts.known}</span>
    <span>眼熟 ${counts.familiar}</span>
    <span>不会 ${counts.unknown}</span>
  `;
}

function current() {
  return order[cursor];
}

function applyReveal() {
  const concealed = dictation && !revealed;
  cardEl.classList.toggle("concealed", concealed);
  peekEl.hidden = !dictation;
  peekEl.setAttribute("aria-pressed", revealed ? "true" : "false");
  const label = revealed ? "隐藏单词和例句" : "显示单词和例句";
  peekEl.setAttribute("aria-label", label);
  peekEl.title = label;
  dictationEl.classList.toggle("active", dictation);
  dictationEl.setAttribute("aria-pressed", dictation ? "true" : "false");
}

function render() {
  renderFilters();
  renderStats();
  applyReveal();
  const item = current();
  document.querySelectorAll("#marks button").forEach((button) => {
    button.classList.toggle("selected", item && marks[item.word] === button.dataset.mark);
  });
  if (!item) {
    progressEl.textContent = "0 / 0";
    progressEl.disabled = true;
    wordEl.textContent = "这一组没有单词";
    wordEl.className = "word empty";
    phoneticEl.textContent = "";
    sensesEl.replaceChildren();
    exampleEl.textContent = "";
    exampleZhEl.textContent = "";
    exampleBlockEl.hidden = true;
    speakWordEl.disabled = true;
    speakExampleEl.disabled = true;
    return;
  }
  speakWordEl.disabled = false;
  speakExampleEl.disabled = !item.example;
  wordEl.className = "word";
  progressEl.disabled = false;
  progressEl.textContent = `${cursor + 1} / ${order.length}`;
  wordEl.textContent = item.word;
  phoneticEl.textContent = item.phonetic || "暂无音标";
  sensesEl.replaceChildren();
  for (const sense of item.senses) {
    const li = document.createElement("li");
    const pos = document.createElement("span");
    pos.className = "pos";
    pos.textContent = sense.pos;
    const meaning = document.createElement("span");
    meaning.textContent = sense.meaning;
    li.append(pos, meaning);
    sensesEl.append(li);
  }
  exampleEl.textContent = item.example;
  exampleZhEl.textContent = item.exampleZh || "";
  exampleBlockEl.hidden = !item.example;
  localStorage.setItem(levelKeys().index, item.word);
}

function setLevel(next) {
  if (!LEVELS[next] || next === level) return;
  level = next;
  localStorage.setItem(LEVEL_KEY, level);
  loadLevel();
  revealed = false;
  rebuildOrder();
  render();
  if (started) speakCurrent();
}

const CLEAR_VOICES = ["samantha", "kathy", "karen", "moira", "daniel"];
const ROUGH_VOICES = new Set([
  "albert", "fred", "ralph", "grandpa", "grandma", "bad news", "bahh", "bells",
  "boing", "bubbles", "cellos", "good news", "jester", "junior", "organ",
  "superstar", "trinoids", "whisper", "zarvox", "wobble", "eddy", "flo",
  "reed", "rocko", "sandy", "shelley",
]);

function voiceKey(voice) {
  return (voice.name || "").toLowerCase().split(" (")[0];
}

function pickVoice() {
  const voices = window.speechSynthesis?.getVoices?.() || [];
  const clear = voices.filter((voice) => {
    const lang = (voice.lang || "").toLowerCase();
    return lang.startsWith("en") && !ROUGH_VOICES.has(voiceKey(voice));
  });
  for (const name of CLEAR_VOICES) {
    const found = clear.find((voice) => voiceKey(voice) === name);
    if (found) return found;
  }
  return clear.find((voice) => voice.lang === "en-US") || clear[0] || null;
}

function utter(text, rate) {
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = "en-US";
  utterance.rate = rate;
  utterance.pitch = 1.05;
  const voice = pickVoice();
  if (voice) utterance.voice = voice;
  return utterance;
}

function speakParts(parts) {
  const playlist = parts.filter((part) => part.text);
  const token = ++speakToken;
  const synth = window.speechSynthesis;
  if (!playlist.length || !synth) return;
  synth.cancel();
  const start = () => {
    if (token !== speakToken) return;
    const play = (index) => {
      if (token !== speakToken || index >= playlist.length) return;
      const utterance = utter(playlist[index].text, playlist[index].rate);
      utterance.onend = () => {
        if (token !== speakToken || index + 1 >= playlist.length) return;
        window.setTimeout(() => play(index + 1), 320);
      };
      synth.speak(utterance);
    };
    play(0);
    window.setTimeout(() => synth.resume(), 250);
  };
  if (pickVoice()) {
    window.setTimeout(start, 80);
    return;
  }
  const onVoices = () => {
    synth.removeEventListener("voiceschanged", onVoices);
    window.setTimeout(start, 80);
  };
  synth.addEventListener("voiceschanged", onVoices);
  synth.getVoices();
  window.setTimeout(onVoices, 600);
}

function speakCurrent() {
  const item = current();
  if (!item) return;
  speakParts([
    { text: item.word, rate: 0.95 },
    { text: item.example, rate: 1 },
  ]);
}

function beginSpeaking(parts) {
  started = true;
  startEl.classList.add("hidden");
  speakParts(parts);
}

function jumpTo(number) {
  const target = Number(number);
  if (!order.length || !Number.isInteger(target) || target < 1 || target > order.length) return false;
  cursor = target - 1;
  revealed = false;
  render();
  if (started) speakCurrent();
  return true;
}

function openJump() {
  if (!order.length) return;
  jumpInputEl.min = "1";
  jumpInputEl.max = String(order.length);
  jumpInputEl.value = String(cursor + 1);
  jumpHintEl.textContent = `输入 1 到 ${order.length}`;
  jumpEl.showModal();
  jumpInputEl.select();
}

function move(step) {
  if (!order.length) return;
  cursor = (cursor + step + order.length) % order.length;
  revealed = false;
  render();
  if (started) speakCurrent();
}

function setDictation(next) {
  dictation = next;
  revealed = false;
  localStorage.setItem(DICTATION_KEY, dictation ? "1" : "0");
  render();
}

function mark(value) {
  const item = current();
  if (!item) return;
  marks[item.word] = value;
  saveMarks();
  render();
}

levelsEl.addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (button) setLevel(button.dataset.level);
});

dictationEl.addEventListener("click", () => setDictation(!dictation));

peekEl.addEventListener("click", () => {
  if (!dictation) return;
  revealed = !revealed;
  applyReveal();
});

progressEl.addEventListener("click", openJump);
jumpFormEl.addEventListener("submit", (event) => {
  event.preventDefault();
  if (jumpTo(jumpInputEl.value)) jumpEl.close();
});
document.querySelector("#jump-cancel").addEventListener("click", () => jumpEl.close());

document.querySelector("#prev").addEventListener("click", () => move(-1));
document.querySelector("#next").addEventListener("click", () => move(1));
speakWordEl.addEventListener("click", () => {
  const item = current();
  if (item) beginSpeaking([{ text: item.word, rate: 0.95 }]);
});
speakExampleEl.addEventListener("click", () => {
  const item = current();
  if (item?.example) beginSpeaking([{ text: item.example, rate: 1 }]);
});
document.querySelector("#marks").addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (button) mark(button.dataset.mark);
});
startEl.addEventListener("click", () => {
  started = true;
  startEl.classList.add("hidden");
  speakCurrent();
});

document.addEventListener("keydown", (event) => {
  if (jumpEl.open) return;
  if (event.key === "ArrowLeft") move(-1);
  if (event.key === "ArrowRight") move(1);
  if (event.key === "1") mark("unknown");
  if (event.key === "2") mark("familiar");
  if (event.key === "3") mark("known");
  if (event.key === " ") {
    event.preventDefault();
    started = true;
    startEl.classList.add("hidden");
    speakCurrent();
  }
});

window.speechSynthesis?.getVoices?.();
window.speechSynthesis?.addEventListener?.("voiceschanged", () => {});
loadLevel();
rebuildOrder();
render();
