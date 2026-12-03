/*
 * The hub module's own parts: the home page. Look: modules/hub/hub.css.
 * An example of a module adding templates under its own prefix ("hub.").
 */
(function () {
  "use strict";

  const html = wfm.html;
  const icon = wfm.icon;

  /**
   * The list on the left of the home page: "New task", then the project's tasks and merge requests.
   * groups  as in blocks.task-list
   */
  wfm.define("hub.rail", function (part) {
    return html`
      <a class="pill pill-primary new-task" href="#">${icon("plus")}<span>New task</span></a>
      ${wfm.use("blocks.task-list", { groups: part.groups })}`;
  });

  /**
   * The start box in the middle of the home page.
   * options      the choices under the text, for example "Workflow: Auto"
   * quickStarts  ready starts under the box, for example "Fix a bug"
   */
  wfm.define("hub.start", function (part) {
    const options = (part.options || []).map(function (option) {
      return html`<button class="pill pill-quiet pill-small" type="button">${option}</button>`;
    });
    const quickStarts = (part.quickStarts || []).map(function (quickStart) {
      return html`<button class="pill pill-quiet pill-small" type="button">${quickStart}</button>`;
    });

    return html`
      <section class="start">
        <h1>${part.title}</h1>
        <div class="start-box">
          <label class="visually-hidden" for="start-text">Describe the task</label>
          <textarea class="start-text" id="start-text" rows="3" placeholder="${part.placeholder}"></textarea>
          <div class="start-options">
            ${options}
            <button class="pill pill-primary pill-small" type="button">Start</button>
          </div>
        </div>
        <div class="quick-starts">${quickStarts}</div>
      </section>`;
  });
}());
