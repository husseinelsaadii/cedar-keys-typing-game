/* Cedar Keys: browser side of the game.
 *
 * The browser handles the keystrokes and live feedback. The Python server
 * picks passages, scores finished races and keeps the history.
 */
(function () {
  "use strict";

  const COUNTDOWN_STEPS = ["3", "2", "1", "Yalla!"];
  const COUNTDOWN_STEP_MS = 650;
  const TICK_MS = 100;
  const CHARS_PER_WORD = 5;
  const PEAK_ALTITUDE_M = 2000;
  // Climb geometry, in the SVG's 1000 x 150 coordinate space.
  const SVG_WIDTH = 1000;
  const SVG_HEIGHT = 150;
  const SEA_LEVEL_Y = 128;
  const PEAK_Y = 20;
  const DEFAULT_LEVEL = "easy";
  const STORAGE_KEY = "cedar-keys:level";
  // Passages played in the current round, per level. Every passage of a level
  // comes up once, in random order, before any of them repeats.
  const ROUNDS_KEY = "cedar-keys:rounds";
  // Filled in from /api/levels; these defaults keep the page usable meanwhile.
  const levels = {
    beginner: { name: "Beginner", word_range: "1 to 12 words", summary: "One short, simple sentence", passages: 0 },
    easy: { name: "Easy", word_range: "13 to 25 words", summary: "One or two everyday sentences", passages: 0 },
    medium: { name: "Medium", word_range: "26 to 45 words", summary: "A short paragraph", passages: 0 },
    hard: { name: "Hard", word_range: "46 to 75 words", summary: "A full paragraph", passages: 0 },
    expert: { name: "Expert", word_range: "76+ words", summary: "Long paragraphs with numbers and punctuation", passages: 0 },
  };

  const $ = (id) => document.getElementById(id);
  const els = {
    levels: $("levels"),
    levelInfo: $("level-info"),
    historyOpen: $("history-open"),
    board: $("board"),
    status: $("status"),
    passage: $("passage"),
    countdown: $("countdown"),
    input: $("typing-input"),
    statWpm: $("stat-wpm"),
    statAccuracy: $("stat-accuracy"),
    statTime: $("stat-time"),
    route: $("climb-route"),
    clipRect: $("climb-clip-rect"),
    marker: $("climb-marker"),
    altitude: $("climb-altitude"),
    result: $("result"),
    resultBadge: $("result-badge"),
    resultRank: $("result-rank"),
    resultPhrase: $("result-phrase"),
    resultWpm: $("result-wpm"),
    resultAccuracy: $("result-accuracy"),
    resultTime: $("result-time"),
    resultMistakes: $("result-mistakes"),
    resultBest: $("result-best"),
    resultNote: $("result-note"),
    raceAgain: $("race-again"),
    resultHistory: $("result-history"),
    error: $("error"),
    history: $("history"),
    historyClose: $("history-close"),
    historyClear: $("history-clear"),
    historyEmpty: $("history-empty"),
    historyTable: $("history-table"),
    historyRows: $("history-rows"),
    hsRaces: $("hs-races"),
    hsBest: $("hs-best"),
    hsAverage: $("hs-average"),
    hsAccuracy: $("hs-accuracy"),
  };

  const state = {
    level: readSavedLevel(),
    rounds: readRounds(), // { level: [passage ids played this round] }
    phase: "idle", // idle | loading | countdown | racing | paused | finished
    passage: null,
    words: [],
    wordEls: [],
    wordIndex: 0,
    typed: "", // what is in the input box for the current word
    completedChars: 0, // characters of finished words, spaces included
    mistakes: 0,
    startedAt: 0,
    raceToken: 0,
    tickTimer: null,
    countdownTimer: null,
    clearArmedTimer: null,
  };

  // ---------------------------------------------------------------- helpers

  function readSavedLevel() {
    try {
      const saved = window.localStorage.getItem(STORAGE_KEY);
      return saved && levels[saved] ? saved : DEFAULT_LEVEL;
    } catch (_) {
      return DEFAULT_LEVEL;
    }
  }

  function saveLevel(level) {
    try {
      window.localStorage.setItem(STORAGE_KEY, level);
    } catch (_) {
      /* Storage can be blocked; the level simply is not remembered. */
    }
  }

  function readRounds() {
    try {
      const saved = JSON.parse(window.localStorage.getItem(ROUNDS_KEY) || "{}");
      const rounds = {};
      for (const key of Object.keys(levels)) {
        const ids = saved && Array.isArray(saved[key]) ? saved[key].filter(Number.isInteger) : [];
        rounds[key] = Array.from(new Set(ids));
      }
      return rounds;
    } catch (_) {
      return {};
    }
  }

  function saveRounds() {
    try {
      window.localStorage.setItem(ROUNDS_KEY, JSON.stringify(state.rounds));
    } catch (_) {
      /* Storage can be blocked; rounds then last until the page is closed. */
    }
  }

  function playedThisRound(level) {
    return state.rounds[level] || [];
  }

  // The ids to skip when asking for the next passage of a level.
  function idsToSkip(level) {
    const played = playedThisRound(level);
    const total = levels[level].passages;
    if (total && played.length >= total) {
      // Round complete: start a new one, but never open it with the passage just played.
      state.rounds[level] = [];
      saveRounds();
      return played.slice(-1);
    }
    return played;
  }

  function recordInRound(passage) {
    let played = playedThisRound(passage.level);
    // If the passage was already played, every passage has been used: start a new round.
    if (played.includes(passage.id)) played = [];
    state.rounds[passage.level] = played.concat(passage.id);
    saveRounds();
  }

  function levelName(key) {
    return levels[key] ? levels[key].name : key;
  }

  async function api(path, options) {
    // The GitHub Pages build has no Python server: browser-backend.js answers
    // the same requests inside the browser instead.
    if (window.CedarKeysBackend) return window.CedarKeysBackend.request(path, options);
    const response = await fetch(path, options);
    let data = {};
    try {
      data = await response.json();
    } catch (_) {
      /* Non-JSON reply; handled below. */
    }
    if (!response.ok) {
      throw new Error(data.error || "The server replied with status " + response.status + ".");
    }
    return data;
  }

  function segmentFor(index) {
    // Every word except the last must be followed by a space to count as done.
    const word = state.words[index];
    return index < state.words.length - 1 ? word + " " : word;
  }

  function correctPrefixLength(typed, target) {
    let n = 0;
    while (n < typed.length && n < target.length && typed[n] === target[n]) n++;
    return n;
  }

  function elapsedSeconds() {
    return state.startedAt ? (performance.now() - state.startedAt) / 1000 : 0;
  }

  function wpmFor(chars, seconds) {
    if (seconds <= 0 || chars <= 0) return 0;
    return Math.round(chars / CHARS_PER_WORD / (seconds / 60));
  }

  function accuracyFor(chars, mistakes) {
    if (chars <= 0) return mistakes > 0 ? 0 : 100;
    return Math.round((chars / (chars + mistakes)) * 1000) / 10;
  }

  function setStatus(text) {
    els.status.textContent = text;
  }

  function showError(message) {
    els.error.textContent = message;
    els.error.hidden = !message;
  }

  function stopTimers() {
    clearInterval(state.tickTimer);
    clearTimeout(state.countdownTimer);
    state.tickTimer = null;
    state.countdownTimer = null;
  }

  // ---------------------------------------------------------------- levels

  function renderLevels() {
    for (const button of els.levels.querySelectorAll(".level")) {
      const info = levels[button.dataset.level];
      button.setAttribute("aria-pressed", String(button.dataset.level === state.level));
      button.title = info.summary + ", " + info.word_range;
    }
    const info = levels[state.level];
    els.levelInfo.replaceChildren();
    const name = document.createElement("strong");
    name.textContent = info.name + ":";
    let count = info.passages ? " " + info.passages + " passages." : "";
    const played = playedThisRound(state.level);
    if (info.passages && state.passage && state.passage.level === state.level && played.includes(state.passage.id)) {
      count = " Passage " + (played.indexOf(state.passage.id) + 1) + " of " + info.passages + " in this round.";
    }
    els.levelInfo.append(name, " " + info.summary + ", " + info.word_range + "." + count);
  }

  async function loadLevels() {
    try {
      const data = await api("/api/levels");
      for (const level of data.levels) {
        if (levels[level.key]) Object.assign(levels[level.key], level);
      }
    } catch (_) {
      /* The defaults above are good enough to play. */
    }
    renderLevels();
  }

  els.levels.addEventListener("click", (event) => {
    const button = event.target.closest(".level");
    if (!button || button.dataset.level === state.level) return;
    state.level = button.dataset.level;
    saveLevel(state.level);
    renderLevels();
    newRace();
  });

  // ---------------------------------------------------------------- race flow

  async function newRace() {
    const token = ++state.raceToken;
    stopTimers();
    state.phase = "loading";
    els.result.hidden = true;
    els.board.hidden = false;
    els.input.disabled = true;
    els.countdown.classList.remove("is-visible");
    showError("");
    setStatus("Loading a passage...");

    const params = new URLSearchParams({ level: state.level });
    const skip = idsToSkip(state.level);
    if (skip.length) params.set("exclude", skip.join(","));

    try {
      const passage = await api("/api/passage?" + params.toString());
      if (token !== state.raceToken) return; // a newer race was started meanwhile
      recordInRound(passage);
      setupRace(passage);
      renderLevels();
      runCountdown(token);
    } catch (error) {
      if (token !== state.raceToken) return;
      state.phase = "idle";
      setStatus("No passage loaded.");
      showError("Could not load a passage: " + error.message + " Check that Cedar Keys is still running, then press Esc.");
    }
  }

  function setupRace(passage) {
    state.passage = passage;
    state.words = passage.text.split(" ");
    state.wordIndex = 0;
    state.typed = "";
    state.completedChars = 0;
    state.mistakes = 0;
    state.startedAt = 0;

    els.input.value = "";
    els.input.classList.remove("is-wrong");
    els.input.placeholder = "Get ready...";

    els.passage.replaceChildren();
    state.wordEls = state.words.map((word, i) => {
      const span = document.createElement("span");
      span.className = "word";
      span.textContent = word;
      els.passage.append(span);
      if (i < state.words.length - 1) els.passage.append(" ");
      return span;
    });
    els.passage.classList.add("is-waiting");
    renderCurrentWord();
    renderStats();
    renderClimb();
  }

  function runCountdown(token) {
    state.phase = "countdown";
    setStatus("Read ahead. The race starts in a moment.");
    els.countdown.classList.add("is-visible");
    let step = 0;

    const show = () => {
      if (token !== state.raceToken) return;
      const label = COUNTDOWN_STEPS[step];
      els.countdown.textContent = label;
      els.countdown.classList.toggle("is-go", step === COUNTDOWN_STEPS.length - 1);
      step += 1;
      if (step < COUNTDOWN_STEPS.length) {
        state.countdownTimer = setTimeout(show, COUNTDOWN_STEP_MS);
      } else {
        state.countdownTimer = setTimeout(() => beginRace(token), COUNTDOWN_STEP_MS / 2);
      }
    };
    show();
  }

  function beginRace(token) {
    if (token !== state.raceToken) return;
    state.phase = "racing";
    state.startedAt = performance.now();
    els.countdown.classList.remove("is-visible");
    els.passage.classList.remove("is-waiting");
    els.input.disabled = false;
    els.input.placeholder = "Type here";
    els.input.focus({ preventScroll: true });
    // On short screens (phones), bring the typing box into view only if needed,
    // so the climb stays visible on larger screens.
    const box = els.input.getBoundingClientRect();
    if (box.bottom > window.innerHeight || box.top < 0) els.input.scrollIntoView({ block: "nearest" });
    setStatus("Go! Type the highlighted word, then press space.");
    state.tickTimer = setInterval(renderStats, TICK_MS);
  }

  function handleInput() {
    if (state.phase !== "racing") return;
    const value = els.input.value;
    const previous = state.typed;

    if (value.length > previous.length && value.startsWith(previous)) {
      // New characters were added. Check them one by one so a mistake is
      // counted for every wrong keystroke, and fast typing can roll over
      // into the next word.
      let typed = previous;
      for (const ch of value.slice(previous.length)) {
        const segment = segmentFor(state.wordIndex);
        typed += ch;
        if (!segment.startsWith(typed)) {
          state.mistakes += 1;
        } else if (typed === segment) {
          completeWord();
          typed = "";
          if (state.phase !== "racing") return;
        }
      }
      state.typed = typed;
    } else {
      // Backspace, selection replace or autocorrect: re-check the whole box.
      let typed = value;
      while (state.phase === "racing" && typed.startsWith(segmentFor(state.wordIndex))) {
        typed = typed.slice(segmentFor(state.wordIndex).length);
        completeWord();
      }
      if (state.phase !== "racing") return;
      state.typed = typed;
    }

    if (els.input.value !== state.typed) els.input.value = state.typed;
    const wrong = !segmentFor(state.wordIndex).startsWith(state.typed);
    els.input.classList.toggle("is-wrong", wrong);
    renderCurrentWord();
    renderStats();
    renderClimb();
  }

  function completeWord() {
    state.completedChars += segmentFor(state.wordIndex).length;
    const doneEl = state.wordEls[state.wordIndex];
    doneEl.className = "word is-done";
    doneEl.textContent = state.words[state.wordIndex];
    state.wordIndex += 1;
    state.typed = "";
    if (state.wordIndex >= state.words.length) finishRace();
  }

  async function finishRace() {
    const seconds = elapsedSeconds();
    const token = state.raceToken;
    state.phase = "finished";
    stopTimers();
    els.input.value = "";
    els.input.disabled = true;
    els.input.classList.remove("is-wrong");
    renderStats(seconds);
    renderClimb();
    setStatus("Finished! Scoring your race...");

    const local = {
      wpm: wpmFor(state.passage.text.length, seconds),
      accuracy: accuracyFor(state.passage.text.length, state.mistakes),
      mistakes: state.mistakes,
      seconds: Math.round(seconds * 10) / 10,
    };

    try {
      const result = await api("/api/results", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          passage_id: state.passage.id,
          seconds: seconds,
          mistakes: state.mistakes,
        }),
      });
      if (token !== state.raceToken) return;
      showResult(result, null);
    } catch (error) {
      if (token !== state.raceToken) return;
      showResult(local, "This result was not saved: " + error.message);
    }
  }

  // ---------------------------------------------------------------- rendering

  function renderCurrentWord() {
    const index = state.wordIndex;
    if (index >= state.words.length) return;
    const word = state.words[index];
    const typed = state.typed;
    const span = state.wordEls[index];
    const good = correctPrefixLength(typed, word);

    span.className = "word is-current";
    span.replaceChildren();
    for (let i = 0; i < word.length; i++) {
      const ch = document.createElement("span");
      ch.textContent = word[i];
      if (i < typed.length) ch.className = i < good ? "ch is-right" : "ch is-wrong";
      else ch.className = "ch";
      if (i === typed.length && state.phase === "racing") ch.classList.add("has-caret");
      span.append(ch);
    }
    // Characters typed past the end of the word are shown as extra errors.
    for (let i = word.length; i < typed.length; i++) {
      const extra = document.createElement("span");
      extra.className = "ch is-extra";
      extra.textContent = typed[i] === " " ? "_" : typed[i];
      span.append(extra);
    }
    if (typed.length >= word.length && state.phase === "racing") span.classList.add("caret-end");
  }

  function typedCorrectChars() {
    if (state.wordIndex >= state.words.length) return state.completedChars;
    return state.completedChars + correctPrefixLength(state.typed, segmentFor(state.wordIndex));
  }

  function renderStats(fixedSeconds) {
    const seconds = typeof fixedSeconds === "number" ? fixedSeconds : elapsedSeconds();
    const chars = typedCorrectChars();
    // Speed is noisy in the first second, so it is held at zero until then.
    els.statWpm.textContent = String(seconds >= 1 ? wpmFor(chars, seconds) : 0);
    els.statAccuracy.textContent = accuracyFor(chars, state.mistakes) + "%";
    els.statTime.textContent = seconds.toFixed(1) + "s";
  }

  function renderClimb() {
    const total = state.passage ? state.passage.text.length : 1;
    const fraction = Math.min(1, typedCorrectChars() / total);
    const length = els.route.getTotalLength();
    const point = els.route.getPointAtLength(length * fraction);

    els.clipRect.setAttribute("width", String(point.x));
    els.marker.classList.toggle("is-summit", fraction >= 1);
    els.marker.style.left = (point.x / SVG_WIDTH) * 100 + "%";
    els.marker.style.top = (point.y / SVG_HEIGHT) * 100 + "%";

    const altitude = Math.max(0, ((SEA_LEVEL_Y - point.y) / (SEA_LEVEL_Y - PEAK_Y)) * PEAK_ALTITUDE_M);
    els.altitude.textContent = (Math.round(altitude / 10) * 10).toLocaleString("en-US") + " m";
  }

  function showResult(result, note) {
    els.board.hidden = true;
    els.result.hidden = false;

    const rank = result.rank || null;
    els.resultRank.textContent = rank ? rank.title : "Race complete";
    els.resultPhrase.textContent = rank ? rank.phrase : "";
    els.resultWpm.textContent = String(result.wpm);
    els.resultAccuracy.textContent = result.accuracy + "%";
    els.resultTime.textContent = Number(result.seconds).toFixed(1) + "s";
    els.resultMistakes.textContent = String(result.mistakes);

    const name = levelName(state.passage.level);
    if (typeof result.previous_best === "number") {
      els.resultBest.textContent = String(Math.max(result.wpm, result.previous_best));
    } else {
      els.resultBest.textContent = "-";
    }

    els.resultBadge.hidden = true;
    els.resultBadge.classList.remove("is-first");
    if (result.personal_best && result.previous_best > 0) {
      els.resultBadge.textContent = "New personal best at " + name + " level";
      els.resultBadge.hidden = false;
    } else if (result.personal_best) {
      els.resultBadge.textContent = "First " + name + " race saved";
      els.resultBadge.classList.add("is-first");
      els.resultBadge.hidden = false;
    }

    els.resultNote.textContent = note || "";
    els.resultNote.hidden = !note;
    setStatus("");
    els.raceAgain.focus({ preventScroll: true });
    els.result.scrollIntoView({ block: "nearest" });
  }

  // ---------------------------------------------------------------- history

  async function openHistory() {
    // A race cannot be timed fairly behind the dialog, so it is called off
    // and a fresh one starts when the dialog closes.
    if (state.phase === "racing" || state.phase === "countdown" || state.phase === "loading") {
      state.raceToken += 1;
      stopTimers();
      state.phase = "paused";
      els.input.disabled = true;
      els.countdown.classList.remove("is-visible");
    }
    if (typeof els.history.showModal === "function") els.history.showModal();
    else els.history.setAttribute("open", "");
    disarmClear();
    await loadHistory();
  }

  function closeHistory() {
    if (typeof els.history.close === "function") els.history.close();
    else els.history.removeAttribute("open");
  }

  async function loadHistory() {
    try {
      const data = await api("/api/scores?limit=20");
      renderHistory(data);
    } catch (error) {
      renderHistory({ recent: [], stats: { races: 0, best_wpm: 0, average_wpm: 0, average_accuracy: 0 } });
      els.historyEmpty.textContent = "Could not load your history: " + error.message;
    }
  }

  function renderHistory(data) {
    const stats = data.stats;
    els.hsRaces.textContent = String(stats.races);
    els.hsBest.textContent = String(stats.best_wpm);
    els.hsAverage.textContent = String(stats.average_wpm);
    els.hsAccuracy.textContent = stats.average_accuracy + "%";

    els.historyRows.replaceChildren();
    for (const row of data.recent) {
      const tr = document.createElement("tr");
      const cells = [
        row.date,
        levelName(row.level),
        String(row.wpm),
        row.accuracy.toFixed(1) + "%",
        row.seconds.toFixed(1) + "s",
      ];
      for (const value of cells) {
        const td = document.createElement("td");
        td.textContent = value; // textContent keeps saved data from being read as HTML
        tr.append(td);
      }
      els.historyRows.append(tr);
    }
    const empty = data.recent.length === 0;
    els.historyEmpty.textContent = "No races yet. Finish one and it shows up here.";
    els.historyEmpty.hidden = !empty;
    els.historyTable.hidden = empty;
    els.historyClear.hidden = empty;
  }

  function disarmClear() {
    clearTimeout(state.clearArmedTimer);
    els.historyClear.classList.remove("is-armed");
    els.historyClear.textContent = "Clear history";
  }

  async function onClearClick() {
    // Two clicks are needed, so history is never wiped by accident.
    if (!els.historyClear.classList.contains("is-armed")) {
      els.historyClear.classList.add("is-armed");
      els.historyClear.textContent = "Click again to clear";
      state.clearArmedTimer = setTimeout(disarmClear, 3000);
      return;
    }
    disarmClear();
    try {
      await api("/api/scores", { method: "DELETE" });
    } catch (error) {
      els.historyEmpty.hidden = false;
      els.historyEmpty.textContent = "Could not clear your history: " + error.message;
      return;
    }
    await loadHistory();
  }

  // ---------------------------------------------------------------- events

  els.input.addEventListener("input", handleInput);
  for (const type of ["paste", "drop"]) {
    els.input.addEventListener(type, (event) => {
      event.preventDefault();
      setStatus("Pasting is turned off. Type it out, yalla!");
    });
  }
  els.raceAgain.addEventListener("click", newRace);
  els.historyOpen.addEventListener("click", openHistory);
  els.resultHistory.addEventListener("click", openHistory);
  els.historyClose.addEventListener("click", closeHistory);
  els.historyClear.addEventListener("click", onClearClick);
  els.history.addEventListener("close", () => {
    disarmClear();
    if (state.phase === "paused") newRace();
  });
  els.history.addEventListener("click", (event) => {
    if (event.target === els.history) closeHistory(); // click on the backdrop
  });

  document.addEventListener("keydown", (event) => {
    if (els.history.open) return; // the dialog handles its own keys (Esc closes it)
    if (event.key === "Escape") {
      event.preventDefault();
      newRace();
    } else if (event.key === "Enter" && state.phase === "finished" && document.activeElement !== els.resultHistory) {
      event.preventDefault();
      newRace();
    }
  });

  // Keep the typing box focused during a race if the player clicks the passage.
  els.passage.addEventListener("click", () => {
    if (state.phase === "racing") els.input.focus({ preventScroll: true });
  });

  if (window.CedarKeysBackend) {
    document.getElementById("history-where").textContent = window.CedarKeysBackend.storageNote;
  }
  renderLevels();
  loadLevels();
  newRace();
})();
