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
      { id: "actions-reading", label: "5 Actions being looked for" },
      { id: "actions", label: "5 Actions found in the project" },
      { id: "actions-none", label: "5 No actions found" },
      { id: "look", label: "6 Look, language and notifications" }
    ]
  },
  {
    file: "home.html",
    title: "Home",
    states: [
      { id: "", label: "Normal" },
      { id: "problems", label: "Problems" },
      { id: "notices", label: "Notices" },
      { id: "empty", label: "No chats yet" }
    ]
  },
  {
    file: "start-chat.html",
    title: "From Home to the chat",
    states: [
      { id: "", label: "Plays by itself (R plays it again)" }
    ]
  },
  {
    file: "chat.html",
    title: "Chat",
    states: [
      { id: "", label: "Works" },
      { id: "answered", label: "Answered, waits for your reply" },
      { id: "command", label: "Asks to run a command" },
      { id: "questions", label: "Asks you questions" },
      { id: "plan", label: "Shows a plan to approve" },
      { id: "codex-plan", label: "Codex shows a plan to approve" },
      { id: "commands", label: "You type /" },
      { id: "files", label: "You type @" },
      { id: "refused", label: "A command that can't work here" },
      { id: "background", label: "Answered, a command still runs" },
      { id: "restart", label: "You add a project while a command runs" },
      { id: "changes", label: "What it changed, in a worktree" },
      { id: "close", label: "You close a chat in a worktree" },
      { id: "close-folder", label: "You close a chat in the project folder" },
      { id: "same-folder", label: "Another chat changes files here too" },
      { id: "limit", label: "Paused: Claude's limit is used up" },
      { id: "codex", label: "Codex goes on" },
      { id: "long", label: "A long chat, summarized" },
      { id: "offer", label: "Later: starts a workflow" },
      { id: "lead", label: "Later: leads the work itself" }
    ]
  },
  {
    file: "task.html",
    title: "Task",
    states: [
      { id: "busy", label: "Started from Home, the folder is busy" },
      { id: "chat", label: "Auto chat started a workflow, the folder is busy" },
      { id: "", label: "Running" },
      { id: "question", label: "Asks to run a command" },
      { id: "listening", label: "Stopped, listens to you" },
      { id: "error", label: "Step failed" },
      { id: "restarted", label: "Stopped when wfm restarted" },
      { id: "asks-you", label: "Asks you to do something" },
      { id: "diff", label: "Diff waits for you" },
      { id: "fixing", label: "Fixing your diff comments" },
      { id: "done", label: "Done, in its own worktree" },
      { id: "done-folder", label: "Done, in the project folder" },
      { id: "lead", label: "Led by the Auto chat: 4 steps at the same time" },
      { id: "lead-asks", label: "Led by the Auto chat: the lead asks you" }
    ]
  },
  {
    file: "implement.html",
    title: "A custom step: Fix",
    states: [
      { id: "", label: "Running, live" },
      { id: "scrolled", label: "Scrolled up to older work" },
      { id: "asked", label: "You asked, Claude keeps working" },
      { id: "helper", label: "A helper's own log" },
      { id: "question", label: "Asks to run a command" },
      { id: "listening", label: "Stopped, listens to you" },
      { id: "error", label: "Failed" },
      { id: "limit", label: "Paused: the AI's usage limit" },
      { id: "login", label: "Paused: the login expired" },
      { id: "asks-you", label: "Asks you to do something" },
      { id: "questions", label: "Asks you questions" },
      { id: "done", label: "Done, Try it yourself is next" },
      { id: "fixing-try", label: "Fixing what you found in Try it yourself" },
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
    file: "questions.html",
    title: "Questions",
    states: [
      { id: "", label: "Waits for your answers" },
      { id: "asked", label: "You asked about a question" },
      { id: "writing", label: "The questions are being written" }
    ]
  },
  {
    file: "try.html",
    title: "Try it yourself",
    states: [
      { id: "", label: "Waits for you" },
      { id: "writing", label: "What to try is being written" },
      { id: "broken", label: "Still broken, with your note" },
      { id: "again", label: "Round 2, after the fix" }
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
      { id: "new-code", label: "New code arrived (Files)" },
      { id: "finish-new-code", label: "Finish after new code" },
      { id: "published", label: "Published" }
    ]
  },
  {
    file: "settings.html",
    title: "Settings",
    states: [
      { id: "", label: "All projects › General" },
      { id: "notifications", label: "All projects › Notifications" },
      { id: "notifications-blocked", label: "All projects › Notifications, blocked by the browser" },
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
