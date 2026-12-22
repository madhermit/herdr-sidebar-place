# Sidebar place

A Herdr sidebar that groups your agents. Each workspace has one heading, with its
agents below it. The workspaces are in alphabetical order.

<img src="screenshot.png" alt="The sidebar: four spaces, then the agents in groups. Each group has a heading with the workspace and the machine, then one line for each agent with a mark, its task and its progress badge." width="300">

A workspace with the name of a repo, such as `acme-api batch 10:30`, comes after that repo. The screenshot is of a demo session: the repos and the agents are made up.

## Install

You need Herdr 0.9.1 or later, and Python 3.11 or later. The `python3` of macOS is 3.9, so install a newer one first, for example with `brew install python`.

1. Install the plugin:

   ```
   herdr plugin install madhermit/herdr-sidebar-place
   ```

2. Copy the tables of [`sidebar-layout.toml`](sidebar-layout.toml) into `~/.config/herdr/config.toml`. Replace the `[ui.sidebar.agents]` and `[ui.sidebar.spaces]` tables that are there. The plugin publishes the values, but Herdr draws only the values that your rows name.

3. Draw the sidebar:

   ```
   herdr plugin action invoke refresh --plugin madhermit.sidebar-place
   ```

4. Select "reload config" in the Herdr menu. The header of the agents list then shows `alphabetical`.

### More than one machine

- Install the plugin on each machine, also on the one that you connect from. Each machine publishes the values of its own agents.
- Put the layout in the config of the machine that you connect from. Herdr reads the rows there.
- The machine that you select in the sidebar sets the order of the full list. If it does not have the plugin, Herdr uses `ui.agent_panel_sort`. Set that to `"spaces"` to keep the agents of a workspace together.

### From version 0.4.1 or earlier

Version 0.5.0 changed the ID of the plugin from `hunter.sidebar-place` to `madhermit.sidebar-place`. Remove the old plugin, then do steps 1 and 3:

```
herdr plugin action invoke clear --plugin hunter.sidebar-place
herdr plugin uninstall hunter.sidebar-place
```

If you changed its `config.toml`, copy the file to the folder that `herdr plugin config-dir madhermit.sidebar-place` shows.

### If the sidebar has no groups

```
herdr plugin log list --plugin madhermit.sidebar-place
```

- The log shows an error: fix it, then do step 3 again.
- The log shows `succeeded`, but there are no headings: the rows of step 2 are missing.

## Install with an agent

Give this prompt to your agent:

```
Install the Herdr sidebar plugin from https://github.com/madhermit/herdr-sidebar-place. Obey "Notes for agents" in its README.
```

### Notes for agents

Do the steps of **Install**. Obey these rules:

- Check `herdr --version` and `python3 --version` first. If one is too old, tell the person, and stop.
- Find out if a dotfiles tool makes `~/.config/herdr/config.toml`, for example yadm, chezmoi, or stow. If one does, edit the source file of that tool. An edit to the output is lost.
- Make a backup of the config. Show the change to the person before you write it.
- Replace only the `[ui.sidebar.agents]` and `[ui.sidebar.spaces]` tables. A `[ui.sidebar.agents.rows_by_agent]` table overrides the new rows. Ask the person before you remove it.
- Run `herdr config check` after the edit.
- Do not stop or restart the Herdr server. That stops the agents of the person.
- After the refresh, read the plugin log. The last entry must show `succeeded`.
- Ask the person to select "reload config" in the Herdr menu. Then ask if the headings show, because you cannot see the sidebar.
- Ask if the person connects to other machines. Each one needs the plugin.

## What it shows

- A heading is the project name, then a dim machine word. Herdr inserts ` · `.
- A task line ends with the progress badge of
  [claude-kanban](https://github.com/madhermit/claude-kanban), such as `▦ 3/6`,
  when that plugin runs in the agent. This plugin does not need it.
- An agent whose answer ends on a question shows as blocked, and an agent that
  waits for a background job shows as working. Herdr shows both as idle.
  claude-kanban (0.39.0 or later) gives these states in the token
  `kanban_state`.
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

## Credit

Task titles, the quiet timer, and the idea of sorting the agent list by
activity are adapted from
[testy-cool/herdr-sidebar-config](https://github.com/testy-cool/herdr-sidebar-config).
The code in this directory is the part this sidebar uses. Logos, the settings
popup, conversation-context popups, and the font build stay in that repository.

Those portions have this MIT license:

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

## License

MIT. See [LICENSE](LICENSE).
