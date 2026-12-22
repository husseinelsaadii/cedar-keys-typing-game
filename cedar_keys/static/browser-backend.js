/* Cedar Keys: in-browser backend for the GitHub Pages (static) version.
 *
 * GitHub Pages cannot run Python, so this file answers the same requests the
 * Python server does (see cedar_keys/server.py), using:
 *   - static/game-data.json, exported from the Python game rules at build time
 *     (python -m cedar_keys.build_static), so levels, ranks and limits always
 *     match the Python version;
 *   - the browser's localStorage for the score history.
 *
 * It is only loaded by the static build. The Python version never uses it.
 */
(function () {
  "use strict";

  const HISTORY_KEY = "cedar-keys:history";
  const MAX_HISTORY = 1000;
  let dataPromise = null;

  function loadData() {
    if (!dataPromise) {
      dataPromise = fetch("static/game-data.json").then((response) => {
        if (!response.ok) throw new Error("The passages could not be loaded (status " + response.status + ").");
        return response.json();
      });
      dataPromise.catch(() => {
        dataPromise = null; // allow a retry on the next request
      });
    }
    return dataPromise;
  }

  function fail(message) {
    throw new Error(message);
  }

  // ---------------------------------------------------------------- history

  function isValidRow(row) {
    return (
      row &&
      typeof row.date === "string" &&
      typeof row.level === "string" &&
      Number.isInteger(row.passage_id) &&
      Number.isInteger(row.wpm) &&
      typeof row.accuracy === "number" &&
      Number.isInteger(row.mistakes) &&
      typeof row.seconds === "number"
    );
  }

  function readHistory() {
    try {
      const rows = JSON.parse(window.localStorage.getItem(HISTORY_KEY) || "[]");
      return Array.isArray(rows) ? rows.filter(isValidRow) : [];
    } catch (_) {
      return [];
    }
  }

  function writeHistory(rows) {
    try {
      window.localStorage.setItem(HISTORY_KEY, JSON.stringify(rows.slice(-MAX_HISTORY)));
    } catch (_) {
      fail("your browser is blocking saved data (private window or site data turned off).");
    }
  }

  function stats(rows) {
    if (rows.length === 0) return { races: 0, best_wpm: 0, average_wpm: 0, average_accuracy: 0 };
    const sum = (key) => rows.reduce((total, row) => total + row[key], 0);
    return {
      races: rows.length,
      best_wpm: Math.max(...rows.map((row) => row.wpm)),
      average_wpm: Math.round(sum("wpm") / rows.length),
      average_accuracy: Math.round((sum("accuracy") / rows.length) * 10) / 10,
    };
  }

  function timestamp(date) {
    const pad = (n) => String(n).padStart(2, "0");
    return (
      date.getFullYear() + "-" + pad(date.getMonth() + 1) + "-" + pad(date.getDate()) +
      " " + pad(date.getHours()) + ":" + pad(date.getMinutes())
    );
  }

  // ---------------------------------------------------------------- scoring

  function rankFor(data, wpm) {
    return data.ranks.find((rank) => wpm >= rank.min_wpm) || data.ranks[data.ranks.length - 1];
  }

  function scoreRace(data, passage, seconds, mistakes) {
    const limits = data.limits;
    if (!(seconds >= limits.min_seconds && seconds <= limits.max_seconds)) {
      fail("seconds must be between " + limits.min_seconds + " and " + limits.max_seconds);
    }
    if (!(mistakes >= 0 && mistakes <= limits.max_mistakes)) {
      fail("mistakes must be between 0 and " + limits.max_mistakes);
    }
    const chars = passage.text.length;
    const wpm = Math.round(chars / limits.chars_per_word / (seconds / 60));
    if (wpm > limits.max_plausible_wpm) fail("That speed is not humanly possible");
    const rank = rankFor(data, wpm);
    return {
      passage_id: passage.id,
      level: passage.level,
      wpm: wpm,
      accuracy: Math.round((chars / (chars + mistakes)) * 1000) / 10,
      mistakes: mistakes,
      seconds: Math.round(seconds * 10) / 10,
      rank: { title: rank.title, phrase: rank.phrase },
    };
  }

  // ---------------------------------------------------------------- routes

  async function request(path, options) {
    const method = ((options && options.method) || "GET").toUpperCase();
    const [route, queryString] = path.split("?");
    const query = new URLSearchParams(queryString || "");
    const data = await loadData();

    if (method === "GET" && route === "/api/levels") {
      return { levels: data.levels };
    }

    if (method === "GET" && route === "/api/passage") {
      const level = query.get("level");
      if (level !== null && !data.levels.some((item) => item.key === level)) {
        fail("Unknown level. Use one of: " + data.levels.map((item) => item.key).join(", "));
      }
      let pool = data.passages.filter((p) => level === null || p.level === level);
      if (pool.length === 0) pool = data.passages.slice();
      // Same rule as pick_passage() in game.py: skip the ids already played this
      // round, unless that would leave nothing to choose from.
      const excluded = new Set(
        (query.get("exclude") || "")
          .split(",")
          .slice(0, 500)
          .map((part) => Number.parseInt(part, 10))
          .filter(Number.isInteger),
      );
      const fresh = pool.filter((p) => !excluded.has(p.id));
      if (fresh.length > 0) pool = fresh;
      return pool[Math.floor(Math.random() * pool.length)];
    }

    if (method === "POST" && route === "/api/results") {
      const body = JSON.parse((options && options.body) || "{}");
      const passage = data.passages.find((p) => p.id === body.passage_id);
      if (!passage) fail("Unknown passage_id");
      const result = scoreRace(data, passage, Number(body.seconds), Number(body.mistakes));

      const rows = readHistory();
      const previousBest = Math.max(0, ...rows.filter((row) => row.level === result.level).map((row) => row.wpm));
      rows.push({
        date: timestamp(new Date()),
        level: result.level,
        passage_id: result.passage_id,
        wpm: result.wpm,
        accuracy: result.accuracy,
        mistakes: result.mistakes,
        seconds: result.seconds,
      });
      writeHistory(rows);
      result.personal_best = result.wpm > previousBest;
      result.previous_best = previousBest;
      return result;
    }

    if (method === "GET" && route === "/api/scores") {
      const limit = Math.min(Math.max(Number.parseInt(query.get("limit"), 10) || 10, 1), 100);
      const rows = readHistory();
      return { recent: rows.slice().reverse().slice(0, limit), stats: stats(rows) };
    }

    if (method === "DELETE" && route === "/api/scores") {
      try {
        window.localStorage.removeItem(HISTORY_KEY);
      } catch (_) {
        /* Nothing was saved, so there is nothing to clear. */
      }
      return { cleared: true };
    }

    fail("Not found");
  }

  window.CedarKeysBackend = {
    request: request,
    storageNote: "Saved only in this browser.",
  };
})();
