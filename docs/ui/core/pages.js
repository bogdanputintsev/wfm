/*
 * Every design page and its states, in order. The design bar lists a page's states from here,
 * and X / C walk through all of them. Add a page here when it is drawn.
 */
window.ui.pages = [
  {
    file: "setup.html",
    title: "Setup",
    states: [
      { id: "", label: "1 Introduction and trust" },
      { id: "not-opened", label: "1 Not now, on the first project" },
      { id: "host", label: "2 Host picked from the remote" },
      { id: "host-unsupported", label: "2 Host not supported" },
      { id: "no-git", label: "2 Not a git repository" },
      { id: "ai", label: "3 AI" },
      { id: "ai-later", label: "3 AI, on a later project" },
      { id: "health", label: "4 Host login missing" },
      { id: "health-blocked", label: "4 Can't go on" },
      { id: "look", label: "5 Look and language" }
    ]
  },
  {
    file: "home.html",
    title: "Home",
    states: [
      { id: "", label: "Normal" },
      { id: "problems", label: "Problems" },
      { id: "notices", label: "Notices" },
      { id: "empty", label: "New project" }
    ]
  },
  {
    file: "task.html",
    title: "Task",
    states: [
      { id: "", label: "Running" },
      { id: "question", label: "Asks to run a command" },
      { id: "error", label: "Step failed" },
      { id: "diff", label: "Diff waits for you" },
      { id: "fixing", label: "Fixing your diff comments" },
      { id: "done", label: "Done" }
    ]
  },
  {
    file: "implement.html",
    title: "Implement",
    states: [
      { id: "", label: "Running, live" },
      { id: "scrolled", label: "Scrolled up to older work" },
      { id: "asked", label: "You asked, Claude keeps working" },
      { id: "helper", label: "A helper's own log" },
      { id: "question", label: "Asks to run a command" },
      { id: "listening", label: "Stopped, listens to you" },
      { id: "error", label: "Failed" },
      { id: "done", label: "Done, the diff waits" },
      { id: "fixing", label: "Fixing your diff comments" }
    ]
  },
  {
    file: "diff.html",
    title: "Diff",
    states: [
      { id: "", label: "Files (opens here)" },
      { id: "explain", label: "Explanation not asked yet" },
      { id: "brief", label: "Brief" },
      { id: "step", label: "A step with code" },
      { id: "finish", label: "Finish with comments (after Files)" },
      { id: "finish-empty", label: "Finish without comments (after the explanation)" }
    ]
  },
  {
    file: "review.html",
    title: "Review",
    states: [
      { id: "", label: "Files (opens here)" },
      { id: "explain", label: "Explanation not asked yet" },
      { id: "writing", label: "Being written, live" },
      { id: "brief", label: "Brief" },
      { id: "watch-out", label: "Watch out" },
      { id: "step", label: "A step with code" },
      { id: "finish-files", label: "Finish (after Files)" },
      { id: "finish", label: "Finish (after the explanation)" },
      { id: "published", label: "Published" }
    ]
  },
  {
    file: "settings.html",
    title: "Settings",
    states: [
      { id: "", label: "All projects › General" },
      { id: "notifications", label: "All projects › Notifications" },
      { id: "ai", label: "All projects › AI" },
      { id: "tools", label: "All projects › Tools" },
      { id: "workflows", label: "All projects › Workflows" },
      { id: "workflow-new", label: "All projects › Workflows › New workflow" },
      { id: "actions", label: "All projects › Actions" },
      { id: "extensions", label: "All projects › Extensions" },
      { id: "project", label: "This project › Project" },
      { id: "hosts", label: "This project › Git and hosts" },
      { id: "project-workflows", label: "This project › Workflows" },
      { id: "workflow-edit", label: "This project › Workflows › Edit workflow" },
      { id: "project-actions", label: "This project › Actions" },
      { id: "project-extensions", label: "This project › Extensions" }
    ]
  },
  {
    file: "stopped.html",
    title: "wfm is gone",
    states: [
      { id: "", label: "Not running (crashed), comes back by itself" },
      { id: "stopped", label: "After Stop wfm" },
      { id: "restarting", label: "Restarting" }
    ]
  }
];
