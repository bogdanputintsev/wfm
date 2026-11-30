# Known small problems of the old tool

These come from the old `review` plugin. Each one is fixed while moving the part it belongs to into wfm (see section 16 of `vision.md`). Delete a line when it is fixed or no longer applies.

- After a rebase, an extra chapter can appear when the merge request has a collapsed text file or an LFS file with an empty diff.
- Local diff: an edit that keeps a file's size may go unnoticed; two clones of one project on the same branch share one review; long paths can pass the Windows limit when there is no remote.
- Pictures keep their own pixel size, so a small icon looks like a dot in a wide frame.
- The page has no favicon.
- Some internal names still say "MR" or "GitLab"; the new words in the architecture step replace them.
- Outdated chapters have no comments or AI questions, and their AI chats are cleared when a new chapter starts.
- Monaco colors only keywords, strings, comments and numbers, so in C++ types, functions and Unreal macros look plain. Idea: our own richer coloring rules.
- macOS and Linux were never tested.
