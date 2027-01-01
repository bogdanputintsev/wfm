/*
 * Example data Home and the chat share: the history of all projects and the message box's choices. Design only.
 */
(function () {
  "use strict";

  const GROUP_OF_STATE = { "needs-you": "Needs you", failed: "Needs you", running: "Running", info: "Open" };

  /** One history for all projects; each chat has its projects as small tags. */
  const GROUPS = [
    { title: "Needs you", items: [
      { title: "Add controller rumble", detail: "Asks you something", state: "needs-you", stateLabel: "Needs you", tags: ["MyGame"], href: "chat.html?state=command" },
      { title: "Update the build script", detail: "Interrupted", state: "stopped", stateLabel: "Interrupted", tags: ["BuildTools"] }
    ] },
    { title: "Running", items: [
      { title: "Move the save format to version 3", state: "running", stateLabel: "Running", tags: ["MyGame", "BuildTools"] }
    ] },
    { title: "Open", items: [
      { title: "How does the asset loader work?", state: "info", stateLabel: "Open", tags: ["MyGame"], href: "chat.html?state=answered" }
    ] },
    { title: "Closed", more: "Show all 24", clearCount: 24, items: [
      { title: "Rename save slots", state: "done", stateLabel: "Closed", tags: ["MyGame"] },
      { title: "Shader warnings", state: "done", stateLabel: "Closed", tags: ["ShaderLab"] }
    ] }
  ];

  /** The history with the open chat on top of the group of its state. */
  function groupsWithOpen(openChat) {
    return GROUPS.map(function (group) {
      return group.title === GROUP_OF_STATE[openChat.state]
        ? Object.assign({}, group, { items: [Object.assign({ current: true, href: "#" }, openChat)].concat(group.items) })
        : group;
    });
  }

  function switchMenu(openChat) {
    const items = groupsWithOpen(openChat).slice(0, -1).reduce(function (all, group) {
      return all.concat(group.items);
    }, []).map(function (chat) {
      return { label: chat.title, detail: (chat.tags || []).join(", "), current: chat.current, dot: chat.state === "needs-you", href: chat.current ? undefined : chat.href };
    });

    return items.concat([{ separator: true }, { label: "New chat", icon: "plus", href: "home.html" }]);
  }

  /** The projects the chat works on; in a worktree when that is on. */
  function projectChoice(names) {
    const projects = [["MyGame", "C:/Projects/MyGame"], ["BuildTools", "D:/Work/BuildTools"], ["ShaderLab", "C:/Projects/ShaderLab"]];

    return {
      button: { label: names.join(", "), icon: "folder", look: "ghost", small: true, tip: "The projects this chat works on" },
      items: projects.map(function (project) {
        return { label: project[0], detail: project[1], check: names.includes(project[0]) };
      }).concat([
        { label: "OldPrototype", detail: "Folder not found", disabled: true },
        { separator: true },
        { label: "Add project", icon: "plus" }
      ])
    };
  }

  function modelChoice(current) {
    const claude = ["Claude", "Opus", "Sonnet", "Haiku"];
    const items = claude.map(function (name) {
      return { label: name, detail: name === "Claude" ? "Claude Code's own default" : undefined, current: name === current };
    });

    return {
      button: { label: current, icon: "robot", look: "ghost", small: true, tip: "The AI and its model" },
      width: 260,
      items: [{ heading: "Claude Code" }].concat(items, [
        { separator: true },
        { heading: "Codex" },
        { label: "Codex", detail: "Codex's own default", current: current === "Codex" },
        { separator: true },
        { label: "AI settings", icon: "gear", href: "settings.html?state=ai" }
      ])
    };
  }

  const EFFORT_CHOICE = {
    button: { label: "high", icon: "bolt", look: "ghost", small: true, tip: "How long the model thinks" },
    width: 180,
    items: [{ label: "low" }, { label: "medium" }, { label: "high", current: true }]
  };

  /** Each AI's own modes, under its own names. */
  const MODES = {
    claude: [
      ["Manual", "Asks before edits and commands"],
      ["Accept edits", "Edits files freely, asks before commands"],
      ["Plan", "Only reads, then shows you a plan"],
      ["Auto", "Claude's reviewer decides, asks when unsure"]
    ],
    codex: [
      ["Default", "Works as set in Codex"],
      ["Plan", "Only reads, then shows you a plan"]
    ]
  };

  function modeChoice(ai, current) {
    return {
      button: { label: current, icon: "hand", look: "ghost", small: true, tip: "What it may do without asking (Shift+Tab)" },
      width: 340,
      items: MODES[ai].map(function (mode) {
        return { label: mode[0], detail: mode[1], current: mode[0] === current };
      })
    };
  }

  const WORKTREE_CHOICE = {
    button: { label: "Project folder", icon: "code-branch", look: "ghost", small: true, tip: "Where it works" },
    width: 280,
    items: [
      { label: "Project folder", detail: "The files you have open", current: true },
      { label: "New worktree", detail: "A separate copy, from the remote's main branch" }
    ]
  };

  const WORKTREE_NAME = "fix-importer-crash-3f2a";

  /** Where a chat in a worktree works; it only tells, a chat can't move. */
  const PLACE_INFO = {
    button: { label: WORKTREE_NAME, icon: "code-branch", look: "ghost", small: true, tip: "The worktree this chat works in" },
    width: 420,
    items: [
      { label: "MyGame", detail: "C:/Projects/MyGame/.claude/worktrees/" + WORKTREE_NAME },
      { label: "BuildTools", detail: "D:/Work/BuildTools/.claude/worktrees/" + WORKTREE_NAME }
    ]
  };

  window.mock.chat = {
    groups: GROUPS,
    groupsWithOpen: groupsWithOpen,
    switchMenu: switchMenu,
    projectChoice: projectChoice,
    modelChoice: modelChoice,
    effortChoice: EFFORT_CHOICE,
    modeChoice: modeChoice,
    worktreeChoice: WORKTREE_CHOICE,
    worktreeName: WORKTREE_NAME,
    placeInfo: PLACE_INFO
  };
}());
