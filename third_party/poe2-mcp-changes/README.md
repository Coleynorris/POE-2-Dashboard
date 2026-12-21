# Changes to poe2-mcp-server

[poe2-mcp-server](https://github.com/sergeyklay/poe2-mcp-server) by Serghei Iakovlev (MIT license, see LICENSE;
archived upstream). `setup.ps1` downloads it at commit `d2c9a7e8282a5927605aac0bf2e843ed9e3e91d7` into
`vendor/poe2-mcp-server`, copies these source files over it and builds it (`npm run build`).

Why: a price search without a category could leave the chat waiting for minutes. It asked poe.ninja for 13
categories while the server allows itself 10 requests per 5 minutes, so it slept until the window freed up,
and no web request had a time limit.

- `src/services/http.ts`: every request has a 20 s time limit; when a site's request limit is used up the call
  fails at once with "try again in about N s" instead of sleeping (waits of up to 8 s are still allowed); JSON
  answers are reused for 10 minutes; a site that answers with a web page instead of JSON gets a clear error.
- `src/services/pob.ts`, `src/services/poe2db.ts`: the same 20 s time limit on their requests.
- `src/services/ninja.ts`, `src/tools/items.ts`, `src/tools/currency.ts`: poe.ninja now sends every item's name
  in a separate `items` list and writes ids as slugs (`storm-rune`); names come from that list and "storm rune"
  matches "storm-rune". Without a category, uniques are searched first and the exchange categories are skipped when
  the item is found there. Categories that could not be searched are named in the answer instead of being hidden.

Known: poe2scout.com (unique prices) answered with a web page instead of data on 2026-12-20, so its API has probably
moved. The tool says so; the dashboard's Prices tab prices uniques from the official trade site.
