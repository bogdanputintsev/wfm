/* The page runtime: draws the page data with the blocks' templates (docs/architecture/04-page.md), runs the blocks'
 * behaviors and sends actions to the server. */
(function () {
  "use strict";

  const PAGE_DATA_ID = "wfm-page";
  const DRAW_FAILED_ID = "wfm-draw-failed";
  const APP_ID = "app";
  const ACTION_URL = "/api/action";
  const ICON_PREFIX = "#fa-";
  const ICON_NAME = /^[a-z0-9-]+$/;
  const CLASS_NAME = /^[A-Za-z0-9_-]+$/;
  const CLASS_FIELD = /\{([A-Za-z0-9_.]+)\}/;
  const FORBIDDEN_ATTRIBUTE = /^(on|style$|srcdoc$)/i;
  const LINK_ATTRIBUTE = /(href|src|action)$/i;
  const SAFE_LINK = /^(https?:|mailto:)/i;
  const OTHER_SITE_PREFIX = "//";
  const IGNORED_IN_LINKS = /[\u0000-\u0020]/g;
  const SCHEME = /^[^/?#]*:/;
  const CONFIRM_HOOK = "confirm";
  const CLOSE_HOOK = "close";
  const DIALOG_HOOK = "dialog";
  const DIALOG_HOOKS = [CONFIRM_HOOK, CLOSE_HOOK, DIALOG_HOOK].map(function (name) {
    return "[data-hook='" + name + "']";
  }).join(", ");
  const COPY_RESULT_SHOWN_MS = 1500;
  const TOOLTIP_DELAY_MS = 350;
  const TOOLTIP_GAP_PX = 6;
  const TOOLTIP_EDGE_PX = 8;

  const templates = new Map();
  const behaviors = new Map();
  const elementData = new WeakMap();
  const FIELDS_SELECTOR = "[data-fields]";
  const FIELD_SELECTOR = "input[name]:enabled, textarea[name]:enabled, select[name]:enabled";
  const PICK_TYPES = ["radio", "checkbox"];
  let pageTexts = {};
  let openDialog = null;

  function valueAt(data, path) {
    if (path === ".") {
      return data;
    }

    return path.split(".").reduce(function (value, key) {
      return value === null || value === undefined ? undefined : value[key];
    }, data);
  }

  function isSet(value) {
    if (Array.isArray(value)) {
      return value.length > 0;
    }

    return value !== null && value !== undefined && value !== false && value !== "";
  }

  function holds(data, condition) {
    const isNegated = condition.startsWith("!");
    const value = valueAt(data, isNegated ? condition.slice(1) : condition);

    return isNegated ? !isSet(value) : isSet(value);
  }

  /** "a: x; b: y" as [["a", "x"], ["b", "y"]]; an entry without ":" has an empty field. */
  function entries(text) {
    return text.split(";").map(function (entry) {
      return entry.trim();
    }).filter(Boolean).map(function (entry) {
      const colon = entry.indexOf(":");

      return colon < 0 ? [entry, ""] : [entry.slice(0, colon).trim(), entry.slice(colon + 1).trim()];
    });
  }

  function isSafeLink(text) {
    const trimmed = text.replace(IGNORED_IN_LINKS, "").replace(/\\/g, "/");
    if (trimmed.startsWith(OTHER_SITE_PREFIX)) {
      return false;
    }

    return SAFE_LINK.test(trimmed) || !SCHEME.test(trimmed);
  }

  function fillAttributes(element, data, blockName) {
    const attributeText = element.getAttribute("data-attr");
    if (attributeText !== null) {
      element.removeAttribute("data-attr");
      entries(attributeText).forEach(function (entry) {
        const name = entry[0];
        const value = valueAt(data, entry[1]);
        if (FORBIDDEN_ATTRIBUTE.test(name)) {
          throw new Error(blockName + ": the data may not set the attribute " + name);
        }
        if (!isSet(value)) {
          element.removeAttribute(name);
        } else if (value === true) {
          element.setAttribute(name, "");
        } else if (LINK_ATTRIBUTE.test(name) && !isSafeLink(String(value))) {
          console.error(blockName + ": refused the link in " + name);
        } else {
          element.setAttribute(name, String(value));
        }
      });
    }

    const classText = element.getAttribute("data-class");
    if (classText !== null) {
      element.removeAttribute("data-class");
      entries(classText).forEach(function (entry) {
        const fieldInName = CLASS_FIELD.exec(entry[0]);
        if (fieldInName) {
          const value = valueAt(data, fieldInName[1]);
          const className = isSet(value) ? entry[0].replace(CLASS_FIELD, String(value)) : "";
          if (CLASS_NAME.test(className)) {
            element.classList.add(className);
          }

          return;
        }
        element.classList.toggle(entry[0], holds(data, entry[1]));
      });
    }

    const iconField = element.getAttribute("data-icon");
    if (iconField !== null) {
      element.removeAttribute("data-icon");
      const icon = valueAt(data, iconField);
      if (typeof icon === "string" && ICON_NAME.test(icon)) {
        element.setAttribute("href", ICON_PREFIX + icon);
      }
    }
  }

  function fillChildren(parent, data, context) {
    Array.from(parent.children).forEach(function (child) {
      fillElement(child, data, context);
    });
  }

  function fillElement(element, data, context) {
    const isTemplate = element.tagName === "TEMPLATE";

    const eachField = element.getAttribute("data-each");
    if (eachField !== null) {
      const items = valueAt(data, eachField) || [];
      items.forEach(function (item) {
        if (isTemplate) {
          const content = element.content.cloneNode(true);
          fillChildren(content, item, context);
          element.before(content);

          return;
        }
        const copy = element.cloneNode(true);
        copy.removeAttribute("data-each");
        element.before(copy);
        fillElement(copy, item, context);
      });
      element.remove();

      return;
    }

    const condition = element.getAttribute("data-if");
    if (condition !== null) {
      if (!holds(data, condition)) {
        element.remove();

        return;
      }
      element.removeAttribute("data-if");
    }
    if (isTemplate) {
      const templatePartField = element.getAttribute("data-part");
      if (templatePartField !== null) {
        element.replaceWith(drawParts(valueAt(data, templatePartField), context.mounts));

        return;
      }
      const content = element.content.cloneNode(true);
      fillChildren(content, data, context);
      element.replaceWith(content);

      return;
    }

    fillAttributes(element, data, context.blockName);

    const textField = element.getAttribute("data-text");
    const partField = element.getAttribute("data-part");
    if (textField !== null) {
      element.removeAttribute("data-text");
      const text = valueAt(data, textField);
      element.textContent = isSet(text) ? String(text) : "";
    } else if (partField !== null) {
      element.removeAttribute("data-part");
      element.replaceChildren(drawParts(valueAt(data, partField), context.mounts));
    } else {
      fillChildren(element, data, context);
    }

    if (element.hasAttribute("data-action")) {
      elementData.set(element, data);
    }
    if (element.hasAttribute("data-behavior")) {
      if (!element.getAttribute("data-behavior")) {
        element.setAttribute("data-behavior", context.blockName);
      }
      context.mounts.push({ element: element, data: data });
    }
  }

  function drawPart(part, mounts) {
    const template = templates.get(part.template);
    if (!template) {
      throw new Error("No block named " + part.template);
    }
    const content = template.content.cloneNode(true);
    fillChildren(content, part, { blockName: part.template, mounts: mounts });

    return content;
  }

  function drawParts(value, mounts) {
    const fragment = document.createDocumentFragment();
    const list = Array.isArray(value) ? value : [value];
    list.filter(Boolean).forEach(function (part) {
      fragment.append(drawPart(part, mounts));
    });

    return fragment;
  }

  function behaviorOf(element) {
    return behaviors.get(element.getAttribute("data-behavior"));
  }

  function mountAll(mounts) {
    mounts.forEach(function (mount) {
      elementData.set(mount.element, mount.data);
      const behavior = behaviorOf(mount.element);
      if (!behavior) {
        console.error("No behavior registered for " + mount.element.getAttribute("data-behavior"));
      } else if (behavior.mounted) {
        behavior.mounted(mount.element, mount.data);
      }
    });
  }

  function removeAll(container) {
    container.querySelectorAll("[data-behavior]").forEach(function (element) {
      const behavior = behaviorOf(element);
      if (behavior && behavior.removed) {
        behavior.removed(element, elementData.get(element));
      }
    });
  }

  /** Draws a part (or a list of parts) into a container, replacing what was there. */
  function render(container, value) {
    const mounts = [];
    const content = drawParts(value, mounts);
    removeAll(container);
    container.replaceChildren(content);
    mountAll(mounts);
  }

  /** Draws a part and lets place put it on the page; returns its first element. */
  function drawInto(part, place) {
    const mounts = [];
    const content = drawParts(part, mounts);
    const first = content.firstElementChild;
    place(content);
    mountAll(mounts);

    return first;
  }

  /** Adds a part after the last child of a container; returns its first element. */
  function append(container, part) {
    return drawInto(part, function (content) {
      container.append(content);
    });
  }

  /** Adds a part before the first child of a container; returns its first element. */
  function prepend(container, part) {
    return drawInto(part, function (content) {
      container.prepend(content);
    });
  }

  /** Draws a part in the place of an element; returns its first element. */
  function replace(element, part) {
    return drawInto(part, function (content) {
      removeAll(element);
      element.replaceWith(content);
    });
  }

  /** Copies the text and shows on the button whether it worked. tips: { copiedTip, copyFailedTip }. */
  async function copyText(button, text, tips) {
    const icon = button.querySelector("use");
    const usualTip = button.dataset.tip;
    let resultIcon = "check";
    let resultTip = tips.copiedTip;
    try {
      await navigator.clipboard.writeText(text);
    } catch (error) {
      console.error(error);
      resultIcon = "xmark";
      resultTip = tips.copyFailedTip;
    }
    button.disabled = true;
    icon.setAttribute("href", ICON_PREFIX + resultIcon);
    button.dataset.tip = resultTip;
    window.setTimeout(function () {
      button.disabled = false;
      icon.setAttribute("href", ICON_PREFIX + "copy");
      button.dataset.tip = usualTip;
    }, COPY_RESULT_SHOWN_MS);
  }

  function behavior(script, definition) {
    behaviors.set(script.dataset.block, definition);
  }

  /** Shows a dialog part; resolves true when its confirm button is pressed, false when it is closed. */
  function showDialog(part) {
    closeDialog(false);
    const dialog = append(document.body, part);
    dialog.showModal();
    const closeButton = dialog.querySelector("[data-hook='" + CLOSE_HOOK + "']");
    if (closeButton) {
      closeButton.focus();
    }

    return new Promise(function (resolve) {
      openDialog = { element: dialog, resolve: resolve };
    });
  }

  function closeDialog(confirmed) {
    if (!openDialog) {
      return;
    }
    const closing = openDialog;
    openDialog = null;
    removeAll(closing.element);
    closing.element.close();
    closing.element.remove();
    closing.resolve(confirmed);
  }

  document.addEventListener("click", function (event) {
    if (!openDialog) {
      return;
    }
    const hook = event.target.closest(DIALOG_HOOKS);
    if (!hook || !openDialog.element.contains(hook)) {
      return;
    }
    const hookName = hook.dataset.hook;
    if (hookName === CONFIRM_HOOK) {
      closeDialog(true);
    } else if (hookName === CLOSE_HOOK || (hookName === DIALOG_HOOK && event.target === hook)) {
      closeDialog(false);
    }
  });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      closeDialog(false);
    }
  });

  /** Asks the server; throws an Error with a sentence for the user when that fails. isAboutText: it is about what they
   * wrote in the message box. isAnswer: wfm said no, so asking again doesn't help. */
  async function post(url, body) {
    let response;
    try {
      response = await fetch(url, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body)
      });
    } catch (error) {
      console.error(error);
      throw new Error(pageTexts.notAnswering);
    }
    const answer = await response.json().catch(function (error) {
      console.error(error);

      return {};
    });
    if (!response.ok) {
      const error = new Error(answer.error || pageTexts.failed.replace("{status}", response.status));
      error.isAboutText = answer.aboutText === true;
      error.isAnswer = true;
      throw error;
    }

    return answer;
  }

  /** Only the part after "#" differs, so the page stays. */
  function staysOnPage(address) {
    const target = new URL(address, window.location.href);

    return target.hash !== "" && target.pathname === window.location.pathname;
  }

  /** Sends an action to the server and shows its answer. */
  async function sendAction(name, data) {
    const answer = await post(ACTION_URL, { name: name, data: data || {} });
    if (answer.go) {
      window.location.assign(answer.go);
    } else if (answer.reload) {
      window.location.reload();
    } else if (answer.page) {
      render(document.getElementById(APP_ID), answer.page);
    } else {
      wfm.refreshLiveParts();
    }
    if (answer.title) {
      document.title = answer.title;
    }

    return answer;
  }

  /** What an action sends: the values of the named fields around the button, then the button's own "send" values.
   * Radio buttons and check boxes send a list of what is picked. */
  function actionData(button, data) {
    const values = {};
    const fields = button.closest(FIELDS_SELECTOR);
    if (fields) {
      fields.querySelectorAll(FIELD_SELECTOR).forEach(function (field) {
        if (!PICK_TYPES.includes(field.type)) {
          values[field.name] = field.value;
        } else if (field.checked) {
          values[field.name] = (values[field.name] || []).concat(field.value);
        }
      });
    }

    return Object.assign(values, data.send || {});
  }

  function showError(error) {
    console.error(error);
    showDialog(Object.assign({}, pageTexts.errorDialog, { text: error.message }));
  }

  document.addEventListener("click", async function (event) {
    const button = event.target.closest("[data-action]");
    if (!button || button.disabled || button.getAttribute("aria-disabled") === "true") {
      return;
    }
    let isLeaving = false;
    try {
      const data = elementData.get(button) || {};
      if (!data.confirm || await showDialog(data.confirm)) {
        button.disabled = true;
        const answer = await sendAction(button.dataset.action, actionData(button, data));
        isLeaving = Boolean(answer.reload || answer.go && !staysOnPage(answer.go));
      }
    } catch (error) {
      const refused = new CustomEvent("wfm-refused", { bubbles: true, cancelable: true, detail: error });
      if (button.dispatchEvent(refused)) {
        showError(error);
      }
    } finally {
      button.disabled = isLeaving;
    }
  });

  window.addEventListener("pageshow", function (event) {
    if (event.persisted) {
      window.location.reload();
    }
  });

  const tooltip = document.createElement("div");
  tooltip.className = "tooltip";
  tooltip.setAttribute("role", "tooltip");
  let tooltipTimer = null;

  function placeTooltip(target) {
    const box = target.getBoundingClientRect();
    const tipBox = tooltip.getBoundingClientRect();
    let top = box.bottom + TOOLTIP_GAP_PX;
    if (top + tipBox.height > window.innerHeight - TOOLTIP_EDGE_PX) {
      top = box.top - tipBox.height - TOOLTIP_GAP_PX;
    }
    let left = box.left + box.width / 2 - tipBox.width / 2;
    left = Math.max(TOOLTIP_EDGE_PX, Math.min(left, window.innerWidth - tipBox.width - TOOLTIP_EDGE_PX));
    tooltip.style.top = top + "px";
    tooltip.style.left = left + "px";
  }

  function hideTooltip() {
    window.clearTimeout(tooltipTimer);
    tooltip.classList.remove("is-visible");
  }

  /** data-tip shows its text; data-tip-if-cut shows the element's own text, only when it is cut off. */
  function tipOf(target) {
    if (target.dataset.tip) {
      return target.dataset.tip;
    }

    return target.scrollWidth > target.clientWidth ? target.textContent.trim() : "";
  }

  document.addEventListener("mouseover", function (event) {
    const target = event.target.closest("[data-tip], [data-tip-if-cut]");
    const tip = target ? tipOf(target) : "";
    if (!tip) {
      hideTooltip();

      return;
    }
    window.clearTimeout(tooltipTimer);
    tooltipTimer = window.setTimeout(function () {
      tooltip.textContent = tip;
      placeTooltip(target);
      tooltip.classList.add("is-visible");
    }, TOOLTIP_DELAY_MS);
  });

  document.addEventListener("mousedown", hideTooltip);
  document.addEventListener("scroll", hideTooltip, true);

  function start() {
    document.querySelectorAll("template[data-block]").forEach(function (template) {
      templates.set(template.dataset.block, template);
    });
    document.body.append(tooltip);
    try {
      const pageData = JSON.parse(document.getElementById(PAGE_DATA_ID).textContent);
      pageTexts = pageData.texts;
      render(document.getElementById(APP_ID), pageData.page);
      wfm.startLive(pageTexts);
    } catch (error) {
      console.error(error);
      document.getElementById(DRAW_FAILED_ID).hidden = false;
    }
  }

  document.addEventListener("DOMContentLoaded", start);

  window.wfm = {
    behavior: behavior,
    sendAction: sendAction,
    post: post,
    render: render,
    append: append,
    prepend: prepend,
    replace: replace,
    showError: showError,
    copyText: copyText,
    closeDialog: function () {
      closeDialog(false);
    },
    dataOf: function (element) {
      return elementData.get(element);
    }
  };
}());
