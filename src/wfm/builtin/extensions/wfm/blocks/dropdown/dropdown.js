/* A drop-down's behavior: opens a menu under its button; a pick follows the row's link or shows on the button.
 * A drop-down with a name sends the pick with an action, and says "wfm-picked" to the block around it.
 * A row with an action changes nothing here: the page shows the new value once the server has saved it. */
(function () {
  "use strict";

  const OPEN_CLASS = "is-open";
  const DROPDOWN_SELECTOR = "[data-hook='dropdown']";
  const BUTTON_SELECTOR = "[data-hook='dropdown-button']";
  const MENU_SELECTOR = "[data-hook='menu']";
  const ITEM_SELECTOR = "[data-hook='menu-item']";
  const PICKED_SELECTOR = "[data-hook='picked']";
  const LABEL_SELECTOR = "[data-hook='label']";
  const OPEN_KEYS = ["ArrowDown", "ArrowUp"];
  const PICK_KEYS = ["Enter", " "];

  function setOpen(dropdown, isOpen) {
    dropdown.classList.toggle(OPEN_CLASS, isOpen);
    dropdown.querySelector(BUTTON_SELECTOR).setAttribute("aria-expanded", isOpen ? "true" : "false");
  }

  function closeAll(except) {
    document.querySelectorAll(DROPDOWN_SELECTOR + "." + OPEN_CLASS).forEach(function (dropdown) {
      if (dropdown !== except) {
        setOpen(dropdown, false);
      }
    });
  }

  function choose(dropdown, item) {
    dropdown.querySelectorAll(ITEM_SELECTOR).forEach(function (other) {
      other.classList.toggle("is-current", other === item);
    });
    dropdown.querySelector(BUTTON_SELECTOR + " " + LABEL_SELECTOR).textContent = item.dataset.value;
    const picked = dropdown.querySelector(PICKED_SELECTOR);
    if (picked) {
      picked.value = item.dataset.pick || "";
      picked.dispatchEvent(new CustomEvent("wfm-picked", { bubbles: true }));
    }
  }

  function enabledItems(dropdown) {
    return Array.from(dropdown.querySelectorAll(ITEM_SELECTOR)).filter(function (item) {
      return item.getAttribute("aria-disabled") !== "true";
    });
  }

  function focusItem(dropdown, index) {
    const items = enabledItems(dropdown);
    if (items.length) {
      items[(index + items.length) % items.length].focus();
    }
  }

  function focusCurrentItem(dropdown) {
    const items = enabledItems(dropdown);
    const current = items.findIndex(function (item) {
      return item.classList.contains("is-current");
    });
    focusItem(dropdown, Math.max(current, 0));
  }

  function onClick(event) {
    const dropdown = event.currentTarget;
    if (event.target.closest(BUTTON_SELECTOR)) {
      const willOpen = !dropdown.classList.contains(OPEN_CLASS);
      closeAll(dropdown);
      setOpen(dropdown, willOpen);
      const isFromKeyboard = event.detail === 0;
      if (willOpen && isFromKeyboard) {
        focusCurrentItem(dropdown);
      }

      return;
    }
    const item = event.target.closest(ITEM_SELECTOR);
    if (!item || item.getAttribute("aria-disabled") === "true") {
      return;
    }
    if (item.dataset.href) {
      window.location.href = item.dataset.href;

      return;
    }
    if (dropdown.dataset.choose !== undefined && !item.dataset.action) {
      choose(dropdown, item);
    }
    setOpen(dropdown, false);
  }

  function onKeyDown(event) {
    const dropdown = event.currentTarget;
    const isOpen = dropdown.classList.contains(OPEN_CLASS);
    if (!isOpen) {
      if (OPEN_KEYS.includes(event.key) && event.target.closest(BUTTON_SELECTOR)) {
        event.preventDefault();
        closeAll(dropdown);
        setOpen(dropdown, true);
        focusCurrentItem(dropdown);
      }

      return;
    }
    const items = enabledItems(dropdown);
    const index = items.indexOf(document.activeElement);
    if (event.key === "ArrowDown") {
      event.preventDefault();
      focusItem(dropdown, index + 1);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      focusItem(dropdown, index < 0 ? -1 : index - 1);
    } else if (event.key === "Home") {
      event.preventDefault();
      focusItem(dropdown, 0);
    } else if (event.key === "End") {
      event.preventDefault();
      focusItem(dropdown, -1);
    } else if (PICK_KEYS.includes(event.key) && index >= 0) {
      event.preventDefault();
      items[index].click();
      dropdown.querySelector(BUTTON_SELECTOR).focus();
    } else if (event.key === "Escape") {
      setOpen(dropdown, false);
      dropdown.querySelector(BUTTON_SELECTOR).focus();
    } else if (event.key === "Tab") {
      setOpen(dropdown, false);
    }
  }

  document.addEventListener("click", function (event) {
    closeAll(event.target.closest(DROPDOWN_SELECTOR));
  });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      closeAll(null);
    }
  });

  wfm.behavior(document.currentScript, {
    mounted: function (dropdown, data) {
      dropdown.querySelector(MENU_SELECTOR).style.width = data.width + "px";
      if (data.choose) {
        dropdown.dataset.choose = "";
      }
      dropdown.addEventListener("click", onClick);
      dropdown.addEventListener("keydown", onKeyDown);
    }
  });
}());
