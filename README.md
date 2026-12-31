# Flowmap

[![License: MIT](https://img.shields.io/badge/License-MIT-08776b.svg)](LICENSE)

Turn project files and design notes into an interactive architecture map with **Codex or Claude Code**. Follow a request across services, inspect the source behind a connection, and compare revisions when the design changes.

[Download the offline demo](https://github.com/Soobean/flowmap/releases/download/v1.0.2/Flowmap-1.0.2-Demo.html) · [Get the skill](https://github.com/Soobean/flowmap/releases/download/v1.0.2/Flowmap-1.0.2.zip) · [View all releases](https://github.com/Soobean/flowmap/releases)

![Explorer showing a fictional order service across four subnets. Dashed lines trace a planned stock cache.](docs/explorer.png)

## Try it in a minute

Download the demo above and open it in your browser. Select **Stock cache** to see why the team proposed it. Choose **Open questions** to find the unresolved cache expiration time. Then open **Changes** to see which direct connection the cache replaces.

The demo uses fictional data. The HTML works offline without Python, a server, or an account.

## Install in a project

Use Python 3.9 or later. The installer and renderer use only the standard library. Clone this repository or extract the [skill ZIP](https://github.com/Soobean/flowmap/releases/download/v1.0.2/Flowmap-1.0.2.zip). Run the installer from the directory containing `install.py`. Replace the sample path with your project's root.

```sh
git clone https://github.com/Soobean/flowmap.git
cd flowmap
python3 install.py --project "/path/to/your-project" --target both
```

| Target | Project installation path | Invoke in a new session |
| --- | --- | --- |
| `codex` | `.agents/skills/flowmap/` | `$flowmap` |
| `claude` | `.claude/skills/flowmap/` | `/flowmap` |
| `both` | Both paths | Either command |

On Windows, use `py -3` if needed. To install manually, copy the `flowmap/` skill directory into the matching skills folder.

**Optional meeting notes.** Add `--rules` to append [architecture change notices](rules/flowmap.md) to the selected project's `AGENTS.md` or `CLAUDE.md`. These instructions ask the agent to flag relevant changes in the conversation. Saving a new map still requires a request. Existing instructions stay in place.

## Map your project

Open the target project in your agent and try a focused request.

> $flowmap Trace checkout from the HTTP entry point to storage and the shipping queue. Use the README, routes and worker code. Cite a file for each connection and mark unknowns.

Both agents use the same project-level `flowmap/` output folder. Each revision has a standalone HTML file for readers and a JSON file for the next edit. Keep both files and use separate names for development and production.

To update a single path, describe the change in your own words.

> /flowmap We approved a stock cache between Orders API and Stock API. Record both new connections as planned. Keep all other routes unchanged and flag the cache expiration time as unresolved.

### Review a change

Flowmap tracks components and connections by stable ID. In the example, the new cache and two new connections account for three additions. One note changes, and the old direct connection disappears. The original revision stays on disk.

![Change view comparing two revisions of the order service with additions, edits and removals](docs/changes.png)

### Inspect network placement

Choose **3D view & live updates** to explore VPCs and subnets, switch to a logical topology, walk through a route, or compare an earlier JSON. Placement comes from recorded metadata. Animation illustrates a route and provides no evidence of live traffic.

![Isometric view of the Store VPC and the source for a planned connection](docs/network.png)

- **Explorer** supports pan, zoom, status filters, and a details panel. Purpose filters use names and metadata. Choose **All** to see every connection.
- **Watch folder** reads the next matching HTML and JSON pair in a supported browser after you grant read access. It checks the revision chain and stops when you load another JSON or close the tab. Open the latest HTML for its matching Explorer snapshot.
- **Layout** can be generated from map metadata or supplied as a revision-specific [layout file](examples/orders-dev-v2.layout.json). The [skill reference](flowmap/SKILL.md) describes the data format and editing rules.

## Rebuild the example

Run these commands from the repository root with a fresh `demo/` folder. The example includes a single HTML preview and both JSON revisions for the optional panel. The input files for rebuilding them are in `tools/example/`. The v2 layout reproduces the screenshots.

```sh
mkdir demo
cp examples/*.layout.json demo/
python3 flowmap/scripts/render.py tools/example/initial.json demo/orders-dev-v1
python3 flowmap/scripts/render.py tools/example/change.json --base demo/orders-dev-v1.json --patch --next
```

Open `demo/orders-dev-v2.html`. The renderer rejects stale patches, invalid references and attempts to overwrite existing output.

## Optional macOS panel

The [Herdr extension](https://github.com/Soobean/flowmap/tree/main/extensions/herdr) lists the latest maps in a directory and opens the matching HTML. It ships as a separate [download](https://github.com/Soobean/flowmap/releases/download/v1.0.2/Flowmap-Herdr-1.0.2.zip). All map features work without it.

## Privacy and maintenance

The renderer and viewer work locally. Your coding agent's own data settings still apply when it reads source material. Omit secrets and private identifiers. **Review both revisions before sharing HTML.** A comparison can embed the complete preceding graph, including notes about removed resources.

To update, run the new installer with the same project and target plus `--update`. Each changed installation is backed up next to the skills directory before replacement. Check the printed backup path to recover any local customizations. Existing project rules and generated maps stay in place. To uninstall, remove only the installed skill directories and any marked `flowmap:begin` / `flowmap:end` blocks. Keep the generated maps as long as you need them.

## License

Copyright (c) 2026 Soobean. Flowmap and the optional Herdr extension are available under the [MIT License](LICENSE). Keep the copyright and permission notices when redistributing copies or substantial portions of the software.
