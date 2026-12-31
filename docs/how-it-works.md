# How each feature works

Details behind the README, one section per feature.

## Character tab

- **Character**: pick any build saved in Path of Building on this PC (or added here) and see it like the
  Overview. The official account page (pathofexile2.com/my-account) is private and cannot be read by the
  dashboard; update a character by importing it in Path of Building and saving. The dashboard notices the
  saved file by itself.
- **Add a build**: paste a Path of Building code, the contents of a build file, or a link from pobb.in,
  maxroll.gg/poe2/pob, poe.ninja/poe2/pob, poe2db.tw/pob, pastebin or rentry. Added builds are kept in
  `data/imports`. poe.ninja character pages cannot be read by programs; use the export button there.
- **Compare**: your character against any other build: damage, defences, skills and supports, gear
  (with "Try it on mine", which calculates the other build's item on your character) and passive tree.
  Green means your character is ahead, red means it is behind.
- **Build guide**: paste guide links and notes; a Claude session (Claude Code on this PC, `guidegen.py`)
  reads them and makes one Path of Building file plus a short written guide. It may only use the pob
  tools and read web pages. Results are listed in `data/guides.json`. For a video only the title and
  description can be read, not the spoken content.
- **Live character from poe.ninja**: add a character with its poe.ninja profile link
  (poe.ninja/poe2/profile/ACCOUNT/LEAGUE/character/NAME). The dashboard reads the public link poe.ninja
  offers for Path of Building (no login), remembers it, and "Update from poe.ninja" fetches the newest copy
  (also automatic when the copy is older than 30 minutes). That copy has no personal Path of Building
  settings (for example a Minion Rage value), so its damage can differ from a file you configured yourself.

## Buffs counted in the damage, and the passive tree

- **DPS** (`dps.py`): the main damage figure. Claude writes a rotation (`data/dps/<signature>.json`: one cycle with its
  steps, seconds, hit counts, sources and ranges) and never a damage number; `evaluate()` calculates each step in the
  engine and divides by the cycle. A first burst that cannot be repeated (`opener`) is shown beside it. Only the strongest ignite, bleed and poison count at a time. Decay steps go through
  `herald_decay`. The signature covers skills, supports, unique items, weapon types and the guide; levels, rares and
  passives only change the numbers, so item previews use the same rotation. A character of yours takes over the rotation
  of the guide build it is linked to or resembles. One calculation runs at a time; `/api/dps` gives its progress.
  The rotation's `config` lowers buffs Path of Building counts at full strength all the time (for example Purple Flames);
  it is not worked out again when only passives change. The user's own words (`dps_notes`) go into the prompt.
  Until it is ready, or when Claude is not signed in, the Path of Building figure is shown and marked as not final.
- **Buffs** (`buffs.py`): every damage figure (Overview, Character, Compare, item preview, Trials and Waystones
  impact) is calculated with a set of Path of Building configuration options switched on:
  1. whatever the build file already sets;
  2. the build's own stacking mechanics, which PoB only lists when the build has them (Minion Rage and Rage at
     maximum, a banner skill counted as placed);
  3. "Hit / used a skill / crit recently" for builds that deal their own damage;
  4. a generic buff or enemy debuff (Onslaught, Unholy Might, Intimidated, Maimed ...) only when a line of the
     build's gear, allocated passives or gem list provides it and that line does not depend on kills, flasks,
     being hit and the like.
  Everything else stays off. The "Buffs counted in the damage" card lists what is on and why, shows what each
  option is worth (measured in the background, kept in `data/cache/buffscan.json`), and lets you tick or untick
  any of them; choices are saved per build (`buffs` in `data/profiles.json` / `data/custom.json`).
  "Use only what the build file sets" turns rules 2-4 off. The rules are simple text checks, not game knowledge:
  read the reason shown next to each buff.
- **Passive tree** (`static/tree.js`, `/api/treegraph`, `/tree-art/...`): drawn from Path of Building's own tree
  data and pictures in `TreeData/<version>` on this PC (nothing is downloaded). Drag to move, scroll to zoom,
  hover a passive for its text. In Compare the colours are: both builds / only yours / only the target.
  The whole-tree data is written once per game version to `data/cache/tree-<version>.json`; delete that file
  after a Path of Building update if the tree looks wrong.

## Layout and design rules

