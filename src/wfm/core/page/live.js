/* Keeps the open page live: redraws the parts that changed, says when wfm can't be reached, shows browser
 * notifications. The events come from events.js. */
(function () {
  "use strict";

  const PARTS_URL = "/api/parts";
  const WORKER_NAME = "wfm-events";
  const APP_ID = "app";
  const SHOW_LOST_AFTER_MS = 1000;
  const NOT_RUNNING_AFTER_MS = 8000;
  const OPEN_MENU_SELECTOR = "[data-hook='dropdown'].is-open";
  const SEVERAL_NOTICES_TAG = "wfm";
  const HOME = "/";
  const STILL_LOOKING_MS = 10000;
  const REFRESH_AGAIN_MS = 2000;

  const eventsScript = document.currentScript.dataset.eventsScript;
  /** By name: { element, shown (the JSON of what is drawn), waiting (newer data, while a menu in it is open) }. */
  const liveParts = new Map();
  let texts = {};
  let version = null;
  let hasStopped = false;
  let isRefreshing = false;
  let isRefreshWanted = false;
  let refreshAgainTimer = null;
  let cover = null;
  let coverKind = null;
  let usualTitle = "";
  let tellWorker = function () {};
  const chatListeners = [];

  function tellChat(task) {
    chatListeners.forEach(function (listener) {
      listener(task);
    });
  }

  function isLooking() {
    return document.visibilityState === "visible" && document.hasFocus();
  }

  function addLivePart(element, data) {
    liveParts.set(data.name, { element: element, shown: JSON.stringify(data.part), waiting: null });
  }

  /** What a button or link is for. Two rows' buttons do the same to different tasks, so what they send counts too. */
  function identityOf(element) {
    const data = wfm.dataOf(element) || {};

    return JSON.stringify([element.getAttribute("href"), element.dataset.action, element.dataset.hook, data.send]);
  }

  /** Gives the focus back to the same button or link after a redraw; when it is gone, nothing gets the focus. */
  function focusAgain(container, identity) {
    const same = Array.from(container.querySelectorAll("a, button")).find(function (element) {
      return identityOf(element) === identity;
    });
    if (same) {
      same.focus();
    }
  }

  function drawPart(livePart, data) {
    const json = JSON.stringify(data);
    if (json === livePart.shown) {
      livePart.waiting = null;

      return;
    }
    if (livePart.element.querySelector(OPEN_MENU_SELECTOR)) {
      livePart.waiting = data;

      return;
    }
    const focused = document.activeElement;
    const focusedIdentity = focused && livePart.element.contains(focused) ? identityOf(focused) : null;
    wfm.render(livePart.element, data);
    livePart.shown = json;
    livePart.waiting = null;
    if (focusedIdentity) {
      focusAgain(livePart.element, focusedIdentity);
    }
  }

  function drawWaiting() {
    window.setTimeout(function () {
      liveParts.forEach(function (livePart) {
        if (livePart.waiting) {
          drawPart(livePart, livePart.waiting);
        }
      });
    });
  }

  /** Redraws the live parts that changed. parts: their new data by name. */
  function drawLiveParts(parts) {
    Object.keys(parts).forEach(function (name) {
      if (liveParts.has(name)) {
        drawPart(liveParts.get(name), parts[name]);
      }
    });
  }

  /** Asks for the page's live parts as they are now, and redraws those that changed. */
  async function refreshLiveParts() {
    if (!liveParts.size || hasStopped) {
      return;
    }
    if (isRefreshing) {
      isRefreshWanted = true;

      return;
    }
    isRefreshing = true;
    try {
      const answer = await wfm.post(PARTS_URL, { path: window.location.pathname, looking: isLooking() });
      if (answer.go) {
        window.location.assign(answer.go);

        return;
      }
      drawLiveParts(answer.parts);
    } catch (error) {
      console.error(error);
      const willRefreshOnReturn = cover !== null;
      if (!willRefreshOnReturn) {
        window.clearTimeout(refreshAgainTimer);
        refreshAgainTimer = window.setTimeout(refreshLiveParts, REFRESH_AGAIN_MS);
      }
    } finally {
      isRefreshing = false;
      if (isRefreshWanted) {
        isRefreshWanted = false;
        refreshLiveParts();
      }
    }
  }

  /** Shows a part on top of the page. When it hides the page, the page stays as it was, with everything typed in it. */
  function showCover(kind, part, hidesPage) {
    if (coverKind === kind) {
      return;
    }
    hideCover();
    cover = document.createElement("div");
    document.body.append(cover);
    wfm.render(cover, part);
    coverKind = kind;
    document.getElementById(APP_ID).hidden = hidesPage;
    if (hidesPage) {
      wfm.closeDialog();
      document.title = texts.stoppedTitle;
    }
  }

  function hideCover() {
    if (!cover) {
      return;
    }
    cover.remove();
    cover = null;
    coverKind = null;
    document.getElementById(APP_ID).hidden = false;
    document.title = usualTitle;
  }

  function onConnected(message) {
    const isNewVersion = version !== null && version !== message.version;
    version = message.version;
    if (isNewVersion || hasStopped) {
      window.location.reload();

      return;
    }
    hideCover();
    refreshLiveParts();
    tellChat(null);
  }

  function showNotices(notices) {
    if (!("Notification" in window) || Notification.permission !== "granted") {
      return;
    }
    const isOne = notices.length === 1;
    const title = isOne ? notices[0].title : texts.severalNotices.replace("{count}", notices.length);
    const url = isOne ? notices[0].url : HOME;
    try {
      const notification = new Notification(title, {
        body: isOne ? notices[0].text : "",
        tag: isOne ? notices[0].task : SEVERAL_NOTICES_TAG,
        renotify: true
      });
      notification.addEventListener("click", function () {
        notification.close();
        window.focus();
        if (window.location.pathname !== url) {
          window.location.assign(url);
        }
      });
    } catch (error) {
      console.error(error);
    }
  }

  function onMessage(message) {
    if (message.kind === "connected") {
      onConnected(message);
    } else if (message.kind === "tasks" || message.kind === "health") {
      refreshLiveParts();
    } else if (message.kind === "chat") {
      tellChat(message.task);
    } else if (message.kind === "lost" && !hasStopped) {
      if (message.lostForMs >= NOT_RUNNING_AFTER_MS) {
        showCover("notRunning", texts.notRunningPage, true);
      } else if (message.lostForMs >= SHOW_LOST_AFTER_MS) {
        showCover("lost", texts.lostNotice, false);
      }
    } else if (message.kind === "stopped") {
      showCover("stopped", texts.stoppedPage, true);
      hasStopped = true;
    } else if (message.kind === "loggedOut") {
      showCover("loggedOut", texts.notLoggedInPage, true);
    } else if (message.kind === "notices") {
      tellWorker({ kind: "shown", number: message.number });
      showNotices(message.notices);
    }
  }

  function listen() {
    if (!window.SharedWorker) {
      window.wfmEvents.listen(true, function (message) {
        onMessage(message);
        if (message.notice && !isLooking()) {
          showNotices([message.notice]);
        }
      });

      return;
    }
    const worker = new SharedWorker(eventsScript, { name: WORKER_NAME });
    worker.addEventListener("error", function (event) {
      console.error("The events script failed", event.message);
    });
    worker.port.onmessage = function (event) {
      onMessage(event.data);
    };
    tellWorker = function (message) {
      worker.port.postMessage(message);
    };
    window.addEventListener("pagehide", function () {
      tellWorker({ kind: "bye" });
      tellWorker = function () {};
    });
  }

  function onLookingChanged() {
    const isLookingNow = isLooking();
    tellWorker({ kind: "looking", isLooking: isLookingNow });
    if (isLookingNow) {
      refreshLiveParts();
    }
  }

  /** Starts listening, on a page that has something live. */
  function startLive(pageTexts) {
    texts = pageTexts;
    usualTitle = document.title;
    if (!liveParts.size) {
      return;
    }
    listen();
    tellWorker({ kind: "looking", isLooking: isLooking() });
    window.setInterval(function () {
      if (isLooking()) {
        tellWorker({ kind: "looking", isLooking: true });
      }
    }, STILL_LOOKING_MS);
    window.addEventListener("focus", onLookingChanged);
    window.addEventListener("blur", onLookingChanged);
    document.addEventListener("visibilitychange", onLookingChanged);
    document.addEventListener("click", drawWaiting);
    document.addEventListener("keyup", drawWaiting);
  }

  /** listener gets the id of a task whose chat changed, null when any chat may have. */
  function onChatChanged(listener) {
    chatListeners.push(listener);
  }

  Object.assign(window.wfm, {
    drawLiveParts: drawLiveParts,
    onChatChanged: onChatChanged,
    addLivePart: addLivePart,
    refreshLiveParts: refreshLiveParts,
    startLive: startLive
  });
}());
