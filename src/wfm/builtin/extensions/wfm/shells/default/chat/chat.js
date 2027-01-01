/* A chat's behavior: asks only for the entries that are new or changed and draws just those, loads older ones on the way
 * up, stays at the newest end unless the user scrolls up, and counts the seconds of what runs. */
(function () {
  "use strict";

  const CHAT_URL = "/api/chat";
  /** How far from the end the chat still counts as being at its end. */
  const NEAR_END_PX = 60;
  const LOAD_OLDER_PX = 600;
  const TICK_MS = 1000;
  const TRY_AGAIN_MS = 2000;
  const SECONDS_IN_MINUTE = 60;
  const MINUTES_IN_HOUR = 60;
  const OPEN_MENU = ".dropdown.is-open, dialog[open], [data-hook='suggestions'] > *";

  function timeText(times, since) {
    const seconds = Math.max(0, Math.floor(Date.now() / 1000 - since));
    const minutes = Math.floor(seconds / SECONDS_IN_MINUTE);
    const hours = Math.floor(minutes / MINUTES_IN_HOUR);
    const pattern = hours ? times.hours : minutes ? times.minutes : times.seconds;

    return pattern.replace("{hours}", hours)
      .replace("{minutes}", hours ? minutes % MINUTES_IN_HOUR : minutes)
      .replace("{seconds}", seconds % SECONDS_IN_MINUTE);
  }

  function createChat(root, data) {
    const scroll = root.querySelector("[data-hook='scroll']");
    const content = root.querySelector("[data-hook='content']");
    const log = root.querySelector("[data-hook='log']");
    const jump = root.querySelector("[data-hook='jump-slot']");
    const opened = new Set();
    let start = data.start;
    let revision = data.revision;
    let first = data.first;
    let isAtEnd = true;
    let lastTop = 0;
    let isAsking = false;
    let isAskingWanted = false;
    let isLoadingOlder = false;
    let tryAgainTimer = null;

    function ask(question) {
      return wfm.post(CHAT_URL, Object.assign({ task: data.task, opened: Array.from(opened) }, question));
    }

    function tick() {
      root.querySelectorAll("[data-since]").forEach(function (element) {
        element.textContent = timeText(data.times, Number(element.dataset.since));
      });
    }

    function toEnd() {
      scroll.scrollTop = scroll.scrollHeight;
    }

    function entry(number) {
      return log.querySelector("[data-number='" + number + "']");
    }

    /** Draws a new entry at the end, or a changed one in its place, still unfolded if it was. */
    function draw(item) {
      const shown = entry(item.number);
      if (!shown) {
        wfm.append(log, item);
        isAtEnd = isAtEnd || Boolean(item.sent);

        return;
      }
      const details = shown.querySelector("details");
      const isOpen = details !== null && details.open;
      const drawn = wfm.replace(shown, item);
      if (isOpen && drawn.querySelector("details")) {
        drawn.querySelector("details").open = true;
      }
    }

    /** Only one question at a time is on its way; news that comes meanwhile is asked for right after. */
    async function refresh() {
      if (isAsking) {
        isAskingWanted = true;

        return;
      }
      isAsking = true;
      try {
        const answer = await ask({ start: start, revision: revision, first: first });
        start = answer.start;
        revision = answer.revision;
        answer.items.forEach(draw);
        wfm.drawLiveParts(answer.parts);
        tick();
      } catch (error) {
        console.error(error);
        window.clearTimeout(tryAgainTimer);
        tryAgainTimer = window.setTimeout(refresh, TRY_AGAIN_MS);
      } finally {
        isAsking = false;
        if (isAskingWanted) {
          isAskingWanted = false;
          refresh();
        }
      }
    }

    async function loadOlder() {
      if (isLoadingOlder || first === 0) {
        return;
      }
      isLoadingOlder = true;
      try {
        const answer = await ask({ before: first });
        const fromEnd = scroll.scrollHeight - scroll.scrollTop;
        answer.items.reverse().forEach(function (item) {
          wfm.prepend(log, item);
        });
        scroll.scrollTop = scroll.scrollHeight - fromEnd;
        first = answer.items.length ? answer.items[answer.items.length - 1].number : 0;
        tick();
      } catch (error) {
        console.error(error);
      } finally {
        isLoadingOlder = false;
      }
    }

    async function toggleRest(number) {
      const wasOpened = opened.delete(number);
      if (!wasOpened) {
        opened.add(number);
      }
      try {
        const answer = await ask({ only: number });
        isAtEnd = false;
        answer.items.forEach(draw);
        onScroll();
      } catch (error) {
        wfm.showError(error);
      }
    }

    /** Only a move up leaves the end: an entry may also have grown since the last move down. */
    function onScroll() {
      const isNearEnd = scroll.scrollHeight - scroll.scrollTop - scroll.clientHeight < NEAR_END_PX;
      const hasMovedUp = scroll.scrollTop < lastTop;
      isAtEnd = isNearEnd || (isAtEnd && !hasMovedUp);
      lastTop = scroll.scrollTop;
      jump.hidden = isAtEnd;
      if (scroll.scrollTop < LOAD_OLDER_PX) {
        loadOlder();
      }
    }

    function onClick(event) {
      const more = event.target.closest("[data-hook='more']");
      if (more) {
        toggleRest(Number(more.closest("[data-number]").dataset.number));
      } else if (event.target.closest("[data-hook='jump']")) {
        toEnd();
      }
    }

    function onKey(event) {
      const stop = root.querySelector("[data-hook='stop']");
      if (event.key === "Escape" && stop && !document.querySelector(OPEN_MENU)) {
        stop.click();
      }
    }

    const sizes = new ResizeObserver(function () {
      if (isAtEnd) {
        toEnd();
      }
    });
    sizes.observe(scroll);
    sizes.observe(content);
    scroll.addEventListener("scroll", onScroll);
    root.addEventListener("click", onClick);
    document.addEventListener("keydown", onKey, true);
    wfm.onChatChanged(function (task) {
      if (task === null || task === data.task) {
        refresh();
      }
    });
    window.setInterval(tick, TICK_MS);
    tick();
    toEnd();
  }

  wfm.behavior(document.currentScript, {
    mounted: createChat
  });
}());