The page is an app shell: a side rail (build switcher + sections) and a content area. Every section has its
own address (`http://127.0.0.1:8642/#prices` and so on), so Back and bookmarks work.

- Build screen: passive tree (large, with a Full screen button; Escape leaves) and skills on the left;
  equipment, item preview and defences in a column on the right from 1160px window width.
  Skills without a damage number fold into "N other skills".
- Guide tab: links for the build (`guides` in `data/profiles.json`), the build file's notes, and
  "The guide as a Path of Building file": PoB files on this PC whose notes contain one of the guide links,
  each with a "Compare with my build" button.
- Crafting tab: list of plans on the left, the chosen plan on the right.

The visual rules (colours, spacing, what orange may be used for, accessibility) are in `DESIGN.md`; who the
tool is for is in `PRODUCT.md`. They follow the Impeccable and UI UX Pro Max design skills. Change the look by editing the tokens at the top of `static/style.css`.

## Guide build and own character

- A guide build in the build list is the guide itself: its profile in `data/profiles.json` points at the guide's
  Path of Building file. `tree` and `gear` in the profile name the stage shown first (for example "Late"); the Tree
  and Gear set pickers switch stages.
- **My character** (was "Character") shows your own character. `character` in the profile names it
  (for example `imp:<character>.xml`, a poe.ninja copy refreshed with "Update from poe.ninja").
  "Compare with my character" on the Overview and Guide pages opens the red/green comparison against the
  selected build.
- **Trials / Waystones**: the "your ..." numbers come from your character by default; the
  "My character | This build" switch changes that. The ratings stay those written for the build type.
- **Weapon set**: Equipment has "Set I | Set II" when the build has swap weapons. It asks Path of Building
  for the numbers with that set (`ws=` on `/api/overview`); the build file is not changed.
- **Chat attachments**: clip button, Ctrl+V for a screenshot, or drag and drop. Pictures, PDF and text
  files, 6 per message, 10 MB each. They are saved in `chat/uploads` (deleted after 7 days) and the
  assistant opens them from there.
- **Width**: pages fill the window; Guide, Crafting and Chat are centred. From 2100px wide the build screen
  has three columns and larger type.

## When a saved page has no passive tree

Mobalytics cannot show some trees (Split Personality, for example), so the saved page holds only a few passives. When no
variant has at least 60, `pages._from_character` looks for the author's poe.ninja character in the guide and loads its
public Path of Building export (it exists when the owner set up their profile). `mobalytics.with_character` gives the open
variant that tree with its jewels and level, and adds the character as a version of its own. The ascendancy must match.
The notes say where the tree came from, because the character is as it is today, not as it was when the guide was written.

## Skill set picker

When the names of the gear sets, trees and skill sets belong together, the build header has one **Version** picker that
switches all three (`build.versions`); the separate pickers are under "Mix tree, gear and skills". Every version is
calculated and kept when the build is added (`server._save_views`), with both weapon sets. Claude works out the damage
of up to 4 versions in the background, the one the build opens with first and then the most complete; the others when
they are opened. After each one the buff values and the Trial and Waystone numbers are saved too (`_after_claude`).
A choice that equals what the build opens with counts as no choice (`build.normal`), so going back never recalculates.
Mixes of sets do not start Claude by themselves.

The build header has three independent pickers: Tree, Gear set and Skill set (the gem sets of the PoB file),
so the endgame tree can be shown with early gems and so on. `skills` in a profile names the gem set shown
first (for example "Late"). The picker only appears when the file has more than one gem set.
Which buffs count is decided separately for each tree / gear / gem combination, because the buffs a build
can have depend on its gems (`buffs.variant`). Nothing is written to the build file.

## Starting and stopping

- **Start**: `Start PoE2 Dashboard.cmd`, or the desktop shortcut setup can make.
- **Stop**: close the dashboard's browser tab. Each open tab holds a connection to `/api/alive`; about
  15 seconds after the last one is gone the server ends itself and everything it started (the Path of
  Building engine, a chat answer in progress). A reload or a second tab does not stop it. A guide that is
  being built is allowed to finish first.
- To keep it running after the tab is closed, set `STOP_WHEN_CLOSED=0` in `.env`.
- A server started without ever opening a tab (for testing through the API) keeps running.

## YouTube guides and the chat

