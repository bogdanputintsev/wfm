/*
 * A button that opens a menu under it. Used by the project switcher and the start box's choices.
 *   button   the button's data (blocks/button); it gets the drop-down arrow
 *   items    [{ label, value, detail, icon, current, disabled, tip, dot, action, href, heading, separator }]
 *            value: what the button shows when this item is chosen (default: the label); href: the item leads to a page;
 *            current: a check mark; disabled: greyed, the tip says why; dot: something waits there;
 *            action: { icon, label } a small round button at the end of the row;
 *            check: a checkbox that is on (true) or off (false); a click turns it over and the menu stays open;
 *            danger: an item that destroys something, in red (Delete the task);
 *            heading: a group title instead of an item; separator: a thin line
 *   choose   picking an item makes it the current one and shows its label on the button
 *   up       the menu opens over the button (a box at the bottom of the page)
 *   align    "end" opens the menu aligned to the button's right edge
 *   width    the menu's width in px (default 300)
 *   stretch  the button and the menu take the full width and look like a form field (blocks/field's pick from a list)
 * Opens on click, closes on a second click, a click outside, Esc or a pick.
 */
(function () {
  "use strict";

  const html = ui.html;
  const DEFAULT_WIDTH_PX = 300;

  function menuItem(item) {
    if (item.separator) {
      return html`<li class="menu-separator" role="separator"></li>`;
    }
    if (item.heading) {
      return html`<li class="menu-heading small-heading">${item.heading}</li>`;
    }
    const classes = ["menu-item"];
    const isCheckbox = item.check !== undefined;
    if (item.current || item.check) {
      classes.push("is-current");
    }
    if (item.disabled) {
      classes.push("is-disabled");
    }
    if (item.danger) {
      classes.push("is-danger");
    }
    const tip = item.tip ? html` data-tip="${item.tip}"` : "";
    const lead = item.icon ? ui.icon(item.icon, "menu-item-icon") : html`<span class="menu-item-check">${ui.icon("check")}</span>`;
    const action = item.action
      ? ui.use("button", { label: item.action.label, icon: item.action.icon, iconOnly: true, small: true, attrs: html`data-menu-action` })
      : "";

    return html`
      <li class="${classes.join(" ")}" role="${isCheckbox ? "menuitemcheckbox" : "menuitem"}" tabindex="-1"${isCheckbox ? html` data-check aria-checked="${item.check ? "true" : "false"}"` : ""} data-value="${item.value || item.label}"${item.href ? html` data-href="${item.href}"` : ""} aria-disabled="${item.disabled ? "true" : "false"}"${tip}>
        ${lead}
        <span class="menu-item-text">
          <span class="menu-item-label">${item.label}${item.dot ? html`<span class="menu-item-dot" aria-label="waits for you"></span>` : ""}</span>
          ${item.detail ? html`<span class="menu-item-detail">${item.detail}</span>` : ""}
        </span>
        ${action}
      </li>`;
  }

  ui.define("dropdown", function (data) {
    const button = ui.use("button", Object.assign({}, data.button, { menu: true, attrs: html`data-dropdown-button` }));
    const items = (data.items || []).map(menuItem);
    const width = data.stretch ? "" : html` style="width: ${data.width || DEFAULT_WIDTH_PX}px"`;
    const classes = ["dropdown"];
    if (data.align === "end") {
      classes.push("is-end");
    }
    if (data.up) {
      classes.push("is-up");
    }
    if (data.stretch) {
      classes.push("is-stretch");
    }

    return html`
      <span class="${classes.join(" ")}"${data.choose ? html` data-choose` : ""}>
        ${button}
        <ul class="menu" role="menu"${width}>${items}</ul>
      </span>`;
  });

  // --- behavior (the mock's; the app has its own) ---

  function closeAll(except) {
    document.querySelectorAll(".dropdown.is-open").forEach(function (dropdown) {
      if (dropdown !== except) {
        dropdown.classList.remove("is-open");
        dropdown.querySelector("[data-dropdown-button]").setAttribute("aria-expanded", "false");
      }
    });
  }

  function choose(dropdown, item) {
    dropdown.querySelectorAll(".menu-item").forEach(function (other) {
      other.classList.toggle("is-current", other === item);
    });
    dropdown.querySelector("[data-dropdown-button] .button-label").textContent = item.dataset.value;
  }

  /** The button names everything that is checked; the last one can't be turned off. */
  function turnOver(dropdown, item) {
    const others = Array.from(dropdown.querySelectorAll("[data-check].is-current")).filter(function (other) {
      return other !== item;
    });
    if (!others.length) {
      return;
    }
    const isOn = item.classList.toggle("is-current");
    item.setAttribute("aria-checked", isOn ? "true" : "false");
    const names = Array.from(dropdown.querySelectorAll("[data-check].is-current")).map(function (checked) {
      return checked.dataset.value;
    });
    dropdown.querySelector("[data-dropdown-button] .button-label").textContent = names.join(", ");
  }

  document.addEventListener("click", function (event) {
    const button = event.target.closest("[data-dropdown-button]");
    const dropdown = event.target.closest(".dropdown");
    if (button) {
      const willOpen = !dropdown.classList.contains("is-open");
      closeAll(dropdown);
      dropdown.classList.toggle("is-open", willOpen);
      button.setAttribute("aria-expanded", willOpen ? "true" : "false");

      return;
    }
    const item = event.target.closest(".menu-item");
    if (item && dropdown && !event.target.closest("[data-menu-action]") && item.getAttribute("aria-disabled") !== "true") {
      if (item.dataset.href) {
        window.location.href = item.dataset.href;

        return;
      }
      if (item.hasAttribute("data-check")) {
        turnOver(dropdown, item);

        return;
      }
      if (dropdown.hasAttribute("data-choose")) {
        choose(dropdown, item);
      }
      closeAll();

      return;
    }
    if (!dropdown) {
      closeAll();
    }
  });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      closeAll();
    }
  });
}());
