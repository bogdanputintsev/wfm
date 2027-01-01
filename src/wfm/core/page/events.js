/* Listens to the app's events (core/live.py). As a shared worker it holds the one connection all tabs of the browser
 * use: a browser allows only 6 connections to one address. A page in a browser without shared workers asks every
 * second instead, with the same code. */
(function () {
  "use strict";

  const EVENTS_URL = "/api/events";
  const RETRY_MS = 1000;
  /** The server says something at least every 15 seconds; a longer silence is a dead connection. */
  const SILENCE_MS = 40000;
  const FORBIDDEN = 403;
  /** Events about a change; every other one is about the connection. */
  const CHANGE_KINDS = ["tasks", "chat", "health"];
  const NOTICE_WAIT_MS = 1000;
  const SHOWN_WAIT_MS = 1000;
  /** A tab in front says so every 10 seconds; one that went silent has crashed. */
  const LOOKING_LASTS_MS = 25000;

  function delay(milliseconds) {
    return new Promise(function (resolve) {
      setTimeout(resolve, milliseconds);
    });
  }

  /** Reads an answer line by line and gives each line's JSON to onMessage. */
  async function readLines(response, watchdog, onMessage) {
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let rest = "";
    for (;;) {
      watchdog();
      const chunk = await reader.read();
      if (chunk.done) {
        return;
      }
      const lines = (rest + decoder.decode(chunk.value, { stream: true })).split("\n");
      rest = lines.pop();
      lines.filter(Boolean).forEach(function (line) {
        onMessage(JSON.parse(line));
      });
    }
  }

  /** Listens until wfm is stopped or this browser isn't logged in any more. tell gets { kind }: "connected" (also
   * after every lost connection), "lost" with lostForMs, "loggedOut", and the app's own events. */
  async function listen(isOnce, tell) {
    let start = null;
    let after = null;
    let isConnected = false;
    let lostAt = null;
    let isStopped = false;

    function onMessage(message) {
      if (message.kind === "hello") {
        start = message.start;
        after = message.number;
        lostAt = null;
        if (!isConnected) {
          isConnected = true;
          tell({ kind: "connected", version: message.version });
        }

        return;
      }
      if (message.kind === "alive") {
        return;
      }
      after = message.number;
      isStopped = isStopped || message.kind === "stopped";
      tell(message);
    }

    for (;;) {
      const controller = new AbortController();
      let silenceTimer = null;
      let hasEnded = false;
      try {
        const watchdog = function () {
          clearTimeout(silenceTimer);
          silenceTimer = setTimeout(function () {
            controller.abort();
          }, SILENCE_MS);
        };
        watchdog();
        const response = await fetch(EVENTS_URL, {
          method: "POST",
          credentials: "same-origin",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ start: start, after: after, once: isOnce }),
          signal: controller.signal
        });
        if (response.status === FORBIDDEN) {
          tell({ kind: "loggedOut" });

          return;
        }
        if (!response.ok) {
          throw new Error("The events answered with " + response.status);
        }
        await readLines(response, watchdog, onMessage);
        hasEnded = true;
      } catch (error) {
        console.warn("The connection to wfm was lost", error);
      } finally {
        clearTimeout(silenceTimer);
      }
      if (isStopped) {
        return;
      }
      if (!(isOnce && hasEnded)) {
        isConnected = false;
        lostAt = lostAt || Date.now();
        tell({ kind: "lost", lostForMs: Date.now() - lostAt });
      }
      await delay(RETRY_MS);
    }
  }

  const isSharedWorker = typeof SharedWorkerGlobalScope !== "undefined" && self instanceof SharedWorkerGlobalScope;
  if (!isSharedWorker) {
    window.wfmEvents = { listen: listen };

    return;
  }

  /** The open tabs: { port, isLooking, lookedAt }. */
  const tabs = new Set();
  let isListening = false;
  let connected = null;
  let waitingNotices = new Map();
  let lastNoticeNumber = 0;
  const shownNotices = new Set();

  function tellAll(message) {
    tabs.forEach(function (tab) {
      tab.port.postMessage(message);
    });
  }

  function isAnyTabLooking() {
    return Array.from(tabs).some(function (tab) {
      return tab.isLooking && Date.now() - tab.lookedAt < LOOKING_LASTS_MS;
    });
  }

  /** One tab shows the notices, the last one the user looked at; when it doesn't answer, the next one. */
  async function showNotices() {
    const notices = Array.from(waitingNotices.values());
    waitingNotices = new Map();
    lastNoticeNumber += 1;
    const number = lastNoticeNumber;
    const candidates = Array.from(tabs).sort(function (first, second) {
      return second.lookedAt - first.lookedAt;
    });
    for (const tab of candidates) {
      if (isAnyTabLooking()) {
        return;
      }
      tab.port.postMessage({ kind: "notices", number: number, notices: notices });
      await delay(SHOWN_WAIT_MS);
      if (shownNotices.delete(number)) {
        return;
      }
    }
  }

  function onEvent(message) {
    if (message.kind === "connected") {
      connected = message;
    } else if (!CHANGE_KINDS.includes(message.kind)) {
      connected = null;
    }
    tellAll(message);
    if (!message.notice) {
      return;
    }
    if (!waitingNotices.size) {
      setTimeout(showNotices, NOTICE_WAIT_MS);
    }
    waitingNotices.set(message.notice.task, message.notice);
  }

  async function startListening() {
    if (isListening) {
      return;
    }
    isListening = true;
    try {
      await listen(false, onEvent);
    } finally {
      isListening = false;
    }
  }

  self.addEventListener("connect", function (event) {
    const tab = { port: event.ports[0], isLooking: false, lookedAt: 0 };
    tabs.add(tab);
    tab.port.onmessage = function (messageEvent) {
      const message = messageEvent.data;
      if (message.kind === "looking") {
        tab.isLooking = message.isLooking;
        tab.lookedAt = message.isLooking ? Date.now() : tab.lookedAt;
        tabs.add(tab);
      } else if (message.kind === "shown") {
        shownNotices.add(message.number);
      } else if (message.kind === "bye") {
        tabs.delete(tab);
      }
    };
    if (connected) {
      tab.port.postMessage(connected);
    }
    startListening();
  });
}());
