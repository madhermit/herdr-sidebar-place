# Sidebar place

In-house Herdr sidebar for this setup. One plugin publishes the workspace
headings, the task lines, the blank between groups, and alphabetical repo order.

<img src="screenshot.png" alt="The sidebar: four spaces, then seven agents in repo order. Each agent shows its tab, its repo and its kind; a dot shows working, blocked or idle." width="300">

The agents of a repo stay together, in alphabetical repo order. A workspace named after a repo, such as `acme-api batch 12-09 10:30`, comes after that repo. The screenshot is of a demo session: the repos and the agents are made up.

Row colors and which tokens appear live in `~/.config/herdr/config.toml`.
This directory only publishes the values.

- A heading is the project name, then a dim machine word. Herdr inserts ` · `.
- A space row is the workspace name only.
- Task marks follow that machine's `ui.status_indicators`. Dots: `●` working,
  blocked, and done, `○` idle, `·` unknown. Symbols: `×` `◐` `✓` `○` `·`.
- A workspace stays bright while any agent is working, blocked, or done, or
  while an idle agent has not been focused yet. An idle or unknown line keeps
  its color until you focus that pane, then goes gray. An empty workspace dims
  after `inactive_after_seconds` (default 600) in this plugin's `config.toml`.
- Herdr leaves a Grok pane idle once its prompt is back, including while
  subagents are still running. The sidebar reads the status line just above
  that prompt. A counted subagent there is shown as working, and the line is
  checked again until it clears. Commands, monitors, and loops on that line
  stay idle.
- Repos stay alphabetical within each machine. A working agent does not move
  its repo. Agents inside a repo stay in tab order. `hs_place_key` still
  starts with the machine word, so two servers do not interleave.

`prefix+comma` used to open the upstream settings popup. Repo order stays
alphabetical, and the quiet delay stays 10 minutes, so that shortcut is not bound.

## Credit

Task titles, the quiet timer, and the idea of sorting the agent list by
activity are adapted from
[testy-cool/herdr-sidebar-config](https://github.com/testy-cool/herdr-sidebar-config).
The code in this directory is the part this sidebar uses. Logos, the settings
popup, conversation-context popups, and the font build stay in that repository.

Those portions are MIT licensed:

```
Copyright (c) 2026 moneycaringcoder
Copyright (c) 2026 TestyCool

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
