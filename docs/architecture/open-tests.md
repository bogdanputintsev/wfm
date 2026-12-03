# Open tests

Quick throwaway tests the architecture talk found. Run them all once the architecture documents are done, before step 2 of the roadmap starts.

Each test is also marked **Open test** in the topic document it belongs to. The result replaces that mark in the topic document, and the line here is deleted. This list only makes sure nothing is forgotten.

- **Codex models.** How Codex lists its models, and whether it has short names that always point to its newest model (like Claude's `opus`).
- **Resume after a hard kill.** Kill an agent's process tree mid-turn (Claude and Codex), then resume the conversation in a new process. Does it continue, and is the saved conversation intact?
- **Codex and untrusted projects.** Does Codex load anything from a project folder that runs code (config, hooks) without asking?
- **Only the user's Claude allow-list.** Can a background Claude agent use the user's permission rules without loading their plugins and hooks? If not, read the rules from the user's Claude settings and pass them at start.
- **Blobless clones.** Does `git clone --filter=blob:none` work on GitLab, GitHub and Azure DevOps, and does `git archive` of a commit then download only what it needs?
- **Live updates in hidden tabs.** Does one Server-Sent Events stream held by a SharedWorker reach every tab of the app right away, hidden tabs included, in Chrome, Edge and Firefox?
- **Permission modes in background mode.** Does `claude -p` accept the user's default permission mode (including auto mode) together with our approval handling, and what reaches us when the mode refuses an action? What does Codex offer in the same place?