- `youtube.py` reads a YouTube video without downloading it (uses yt-dlp from winget): title, description,
  chapters, the full transcript with timestamps, top comments with replies (pinned first) and every build
  link found. It saves `chat/videos/<video id>.md` and reuses it for 7 days (`--refresh` to fetch again).
  Korean videos give the Korean transcript (YouTube refuses machine-translated tracks after a few requests).
- The chat may run it on its own (`python ../youtube.py "<link>"` through Bash; Claude's permission rules did
  not match the absolute `C:` path with an unquoted link, the relative one works).
- The guide builder reads videos the same way.
- A build can have reference videos and extra chat rules: `videos` (role, title, url) and `chat_rules` in
  `data/profiles.json`. For example a build can list a premium and a budget version of the same guide, and
  the chat then compares both versions with timestamps.

## Trade search for one item

Every equipped item (guide builds and My character) has a small scale button in its top-right corner. It opens a
panel on the right with one row per modifier of that item:

- tick box: include the line in the search. Runes, implicits and enchants start unticked (a buyer can change runes,
  implicits come with the base); lines the trade site has no filter for are greyed out with the reason.
- slider with two handles + number boxes: minimum and maximum. It starts at the build's value as the minimum and no
  maximum. "Reduced" lines are negative numbers on the trade site, so for them the build's value is the maximum.
  Far left = no minimum, far right = no maximum. "Reset to build values" puts everything back.
