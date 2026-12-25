# POE 2 - Dashboard

A Windows app for your Path of Exile 2 builds. It runs on your own PC and uses **your
Path of Building** for every number, plus a **Claude Opus chat** that has a PoE 2 reference library: patch notes,
uniques, gems, passives, mod tiers, poe.ninja prices and poe2db.

**[Download the latest version](../../releases/latest)** · [How to install](#install-the-app) · [Add a build from a guide](#add-any-build-from-a-guide)

## What it's for

You follow a build guide and want quick answers while you play. Is my character on track? Which Trial of Chaos or
Waystone modifier will kill this build? What does this item cost, and is it an upgrade? The dashboard answers from
real numbers, not guesses. Keep it open on a second screen or a side window.

### Your build, calculated by Path of Building

Damage, defences, gear, skills and the passive tree, from Path of Building's own engine. Switch the guide's tree,
gear and skill stages (leveling to endgame) and both weapon sets. **My character** shows your own character: a build
you saved in Path of Building, or one imported from poe.ninja. **Compare** shows it against the guide in red (behind)
and green (ahead). "Try it on mine" shows what one of the guide's items would do on your character.

**The DPS is worked out by Claude.** Path of Building shows one skill at a time and leaves some mechanics out. Here
Claude reads the build, its guide and videos and the game data, and writes down the real rotation (for example: stack
Decay, set it off, let the ignite burn). Path of Building's engine then calculates every step. You see where the damage
comes from, what was assumed, and a likely range. It runs once per build, takes a few minutes, and uses your Claude plan;
it runs again when the build's skills, supports, uniques or guide change. If the assumptions do not match how you play,
write that under **How do you really play it on a boss?** and press **Ask Claude again**; do the same after a big passive
tree change.

![Overview: passive tree, equipment and damage of a guide build](docs/images/overview.webp)

### Items: game-style cards, upgrade checks and trade search

Hover an item for its full text. Paste an item (Ctrl+C in game) into **Item preview** to see what it changes. The
scale button on each item opens a trade search. Each mod has a slider whose range comes from the tiers that base
can roll at that item level. **Search on trade** opens the official trade site with the search filled in.

![Item hover card](docs/images/item-card.webp)

![Trade search panel with the values each modifier can roll](docs/images/trade-search.webp)

### Trial of Chaos and Waystone advice for this build

Every modifier is rated avoid / risky / ok / free for the selected build, with what it does to its numbers ("your
energy shield 4176 to 2714"). The advice is written once from the guide's own sources, including videos. Ratings the
guide's author gave are marked.

![Trial of Chaos modifiers rated for a minion build](docs/images/trials.webp)

![Waystone modifiers rated for the same build](docs/images/waystones.webp)

### Prices

The build's uniques, runes and currency at today's prices, from the official trade site and the Currency Exchange.
Totals are shown per gear stage.

![Prices of a build's gear at one stage, with the total](docs/images/prices.webp)

### Add any build from a guide

Paste a guide link (Maxroll, poe.ninja, pobb.in, a YouTube video ...) or a Path of Building code, plus
optional notes. Claude makes the Path of Building file (or rebuilds it from the guide when there is no export) and
writes a short guide. It also writes the Trial / Waystone advice. The work is done once, and after that the build
opens instantly: every version of the guide is calculated once and saved. It is only calculated again when you press
**Recalculate**, change something yourself, or update Path of Building.

![Add a build: paste a link or a Path of Building code](docs/images/add-build.webp)

**Sites that refuse programs.** Some sites, such as Mobalytics, do not let programs read their pages. The app does not
work around that. It asks you for the page instead:

1. Paste the link as usual. A window opens with the steps.
2. Press **Open the guide**, pick the version you want, and scroll through the page once.
3. Press **Ctrl+S** and save the page in the **Saved pages** folder the window shows.
4. The app sees the page within seconds, and the window changes to a progress bar. If it does not, press **I saved the
   page**. Making the build usually takes 5 to 10 minutes; the progress also stays in the left column.

Your browser saves an .html file and a folder ending in `_files`. The app only needs the .html file, also when you
choose the file yourself.

![The app asks you to save the guide page and shows the folder](docs/images/save-page.webp)

What you get depends on what the page holds:

| The saved page has | Result |
|---|---|
| a build planner's data (Mobalytics) or a Path of Building code | the gear, gems and passive tree as the guide has them. Mobalytics guides keep every version, to switch between on Overview |
| only text that names the items, gems and passives | Claude rebuilds the build in Path of Building. Values the guide does not give are estimates, and the written guide lists them under "Could not confirm" |
| no gear or no passives | no build is added, and the app says what is missing |

If the guide has a "Copy PoB" button, pasting that code is always the most exact way.

### A PoE 2 expert chat that knows your build

Ask about upgrades, crafts, trial picks or the latest patch. The chat (Claude Opus) looks things up before it
answers: the local knowledge base (patch notes, uniques, gems, passives, mod tiers), poe.ninja and poe2db prices,
and Path of Building to calculate swaps. It also has the crafting skill, and it can read YouTube guides, including
stills from the video.

![Chat answer: each modifier of the dagger taken off in Path of Building to see which one matters most](docs/images/chat.webp)

Windows only (Path of Building is a Windows program).

---

## Install the app

1. Install [Path of Building Community (PoE2)](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/releases)
   if you do not have it.
2. Download **`PoE2-Dashboard-Setup-...exe`** from this repository's [Releases](../../releases) page and run it. It installs for
   your Windows user only and needs no administrator rights. The file is not signed, so Windows may show "Windows
   protected your PC": check that you downloaded it from this page, then choose **More info > Run anyway**.
3. Open **PoE2 Build Dashboard**. The first screen finds Path of Building on its own; if it cannot, press **Select folder**.
4. Press **Connect Claude**. Claude Code's own sign-in opens in your browser (if Claude Code is missing, **Install
   Claude Code** runs Anthropic's installer first). The chat, the DPS and the guides use your own Claude plan. The
   dashboard never sees your login.
5. Press **Add a build** and paste a guide link.

![First start: Path of Building and Claude connected, ready to add a build](docs/images/setup.webp)

The **Setup** button at the bottom left opens the same screen later, with optional extras (yt-dlp and ffmpeg for YouTube guides,
Git for Claude's command tool). The knowledge base is usable after
about 10 seconds and complete after about 6 minutes.

- **Your data** (builds, notes, chats, settings) is in `%LOCALAPPDATA%\PoE2 Dashboard`. Updates and the uninstaller keep it;
  delete the folder yourself to remove everything. To change the league or model, put a `.env` file there
  (see [Settings](#3-settings-env)).
- **Updates:** the app looks once a day for a newer release here and shows a link. Run the new setup file over the old one.
- **Uninstall:** Windows Settings > Apps > PoE2 Build Dashboard.

The rest of this page is for running it **from the source code** in your browser instead.

## 1. What you need (from source)

| | Needed for | Get it |
|---|---|---|
| **Path of Building Community (PoE2)** 0.26 or newer | everything | https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/releases (the installer) |
| **Python 3.12+** | the dashboard | `winget install Python.Python.3.12` |
| **Claude Code** with a Claude account | chat, Add a build, Trial / Waystone advice | see [step 4](#4-the-chat-claude-opus) |
| **Node.js 22+** | the chat's poe.ninja / poe2db / wiki tools (recommended) | `winget install OpenJS.NodeJS.LTS` |
| yt-dlp + ffmpeg | the chat reading YouTube guides (optional) | `Setup.cmd` offers to install them with winget |

Git is not required: setup downloads the two helper programs as zip files.

## 2. Install

1. Download this repository (green **Code** button > Download ZIP, then unzip; or `git clone`). Keep the
   folder somewhere permanent, for example `C:\Tools\poe2-dashboard`.
2. Double-click **`Setup.cmd`**. It:
   - makes the project's own Python environment (`.venv`) and installs `requirements.txt`;
   - downloads [pob-mcp](https://github.com/juddisjudd/pob-mcp) into `vendor\pob-mcp`. This is the bridge that runs
     Path of Building's engine without its window. Setup then applies the changes in `third_party\pob-mcp-changes`
     that make it work with Path of Building 0.26;
   - downloads [poe2-mcp-server](https://github.com/sergeyklay/poe2-mcp-server) (poe.ninja, poe2db, the wiki) into
     `vendor\poe2-mcp-server`, applies the fixes in `third_party\poe2-mcp-changes` (time limits, so a slow site
     can't freeze the chat) and builds it, if Node.js is installed;
   - copies `.env.example` to `.env`;
   - checks that Path of Building and Claude Code were found;
   - offers to install yt-dlp and ffmpeg, link the crafting skill into your own Claude Code, and make a desktop
     shortcut;
   - builds the PoE 2 knowledge base (`kb\kb.sqlite`, a few minutes).

   It is safe to run again; it only adds what is missing. `setup.ps1 -Yes` answers yes to every question, and
   `-SkipKb` skips the knowledge base.
   If your Python 3.12 is not on the PATH, name it: `setup.ps1 -Python C:\path\to\python.exe`.

## 3. Settings: `.env`

Open `.env` in Notepad. Most people only set the league; every line is optional.

| Variable | What it is | Default |
|---|---|---|
| `POE2_LEAGUE` | Trade league for prices and trade links, written exactly as the trade site writes it | `Conquerors of Wraeclast` |
| `POB_DIR` | Path of Building (PoE2) install folder (has `Path of Building-PoE2.exe` and `lua51.dll`) | found on its own: `%APPDATA%\Path of Building Community (PoE2)` |
| `POB_BUILDS_DIR` | Where Path of Building saves your builds (what *My character* lists) | Path of Building's own build-folder setting, else `Documents\Path of Building (PoE2)\Builds` (also when Documents is in OneDrive) |
| `CHAT_MODEL` | Model for the chat, Add a build and the advice: `opus`, `sonnet` or a full model id | `opus` |
| `CLAUDE_CODE_OAUTH_TOKEN` | Optional long-lived Claude Code login (step 4) | empty: uses `claude auth login` |
| `PORT` | Local port | `8642` |
| `STOP_WHEN_CLOSED` | `1`: stop about 15 s after the last dashboard tab closes. `0`: keep running | `1` |
| `PRICE_MAX_AGE_MINUTES` | How old a price may be before it is fetched again | `60` |
| `POB_MCP_DIR`, `POE2_MCP_DIR`, `POE2_SKILL_DIR`, `POE2_KB_DIR` | Only if you keep these pieces somewhere else | `vendor\...`, `skills\poe2-crafting`, `kb` |

Restart the dashboard after changing `.env` (Stop, then Start). `.env` is in `.gitignore`: it is never uploaded.

## 4. The chat (Claude Opus)

The chat, **Add a build** and the Trial / Waystone advice run Claude Code (`claude -p`) on your PC, with your own
Claude account. The dashboard never sees your password.

1. **Install Claude Code** (PowerShell):
   ```powershell
   irm https://claude.ai/install.ps1 | iex
   ```
   Other ways to install it: https://code.claude.com/docs/en/setup. Check with `claude --version` in a new terminal.
2. **Sign in, one of two ways:**
   - **Simple:** run `claude auth login` once and sign in in the browser. Leave `CLAUDE_CODE_OAUTH_TOKEN` empty.
   - **Long-lived token:** run `claude setup-token`, sign in, and copy the token it prints. Put it in `.env`:
     ```
     CLAUDE_CODE_OAUTH_TOKEN=paste-the-token-here
     ```
     Or save it as a Windows user environment variable of the same name. The dashboard passes it only to the
     `claude` program it starts. It is never logged or shown. Keep `.env` private.
3. **Model:** `CHAT_MODEL=opus` by default. Set `sonnet` if your plan does not include Opus, or if you want
   faster, cheaper answers. Writing the advice for one build takes Opus about 4 minutes.
4. Start the dashboard. The first screen shows a **Setup check** with "Claude Code ... OK" once the login works.

What the chat can use (passed with `--mcp-config`, written to `chat\mcp.json` on each start):

| Server | What | From |
|---|---|---|
| `pob` | Path of Building's engine: load builds, read stats, try items, gems and passives. Adds what Path of Building leaves out for Herald of Chayula, Decay and its ignite, and lists what else it ignores in a build | `vendor\pob-mcp` |
| `poe2kb` | Local knowledge base: official patch notes since 1.0, every unique, gem, keystone / notable / ascendancy node, mod family with tiers, glossary, crafting notes. Searched first, rebuilt every 6 hours while the dashboard runs | `kb\` (built from the official patch notes, Path of Building's data, RePoE and poe2db) |
| `poe2` | poe.ninja prices and ladder stats, poe2db lookups, the wiki, item tiers | `vendor\poe2-mcp-server` |
| `poe2trade` | Real listings from the official trade site (read-only, no login): one search, cheapest first, with each item's mods and price and the link to the same search. It cannot message sellers or buy | `trade_mcp.py` |

It also has the **poe2-crafting** skill (`skills\poe2-crafting`: crafting rules, playbook, live mod pools and
odds, and Currency Exchange prices). It checks the game version and updates itself after a patch. It can also
read web pages, search the web, and run `youtube.py` to read a video's transcript and look at stills.

## 5. Start, link your Path of Building, add a build

- **Start:** `Start PoE2 Dashboard.cmd` (or the desktop shortcut). It opens http://127.0.0.1:8642.
  **Stop:** close the tab (it stops by itself), or run `Stop PoE2 Dashboard.cmd`.
- **First run:** the page shows the Setup check and an **Add a build** button. Paste a guide link or a Path of
  Building code. Setup for one build takes a few minutes. The build then shows in the left column, and
  everything for it is saved, so it opens instantly afterwards.
- **Your Path of Building:** *My character* lists every build saved in your Path of Building builds folder. Import
  your character in Path of Building (Import/Export > your account) and save it. The dashboard notices the saved
  file by itself. You can also add a character from its poe.ninja link
  (`poe.ninja/poe2/profile/ACCOUNT/LEAGUE/character/NAME`); "Update from poe.ninja" refreshes it.
- **Compare:** on Overview or Guide, "Compare with my character".

The dashboard reads your build files and never changes them. Item previews and "Try it on mine" are calculated on a
copy.

## 6. What is stored where

| Folder | What | Uploaded to GitHub? |
|---|---|---|
| `data\` | your build list, imported builds, calculated views, prices, advice, log | no (`.gitignore`), except `data\advice.json` (example ratings) |
| `chat\` | chat history, written guides, attachments, video notes | no |
| `Saved pages\` | guide pages you saved for the app to read | no |
| `kb\kb.sqlite` | the knowledge base (rebuilt from the sources) | no |
| `.venv\`, `vendor\` | Python environment, pob-mcp, poe2-mcp-server (made by setup) | no |
| `.env` | your settings and optional login token | no |

What leaves your PC: trade-site searches (official public API, no login), poe2db / poe.ninja / YouTube /
patch-note pages, item pictures from poe2db's image host, and your chat messages plus build data, sent to Anthropic
through Claude Code. Trade links open in your browser.

## 7. Troubleshooting

- **"Path of Building (PoE2) not found"**: install it, or set `POB_DIR` in `.env` to the folder with `lua51.dll`.
- **My character is empty**: save a build in Path of Building, or set `POB_BUILDS_DIR` to the folder your builds
  are in. Path of Building shows it under Options > Build save path.
- **Chat says Claude Code is not signed in**: run `claude auth login`, or make a new token with
  `claude setup-token`, then press Check again.
- **Chat has no poe.ninja / poe2db tools**: install Node.js 22+ and run `Setup.cmd` again.
- **Passive tree looks wrong after a Path of Building update**: delete `data\cache\tree-*.json`.
- **Logs**: `data\server.log`. The page also shows the error text where something failed.
- **Port in use**: set `PORT=` in `.env`.

## 8. Files

| File | What |
|---|---|
| `server.py` | web server (Starlette + uvicorn), all `/api/...` routes |
| `pob.py`, `build.py`, `buffs.py` | Path of Building engine, calculations, which buffs count in the damage |
| `dps.py` | the DPS on the Overview: Claude writes the damage rotation, Path of Building's engine calculates each step |
| `guidegen.py`, `tips.py` | Add a build (Claude builds the PoB file and guide), Trial / Waystone advice |
| `pages.py`, `mobalytics.py` | guide pages you saved: the watched folder, and turning a page's planner data into a Path of Building file |
| `chat.py`, `youtube.py` | the chat, YouTube transcripts and stills |
| `prices.py`, `trade.py`, `reference.py`, `icons.py`, `library.py` | prices, trade links, modifier lists, pictures, build import |
| `trade_mcp.py` | the chat's read-only trade search (real listings from the official trade site, no login) |
| `app.py`, `appsetup.py` | the Windows app: its window; the setup screen, folder choice and update check |
| `tools\` | `build_app.py` makes the app and its installer (`installer.iss`, needs Inno Setup 6) in `dist\` |
| `settings.py` | settings (`.env`, auto-detection) and build profiles |
| `static\` | the page (`index.html`, `app.js`, `style.css`, `tree.js`) |
| `kb\` | knowledge base builder (`update.py`) and its MCP server (`server.py`); see `kb\README.md` |
| `skills\poe2-crafting\` | the crafting skill |
| `third_party\pob-mcp-changes\` | the changes applied to pob-mcp, with their own README |
| `third_party\poe2-mcp-changes\` | the fixes applied to poe2-mcp-server, with their own README |
| `docs\how-it-works.md` | details of each feature |
| `DESIGN.md`, `PRODUCT.md` | design rules and who the tool is for |

## Credits

- [Path of Building Community (PoE2)](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2): all build
  calculations, game data, passive tree.
- [pob-mcp](https://github.com/juddisjudd/pob-mcp) by Judd (MIT): the engine bridge. Changes listed in
  `third_party\pob-mcp-changes\README.md`.
- [poe2-mcp-server](https://github.com/sergeyklay/poe2-mcp-server) by Serghei Iakovlev (MIT). Changes listed in
  `third_party\poe2-mcp-changes\README.md`.
- [RePoE](https://repoe-fork.github.io/poe2/) (mod data), [poe2db](https://poe2db.tw), [poe.ninja](https://poe.ninja),
  the official [Path of Exile 2 patch notes](https://pathofexile2.com).
- Not affiliated with or endorsed by Grinding Gear Games.

## License

MIT, see [LICENSE](LICENSE). The programs setup downloads keep their own licenses (both MIT).
