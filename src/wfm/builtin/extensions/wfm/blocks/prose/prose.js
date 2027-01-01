/* Builds what the AI wrote from the server's tree (core/markdown.py). Only the elements listed here can appear, and
 * every text goes in as text, so nothing the AI writes can become markup. */
(function () {
  "use strict";

  const ELEMENTS = ["p", "h2", "h3", "h4", "ul", "ol", "li", "pre", "code", "blockquote", "hr", "table", "thead", "tbody",
    "tr", "th", "td", "strong", "em", "del", "a"];
  const WEB_LINK = /^https?:\/\//i;

  function build(parent, nodes) {
    nodes.forEach(function (node) {
      if (typeof node === "string") {
        parent.append(node);

        return;
      }
      const name = node[0];
      if (!ELEMENTS.includes(name)) {
        console.error("The text holds an unknown element " + name);

        return;
      }
      const element = document.createElement(name);
      if (name === "a" && WEB_LINK.test(node[2])) {
        element.href = node[2];
        element.target = "_blank";
        element.rel = "noopener noreferrer";
      }
      build(element, node[1]);
      parent.append(element);
    });
  }

  wfm.behavior(document.currentScript, {
    mounted: function (element, data) {
      build(element, data.nodes);
    }
  });
}());