- slider ends are the line's real possible values, from Path of Building's own data:
  uniques use their roll range from PoB's unique list ("(150-200)% increased Physical Damage" -> 150..200);
  rares/magic use every tier of that line the base can roll (spawn weight > 0 for the base's tags) at the item's
  item level, e.g. boots at item level 70 -> Movement Speed 10..30 (the 35% tier needs 82). Desecrated lines look in
  the desecrated pool first. The line under each mod says where the range comes from. Lines with no known range
  (runes, uniques PoB does not list yet such as Benevolence or Winter's Bite) keep a slider around the build's
  value. A value that is always the same shows as "Fixed value". Engine side: `dashRange` in pob.py (INJECT),
  passed through `trade._range`.
- Same base type (rares, magic, normal): search only that base; untick for any base of the same item class.
  Uniques are always searched by name. Sellers: online (default), instant buyout, or any.
- Search on trade: a plain link (new tab) with the whole search in the address
  (`https://www.pathofexile.com/trade2/search/poe2/<league>?q=<search as JSON>`), rebuilt on every change. Your
  browser runs the search when you click, like Mobalytics and other build sites do, so there is no wait and it uses
  your own trade-site login if you have one. (The first version created the search from the dashboard first, which
  shared the request limit with the price updates and could take up to a minute; removed 20 Dec 2026.)

How it works: `trade.py` matches each line to the trade site's own filter list (`data/cache/trade_stats.json`,
refreshed weekly): numbers become `#`, lines that change the item itself use the "(Local)" version (attack speed and accuracy on weapons, defences on armour), charm/flask lines the
"(Charm)"/"(Flask)" one, "reduced" falls back to "increased" with a negative value. Each line is searched as its
own kind (explicit, fractured, desecrated, crafted, rune, implicit, enchant). One filter per line, because the
trade site refuses bigger queries ("Query is too complex") from visitors who are not logged in.
Route: `POST /api/trade/mods` (matches the lines; nothing is sent to the trade site). The link is built in
`tradeHref()` in app.js.

## Add a build (left column) and videos the chat can see

"Add a build" sits under the build list in the left column (it was in My character before). The dialog has two tabs:

- **Build**: a link or a Path of Building code (pobb.in, poe.ninja, maxroll.gg, poe2db.tw/pob, pastebin, rentry, a
  guide page, a YouTube video), and an optional name (taken from the guide when empty).
- **Extra info**: notes for the chat (which version you follow, hardcore, ...) and extra sources, one link per line.

`POST /api/builds/new` starts the guide builder (`guidegen.start(..., profile=True, code=...)`): it loads the
export (or rebuilds the build from the sources when there is none), reads every source including videos, and writes
a short written guide. While it works, the left column shows the build with its current step (Stop removes it).
When it is done the build joins the list (`settings.add_profile`, stored in profiles.json with `"added": true`,
the build file in data/imports, the written guide in chat/builds/<id>.md). Its chat gets the user's notes as
standing instructions (`user_notes`), the written guide (`brief`), the guide links and the videos. Added builds
have a small x in the list to take them off it (`POST /api/builds/remove`; the file is kept).

Saved guide pages (`pages.py`): a web link is asked for once, openly. When the site refuses programs, or the gear or
tree could not be read, the build gets the status `needpage` and the page shows how to save the guide. `pages.watch`
looks at the `Saved pages` folder every 2 seconds, takes a file once it has stopped growing, and continues the waiting
build with the same address (or starts a new one). "I saved the page" (`pages.find`) does the same at once, also with
a page used before. The page asks for the list every 8 seconds (3 while something is being made), so a build started by
the folder always shows, with its progress (`guidegen.stage`: 1 to 4). `pages.read` uses a Path of Building code or a Mobalytics planner
(`mobalytics.py`) as it is; otherwise Claude gets the page's text, picture names and planner data and rebuilds the
build. A finished file without worn gear or a main passive tree is deleted and never listed (`guidegen._missing`).

Videos: `youtube.py --frames` downloads a 480p copy to a temporary folder, cuts one still every ~20 s (at most 120)
with ffmpeg and deletes the copy; `chat/videos/<id>-frames.md` lists each still with what is said at that moment.
`youtube.py --at 4:58` downloads only a few seconds at up to 1080p for a sharp still (to read gear, gems, the tree
or a PoB screen). The chat and the guide builder run these themselves and open the stills with Read (Claude sees
pictures; it does not hear sound, so the transcript stays the source for what is said).

## The chat as a PoE 2 expert

The chat (and the build-setup agent) is Claude Opus with a reference library, not a separately trained model:
- **Knowledge base** `kb/` (see `kb/README.md`): patch notes since 1.0, uniques, gems, passives,
  mod tiers, glossary, runes, crafting notes. Rebuilt every 6 hours (server.py `_refresh_kb`), MCP server `poe2kb`.
- **poe2 MCP server** `vendor/poe2-mcp-server`: poe.ninja prices and ladder stats, poe2db, the wiki,
  item tiers. Started with `--league` from settings.
- All three servers (pob, poe2kb, poe2) are passed with `--mcp-config chat/mcp.json` (written by `chat.mcp_args()`). Allowed tools: `mcp__poe2kb`, `chat.POE2_TOOLS` (all poe2 tools except the game-log reader).
- The system prompt (`chat.context`) makes it work like a pro with the library open: look up every game fact now
  (its own PoE 2 memory predates 1.0), patch notes over guides, calculate with Path of Building, name sources.
Settings: `POE2_KB_DIR`, `POE2_MCP_DIR` in `.env`.

## Loading once per guide, and Trials / Waystones advice per guide

- **Saved calculations.** `build.overview` keeps the result of guide builds (the left column, not My character) in
  `data/cache/overview/<id>-<hash>.json`. The hash covers the file and its save time, the chosen tree / gear / skill /
  weapon set, the counted buffs, the damage groups and Path of Building's version, so a change recalculates and
  nothing stale is shown. 80 views kept per build. My character builds are recalculated on each start.
  A cold open goes from several seconds to a few milliseconds.
- **Prepared on add.** After "Add a build" makes the file, `server.prepare_profile` (hooked in as
  `guidegen.PREPARE`) calculates the build, the Trial / Waystone enemy-resistance numbers (`data/cache/impacts.json`),
  the passive tree, and writes the advice; the build shows in the list only when all of that is done.
  On start-up `_warm_guides` recalculates any guide whose saved copy is missing (after a PoB update or a file edit).
- **Advice per guide.** `tips.py` asks Opus (with the knowledge base, poe2db, the videos and the written guide) to
  rate every Trial of Chaos family and Waystone modifier for that build and to summarise what the guide's author says
  about maps and trials. Saved in `data/tips/<id>.json`, used first by the Trials and Waystones tabs (ratings the
  author gave are marked "guide"); the hand-written `data/advice.json` (example ratings for a minion and a herald build) is the fallback.
  Button "Write advice from the guide" / "Write again" (`POST /api/tips/make`).
- **Trials and Waystones are about the guide**: their "your ..." numbers always come from the selected guide now,
  never from the linked character (the My character / This build switch is gone).
