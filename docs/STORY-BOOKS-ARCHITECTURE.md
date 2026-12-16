# story-books · 故事书
## 翻开桌上的故事书 → 写下这一局 → 合上书本

**Architecture and experience proposal · 15 December 2026 · Design only**

A book is a published work. A table is a place to meet. **A playthrough is one copy of the book, written by this cast.** Its last page becomes the first page of the archive. An invitation may outlive many copies. A reader may hold a different edition from the person beside them.

The design has one acceptance test above all others. Install a third book with no percentile rolls, no weather and no investigators. Create a character, finish a scene and reopen its bound edition alongside both existing games. The only changed sources should be the new pack, any genuinely new ruleset, their tests and the deployment catalog generated from them.

**Reading guide** — Section 1 records source evidence, 2 describes the experience, 3 assigns ownership, 4 defines implementation contracts and 5 sequences the migration. UI copy is Chinese. Examples containing secrets are author documentation and server fixtures only.

# 1. Current coupling audit

## 1.1 Scope and baseline

All file references in this section are relative to the read-only PoC at

```text
/home/paseo/.gemini/antigravity-cli/brain/8e3b2f5e-a403-4eb1-96d5-41fa2a535468/scratch/lightless-beacon-poc/
```

Line ranges identify this snapshot. Findings concern source, fixture metadata and directory inventories. This audit used source files and read-only local fixtures. It did not run the game, inspect a live host or infer production configuration from examples. The target is a proposal. Test names below indicate reusable coverage, not results of a migration run.

**Keep the working seams.** Both manifests are playable 1.0.0. `registry.campaign` already resolves per database. `rooms.start` freezes membership before exposing the game. `server.mutate` and `occ` provide deduplication, single promotion, priority, review, yield and reader barriers. `kp.publish` checks the complete ordered pending list and simulates the new batch plus retained tail. `release_next` commits visual state before snapshots. `scenes.enter` restores shared and personal masks. `agent_api.check_audiences` evaluates recipients separately. Preserve these semantics.

`LOCKWOOD-SPEC.md` is an earlier proposal. Its claims that only Beacon is accepted, `_scenario_payload` reads `SCENES` and spoiler checks pool all discoveries are stale here. See `rooms.py:318–332`, `agent_api.py:239–257,330–370` and `tests/multi_scenario.py`. Its separation of physical visibility, knowledge and recognition remains important.

## 1.2 Identity, configuration and storage

The following are the **15 distinct `BEACON_*` names** found in the root scripts, cloud scripts/docs, tests and README. The right column gives target names in full or marks retirement. Read old names once in a deployment converter outside runtime. Never emit values in the conversion report.

| Current | Evidence and meaning | Target |
|---|---|---|
| `BEACON_HOST`, `BEACON_PORT` | `server.py:32–33` gives unprefixed `HOST` and `PORT` precedence, falls back to all interfaces and 8765 | `STORYBOOKS_HOST`, `STORYBOOKS_PORT`, explicit loopback for deployment |
| `BEACON_MAX_BODY_BYTES` | `server.py:34`, 512 KiB | `STORYBOOKS_MAX_BODY_BYTES` |
| `BEACON_PAGE_KEY` | `server.py:37–39,77–78`, random fallback, HMAC of path alone | `STORYBOOKS_ASSET_KEY`, versioned, required for deployed protected media |
| `BEACON_MAX_ROOM_PROBES_PER_MIN` | `server.py:51–74`, default 12 failed lookups | `STORYBOOKS_MAX_ROOM_PROBES_PER_MIN` |
| `BEACON_DB` | `kp.py:21`, `server.py:110–114`, `rooms.py:86–105`, bootstrap, tests and operator scripts | `STORYBOOKS_DB` |
| `BEACON_PRESET_ROOMS_ONLY`, `BEACON_MULTI_TABLE_AGENT` | `rooms.py:20–25`, `cloud_stack/bootstrap_prod.py:46–48` | `STORYBOOKS_PRESET_ONLY`, `STORYBOOKS_MULTI_TABLE_AGENT` |
| `BEACON_ROOM_TOKEN_TTL_SEC` | `agent_api.py:31`, default 900 seconds | `STORYBOOKS_ROOM_TOKEN_TTL_SEC` |
| `BEACON_SERVER_URL`, `BEACON_ROOM_CODE`, `BEACON_ROOM_TOKEN` | worker 184–186, older agent server 135–137, MCP 16–18 and 113 | `STORYBOOKS_SERVER_URL`, `STORYBOOKS_ROOM_CODE`, `STORYBOOKS_ROOM_TOKEN` in the scoped MCP child only |
| `BEACON_STACK_DIR` | `cloud_stack/run_local.sh:17` | `STORYBOOKS_STACK_DIR` for dev harness |
| `BEACON_AGENT_WEBHOOK`, `BEACON_WEBHOOK_SECRET` | `run_local.sh:163–164` and verification fixtures. No corresponding webhook dispatch in this `server.py` | Retire from Option A. No replacement listener or shared webhook secret |

| Evidence | Coupling and consequence | Destination |
|---|---|---|
| `server.py:31,110–124,188–207,221–235,314–319,492`, `wait_inbox.py:14` | Abstract socket `\0lightless-beacon-poc-inbox`, default room via `rooms.LEGACY`, legacy SSE skips normal generation checks, seat query selects an entire HTML shell, hardcoded static list and Lightless Beacon startup banner. Local waiter imports the HTTP module. | Neutral local notifier outside production, one shell, explicit table context, build file list |
| `rooms.py:14–31,41–73,86–94,143–148` | `LEGACY="BEACON"`, `SCENARIO="beacon"`, `AGENT="sgstory-books"`, seeded agent 故事书, placeholder catalog `trunk/account`, implicit Beacon cast even when unselected, 航标岛 · 原有存档, special DB path and all legacy roles allowed. | Import-only alias map, configured Keeper identity, no default book, explicit grants |
| `rooms.py:133–206,215–221,241–292,294–353,390–445` | A member role is a named pregen or Keeper. Readiness, linked control, extra roles, capacities 4/5, minimum one 调查员 and invitation handling assume these casts. Snapshot includes catalog and dossiers even before joining. Preset fallback 雾港剧社内测桌. Reset clears membership/invites and returns to lobby. Next start calls `init_db(force=True)` on same file and increments generation. | Membership, seat, character and edition are different records. Append a new instance on reset |
| `scenarios/registry.py:7–43`, `contract.py:12–60` | Fixed `IDS`, default `get("beacon")` semantics and missing-row/legacy backfills. Python module paths and `isidentifier()` exclude hyphenated book IDs. `campaign` compares version, while manual verification checks a digest of only `AGENTS.md`. Frozen dataclass and shallow catalog proxy still carry mutable module data. | Compiled installed catalog, immutable build digests and a separate legacy importer |
| `scenarios/contract.py:34–60` | Registration requires six modules, eight rule functions and `blocked`, while consumers also rely on constants and optional `project/memory/forget/references/inspect`, roster conventions and flags outside that contract. | Validate complete typed descriptors and declared optional features at install |
| `dossier.py`, `roster.py`, `spatial.py` lines 1–2, `scenes.py:1–40`, root `tilton.txt` | Three wildcard Beacon shims, a fourth mixed scene shim with fallback `_rebase` definitions and a duplicate text location. `scenarios/beacon/dossier.py:24` reads its own sibling. | Move definitions under one pack. Retain old names only in fixture adapters |

## 1.3 Engine, projection and transport

| Evidence | Exact dependency | Extraction |
|---|---|---|
| `kp.py:2–25,33–69,181–242,445–516,719–730` | Imports `zone` via the shim and Beacon `INITIAL_*`, `OPENING_MASKS` and `MASK_STATES`. Live init already uses pack data but still requires `INITIAL_INVESTIGATOR`. `public_view` defaults to `sea_storm`. Validation falls back to default pack and reserves `letter/cassidy_letter` for everyone. CLI names Beacon and defaults to d100. | Shared geometry protocol, pack-reserved IDs and seed factory, no magic investigator |
| `kp.py:313–341,480–482,540–545,569–574,584–603` | Inbox reads `hp/max_hp/san/max_san/mp/max_mp/luck`. Integer validation and delta calculation know four keys. Other `stats` keys can reach sheet assignment absent pack rejection. Roll summary assumes 1D100. Sheet and item writes split between `game_state.investigator_json` and `seats.sheet`. | One sheet per character, closed ruleset patch schema, structured formatted changes |
| `occ.py:5,14,18–44,74–116,151–154,292–310,332,398–428,431–468,497`, `kp.py:692–694` | Imports `NAMES, ROLES, BACKGROUND, extra, allen, CASSIDY` through Beacon shim. Seats precreated for roster, first active, `LEGACY_SHEET` split and pre-OCC adoption. Actor names key receipts and pending selection. Private clue/background conventions, `investigator.skills/items/portrait`, required skill, fixed item verbs, cast-dependent open-seat hiding, credits fields and 调查员 copy. **No literal four-stat list in this occ.py**. It depends on those sheets indirectly. | Stable seat IDs throughout. Generic action descriptor, role projection, separate migration |
| `scenarios/beacon/roster.py:1–87`, `lockwood/roster.py:1–47`, `lockwood/rules.py:8–20,71,371–375` | David owns legacy storage and `letter`. Allen derives skills from David and gets `CASSIDY`. Ruth/Clara use random Luck on creation. Lockwood supplies `LEGACY_SHEET=None`, empty compatibility maps, an Erin singleton, identical four stats, and `sid=="erin"` as a qualification. Beacon dossiers are selected fields, Lockwood dossiers expand full sheets. | Explicit public cast summaries, stable roll records, private start bundles, qualification tags |
| `world.py:7–25,52–119,122–177,178–225,232–285` | Imports root cards and Beacon `DEFAULT/LIGHT/DOORS/STATES/ROOMS/TERMS/ANCHORS/POSES` and helper functions. Defaults to `registry.get()`. Every pack mimics lighting enums, object states, tuple items, four direction defaults, `npc` initiative and two reaction types, awards/reward sums. Legacy `safe` uses imported `ROOMS/DEFAULT/contact`. Optional projection otherwise starts from full environment. | Closed effect types, optional initiative policy, authored fallbacks, positive projection lists |
| `scenes.py:42–131,143–181` | Valuable geometry rebasing and scene memory coexist with `SNAPSHOT_MASKS` compatibility, `world.ROOMS` grant in operator switch and implicit `scene/stay` reset for the manor. | Pin geometry, offline upgrades, route every transition through one reducer |
| `scenarios/beacon/rules.py:166–221,289–475` and `scenes.py:261–281` | Generator and radio notes coexist with `power` and radio object states. `initial` returns shared `DEFAULT`. Three no-op hooks depend on core validation. `project_views` imports `kp,occ,world` and queries objects. Opening views import rules back. Patches, special south/north plates and portraits use root assets. | Normalize state, build new immutable seeds, supply read models and pack-local render recipes |
| `scenarios/lockwood/rules.py:17–21,93–95,498–551,566–648,690–781` | Empty compatibility constants, `effects.manor` dispatch, direct `occ/world/kp` and registry imports. `apply` writes knowledge, unlocks, sheets and objects. `visible_facts` passes through, `memory` consults current state and matches roster name fragments. `inspect` reads live SQL-backed state. | Pure ordered simulation returns patches and policy decisions. Recognition uses entity references plus text checks |
| `server.py:40–49,77–107,146,280–305,314–346` | `_PAGES` unions dossier, inspection and layer paths. `_PUBLIC_PACK_FILES` scans SVG/WebP. `_ATTRIBUTION` names `scenarios/lockwood/ATTRIBUTION.md` with special MIME. `player_state` adds `scenario_id` alias, Keeper portrait, `mirror_targets/mirror_views` from `MIRRORS` and `canvas/datedArt → assets/pack/a0,a1.jpg`. `/api/mirror` signs its own image/layers. Mask fallback says 雾中暗处. | Uniform typed presentation tree, capability dispatcher and media resolver |
| Same server ranges, `vision.js:171–187,276–287` | Static root `assets/` and pack scans admit many base plates, sprites and portraits outside `_PAGES`. Protected tickets cover a path alone. Canvas can receive source pixels before fog is drawn. Hiding a hotspot does not withhold artwork. | Per-reader media and safe pixel variants, including covers, crops, exports and inspection |
| `kp.py:640–695`, `agent_api.py:324–370,632–674`, `keeper.py:23–50`, `world.py:305–323` | Agent publish passes `check_audiences`. Other publishers depend on optional `ALWAYS_CHECK`, handouts on `CHECK_HANDOUTS`. Lockwood sets both, Beacon does not. Preview simulates separately. Reject, mask and notes follow distinct paths. | One mandatory audience validator and reducer for human, CLI, preview, AI and extensions |
| `agent_api.py:130–169,172–277,394–477,594–615`, `wait_inbox.py:27–41`, `keeper.py:23–35` | Legacy authority exceptions, fixed investigator inbox, `LIGHT/MIRRORS/PORTALS/TERMS/STATES` in scenario response, CoC bonus/penalty tens logic and human d100 button. | Same Keeper context, ruleset roll service and book reference port for all callers |

## 1.4 Browser, art and interaction inventory

| Files | What currently leaks | Replace with |
|---|---|---|
| `lobby.html:6–22`, `lobby.js:142–178,186–218,242–269,298–352` | 雾港剧社, nautical compass, 百分制, 海岸分会, 雾起了, 雾夜来信, literal 42° 39′ N / 70° 37′ W, hardcoded 故事书 AI name. Catalog is dynamic but first entry gets special button, any credits get CAS-4, CC BY-SA and identical adaptation prose. Four players, five people, fixed percentages, HP/SAN/MP and role picker only. | Desk shell, identity settings, public metadata, schema workshop |
| `lobby.css:1–2,46,199,302–326` | Root fonts, `assets/view-north.jpg` as hero twice, roster-count layout rules, `.feature[data-pack=lockwood]`. | Neutral desk tokens, per-cover scope, container sizing |
| `index.html:7–46,116–135` | 雾港剧社 title/fallback, inline lighthouse `svg.beacon` and `svg.briar`. `<section id="expedition">` includes 庄园探索, light, sickness, commissions and scry. `<dialog id="mirror">` names the west blind corner, workshop and Blue Room exceptions. Hidden DOM still ships prose. Fixed weather, lamp and settlement hooks. | Empty generic slot mounts. Only eligible readers receive widget content |
| `game.js:32–42,75–118,124–154,192–225,268–273,433–455,533–542,594,626–629,660–691,730–758` | Four vitals and colors, Luck 100, damage bonus, percent/half/fifth in three places, `skill_val` sent by client. `scenario_id==='lockwood'` plus 抵达庄园 builds weather/time, second branch renders item art. Body `dataset.scenario`, sea-storm framing and optional overscan, `memory_gap` plus portrait heuristic, direct mirror keyboard exclusion, held lantern, tide and motor audio. | Formatted sheet and checks, scoped theme, explicit policy revision, modal manager, parameterized ambience |
| `vision.js:30–57,97–146,165–286,294–322` | Seed 19260412, six named atmosphere messages and indoor/island branches. Ground reflection, brush, grate, water/haze and board patterns include authored coordinates. `extra` maps canvas, dated art, manual, binoculars, floor/table light and washed to asset stems. Hardcoded placement, cottage crack, gate, notebook, taken/washed patches, `/am` and `/dry` path checks, `p1.png` crop, fire/spill lighting, phosphor, candle, chandelier and supernatural sheen. | Keep normalized ellipses, fog precedence, bounded cache and shared frame composition. Move recipes, coordinates, color ramps, notices and crops to data |
| `field.js:11–14,47–58,69,82–92,118–158,161–237,239–273`, `field.css:36–46,120–186` | `vial_` count, `free` skill for placement, a 函 badge for every text-only artifact, `diary` 2×2 crop and fixed ratio, completed JSON blob and SAN rewards. CAS-4 links, 庄园委托, `8_western_hall`, angle names, `/api/mirror`, `scenario_id==='lockwood'`, light and illness string matching. Lantern, weather/power/dawn, explicit inventory ID list at 252, reaction names, SAN animation and `tower_service` hum. Mirror and HUD CSS plus `[data-scenario=lockwood]` folios and story. | Item quantity units and verbs, page regions, typed status and sound cues, capability slots, native binding |
| `story.js:10–44,84,120`, `story.css:1–30` | Memory notice, speaker lookup by Chinese name, compass, dice alternatives/shots/opposed, percentage heuristic, 1D100 fallback, literal vitals. CSS has fixed navy/brass styling and globally coupled story mode, no named pack selector found there. | Stable speakers, accessible roll cards, policy notice, semantic color variables |
| `seats.js:5–17,48–93,128–173`, `seats.css:49–56`, `keeper.js:8–23,56` | BEACON/david fallback, storage namespace lacks instance, gender/age/role profile, `seaAudio` control and 调查员 labels, `.beacon` hidden on small phones, human Keeper percentile button and examples. | Instance-scoped reader state, localized terms and system actions |
| `style.css:1–5,20,176,394–426` | Root fonts, lighthouse dimensions, briar toggle, `[data-scenario=lockwood]` changes wood, palette, pins, profile, long-name spacing, tools, time and mobile controls. | Token contract plus generic long-name/compact layout tests. Reusable icon glyphs in `icons.js` selected by descriptor |

## 1.5 Keeper, packaging and replay

- `cloud_stack/agent_worker.py:33,124–168,184–186,231–240,299–360` checks scenario identity and manual, but reserves generation root for `("beacon","1.0.0")`. Token cache uses account/room/generation. The identity check accepts missing old room-state fields via defaults. `contract.manual` expects Python identifiers and one file.
- `cloud_stack/AGENTS.md` and `scenarios/beacon/AGENTS.md` are byte-identical here. They combine platform boundaries, CoC arithmetic, four specific introductions and hidden Beacon truths. `kp_rules_template.md` repeats Beacon. `scenarios/lockwood/AGENTS.md:1–13,23–68` repeats platform rules and names its scenario. `kp_mcp_server.py:2–47,86,111–146` describes CoC, investigator fields and `wreck`. `agent_server.py:184–189` copies the static manual.
- `cloud_stack/bootstrap_prod.py:36–48,71–72,104` embeds Fog Harbor path/title, Beacon default and `rooms.SCENARIO`. `DEPLOY-ALIYUN.md` describes `beacon-http`, `beacon-agent`, webhook and local gateway. `run_local.sh`, `fog-harbor-release.tar.gz` and fixture scripts reflect old packaging. `verify_option_a.py:212` defaults to David. `verify_live_coding_plan.py:134–163` and `verify_anti_spoiler.py:137` exercise Beacon. Keep these as named compatibility cases.
- `export_verbatim_rpg.py:1–39,145–290,496–577,811–855,1219–1222,1452–1532` imports root dossier, Pillow and `export_replay_pptx`, loads `rehearsal/B445T2.sqlite` and `frames/david-auto.json`, picks first `journalMax >= jid`, strips text, skips David-labeled narration/speech and folds clues. It hardcodes cast, dice tone, Maritime Noir, fonts, titles and output paths. Reuse rich runs, pagination and package audits. `reconstruct_b445t2.py` adds editorial events by beat. `render_frames.cjs` and earlier replay/story/chronicle scripts are fixture tooling. `field.js:118–124` exports one client projection with no permanent edition.

**Why a third pack compounds the problem.** A directory today distributes content, but static authorization, semantic validation, rendering and exporting each interpret its private vocabulary independently. The same name means role, seat, character, actor and sometimes storage location. The database is a plugin API. Compatibility defaults are reachable during ordinary play. Global DOM/CSS and a shared manual carry information before readers qualify. A new mechanic would need synchronized edits in every one of those places. The design below makes each such edit either a pack change, a ruleset change or an explicitly versioned general feature.


# 2. Product experience · 翻开桌上的故事书

## 2.1 A physical grammar with a light runtime

The desk stays still. A shallow pool of light falls from the upper left across dark walnut. A narrow highlight along the spine, two offsets of page edges and a short contact shadow give a closed volume weight. Open it and the desk recedes to the margins. The title is typeset, the panorama sits flush on a tipped-in plate and the current line ends beside an empty margin waiting for a reply. At the end, the same cover returns with the date, cast stamp and a thicker fore-edge. A reader should recognize **their copy** before reading its title.

| Object | Stable meaning | Interaction |
|---|---|---|
| Spine and endpaper | Identity and provenance | Title opens contents, endpaper opens attribution at any stage |
| Ribbon 书签 | My character and last read line | Tap for sheet, return to exact cursor. Another seat has its own ribbon |
| Unfilled circle / wax seal | Editable / committed | Text accompanies color. 准备 seals a seat, 合上书本 requests binding. A queued action has a pencil mark until resolved |
| Ink and marginalia | Published / tentative / private | Solid dark ink for released words, pencil for draft, ruled inset with 仅你可见 for whispers. No whisper excerpt outside its audience |
| Fore-edge tab | A deliberate change of page | Buttons, keyboard and optional edge gesture. Turning a landscape view never turns a page |

Neutral defaults use desk `#211B18`, paper `#F5EFDF`, ink `#26221F`, seal `#8B3630`. Body copy 18–20 px desktop or 17–18 px phone, line height 1.75, around 25–34 Chinese characters per line on the narrative leaf. Song for titles and prose, Hei for controls, tabular digits for rolls. Use local fonts with system fallbacks, preserve OFL notices. Keep important text at least 4.5:1 contrast, focus outlines 3:1, controls at least 44×44 CSS px. Offer high contrast, large text and quiet sound/motion settings independent of the pack.

| Pack styling proposal | Binding and stock | Ink and accents | Emblem and type |
|---|---|---|---|
| Lightless Beacon | Salt-blue linen `#203744`, cool rag `#ECEBE2` | `#172832`, tarnished brass and oxblood seal | Existing lighthouse mark, Song titles, ledger-like tabular labels |
| Lockwood Manor | Forest cloth `#173935`, warm laid paper `#F3EAD6` | `#20312C`, verdigris and faded red seal | Existing briar, tighter Song titles, Hei metadata |

Scope validated variables to each `book-cover` and open book root. Stock/binding select predefined gradients and rules. Emblem and cover are approved public asset references. Typography selects allowlisted font tokens. Reject raw CSS values containing URLs, arbitrary selectors or executable content. Two covers can coexist. The host resets variables on unmount.

**Page motion** — Animate one inert pseudo-leaf around the spine using transform, opacity and a moving linear gradient. Cover 280 ms, ordinary turn 180 ms, final close 340 ms. At midpoint replace the accessible heading, restore focus and announce the new page once. Story beats flow without repeated page animation. No continuously animated paper, WebGL or page screenshots. On mobile use a shallow slide and edge fade. Reduced motion skips transitions. A cancelled animation, slow connection or Back always resolves to server state. No transaction depends on animation completion.

## 2.2 Stage 0 · desk · 桌上有一本书

`/` in open mode offers a shelf, active tables and personal archive. `/?book=<id>` lays down one selected volume without creating a table. `/?room=<code>` resolves the server's volume, takes precedence over book hints, and shows a single invited table. In preset-only mode the uninvited desk has a code input and authenticated personal archive only. A book deep link can preview permitted public metadata but cannot create or enumerate tables. No valid invite means no table details. Returners see 继续上次阅读 on the bookmark after authentication. Joining, selecting and changing a book require explicit actions.

```text
1440 / desk, open mode                        invite variation
+---------------------------------------------------------------------+
| 故事书       我的书架     已装订              [输入桌号] [声音 关]  |
|                                                                     |
|   || I || II || III ||             .-----------------.              |
|   ||   ||    ||     ||             |:    [emblem]    |              |
|   +==================+             |:   无光的灯塔    |             |
|     在读 2   已装订 3              |:     [翻开]     |              |
|                                    '-----------------'              |
|   [加入朋友的桌]    [新开一桌]         受邀时只留这本书与桌签       |
+---------------------------------------------------------------------+
390 / invited desk
+-----------------------------+
| 故事书            [我的书]  |
|      来自朋友的邀请         |
|      .---------------.      |
|      |:     纹章     |      |
|      |:  无光的灯塔  |      |
|      |:              |      |
|      '---------------'      |
|          [翻开]             |
|      [改用其他桌号]         |
+-----------------------------+
```

No room mutation on hover, crawler visit or refresh. A missing book shows 此书暂未上架. An expired invitation shows 无法打开这张桌签 and preserves any existing personal bookmark.

## 2.3 Stage 1 · cover → synopsis · 扉页与序言

A title page faces a short dramatic question. Example for Beacon — “暴风雨里，灯塔熄灭了。你们正划向岛上仅存的一点灯火。” Show the two manifest hooks, public tone/era, duration, player range, rules flavor and authorship. For the manor, show both patrons and requests. Omit causes, hidden relationships, future rooms, dossier names and any hints of unlockable interfaces. A sanitized public synopsis is reviewed separately from opening narration. Credits and a downloadable attribution text sit in the colophon, reachable before joining.

```text
1440 / first spread
+---------------------------------++----------------------------------+
|                I                || 序言                     [署名]  |
|           无光的灯塔            || 暴风雨里，灯塔熄灭了。……         |
|           [small mark]          ||                                  |
|    1926 · 马萨诸塞州 · 悬疑     || 此行  登岛求生 / 查明熄灯之谜    |
|      1–4 人     1–2 小时        || 规则  百分制检定 · 调查与抉择    |
|                                 ||                                  |
| [合起封面]            扉页  i   || ii     [入席并翻到出场角色 >]    |
+---------------------------------++----------------------------------+
390 / single leaf
+-----------------------------+
| [<] 序言         [创作署名] |
|         无光的灯塔          |
| 1926 · 悬疑 · 1–4 人        |
| 1–2 小时 · 百分制           |
| 暴风雨里，灯塔熄灭了。……    |
| 此行                        |
|   登岛求生 / 查明熄灯之谜   |
| [规则摘要]   [完整许可]     |
| [入席并翻到出场角色 >]      |
+-----------------------------+
```

A public preview is local. 新开一桌 creates the table and first instance, while 入席 joins an existing one. The host advances shared pregame stages. Other readers may look back locally without rewinding anyone. If a host changes the volume, show exactly which drafts/readiness will be invalidated and ask once.

## 2.4 Stage 2 · casting · 出场角色与车卡

Offer two equally legible routes where permitted. **选用预设** opens a public card with portrait, occupation, recommended play style and strengths. One tap claims it, then 确认角色 runs validation and lock, followed by 准备. **亲手车卡** starts with “你为何在这里？” Choose an archetype, approved hook, name and existing portrait. Roll or spend the selected budget, allocate skills, add one short personal reason and preview the result. Only the owner can inspect draft details. Reveal private background bundles when Chapter I starts to prevent browsing secrets by swapping cards.

```text
1440 / casting spread
+---------------------------------++----------------------------------+
| 出场角色   2/4      [邀请KP]    || 亲手车卡          ② 属性与技能   |
| [推荐角色] [亲手车卡]           || [肖像] 林秋 · 自然学者           |
|                                 || ① 身份  ② 属性  ③ 来意  ④ 校对   |
| [A] 大卫    已选                || [分配点数] [掷骰]  剩余 15 点    |
| [B] 艾伦    [查看]              || 观察       [-] 55 [+]            |
| [C] 露丝    [查看]              || 研究       [-] 60 [+]            |
| [D] 克拉拉  [查看]              || [查看衍生值]      [继续 >]       |
|                                 || -------------------------------- |
| KP 已就绪 · 一人正在书写        || 草稿已存    [确认角色] [准备]    |
| [返回序言]                      || [翻到第一章] 等待一席准备        |
+---------------------------------++----------------------------------+
390 / cast list  ->  workshop leaf
+-----------------------------+
| [< 角色] 车卡 2/4 [席位 2]  |
| 林秋 · 自然学者    [肖像]   |
| [分配点数]  [掷骰规则]      |
| 剩余 15 点                  |
| 观察             [-] 55 [+] |
| 研究             [-] 60 [+] |
| [展开技能组]  [查看衍生值]  |
| 草稿已存 · 仅自己可见       |
| [上一步]       [继续来意 >] |
+-----------------------------+
```

- `pregen_only` displays only claimable cards. `pregen_or_custom` permits either route, including copying a permitted template into a custom draft. `custom_only` starts with archetypes. Exclusive hooks and items remain exclusive across both routes.
- A small rail shows occupancy, editing, disconnected, locked, ready and human/AI Keeper status. Hide private hooks, rolls and biography. A failed claim preserves the draft and suggests free alternatives. An offline draft says 尚未保存. Changing a locked card requires 取消准备并编辑. Host-managed extra seats use separate ribbons and consented control.
- Chapter I has a reason list instead of a mysterious disabled button. Require an assigned ready Keeper, valid player count, every occupied player locked and ready, all pack constraints satisfied and no unresolved seats. An invite in flight reserves its Keeper place. Starting freezes the roster atomically. Every reader enters at the same opening with different private notes.

## 2.5 Stage 3 · reading · 正文

The illustration becomes the world. The facing leaf holds the most recent lines with the current beat in dark ink and prior authorized lines above it. A ribbon opens the character sheet without replacing the scene. Skills, inventory, clues, journal and optional pack tabs share one drawer. The organizer can moderate presence without seeing other players’ whispers. The Keeper has a separate view for pending commands, per-seat preview and ordered release.

```text
1440 x 900 / unequal spread, wider picture leaf
+---------------------------------------------++--------------------------+
| 第一章 · 场景名     [北]    时刻  [声音]    || [角色书签]  [物品][线索] |
| [optional HUD strip]   [状态]  [更多]       || 正文                014  |
| +-----------------------------------------+ || 守秘人                   |
| |                                         | || 你听见一声轻响。         |
| |  <          16:9 first person        >   ||| [检定  32 / 55   成功]   |
| |              o visible                  | ||                          |
| |        ~~~ obscured area ~~~            | || | 仅你可见               |
| |                                         | || | 纸上有熟悉的笔迹。     |
| +-----------------------------------------+ || [继续] [回应] [回顾]     |
| [转向] [可见目标] [自身] [环境] [道具动作]  || ------------------------ |
| 方位 东 · 选中门框        [取消选择]        || 行动 [技能] [细节...]    |
| 已读 2/3      等待同伴翻页                  || [存草稿]      [提交行动] |
+---------------------------------------------++--------------------------+
390 x 844 / continuous single page
+-----------------------------+
| 第一章 · 场景名   [书签][…] |
| 探索 03 · 提灯      [状态]  |
|+---------------------------+|
||   <   16:9   北    o   >  ||
||       ~ 遮挡 ~            ||
|+---------------------------+|
| [方位][目标][物品][线索]    |
| 守秘人        014   [回顾]  |
| 你听见一声轻响。            |
| [检定 32 / 55 成功]         |
| | 仅你可见 · ……             |
| [继续]             [回应]   |
| [写下行动…]       [提交]    |
+-----------------------------+
```

The diagrams show control locations. Only one primary control group is active at once. Dialogue replaces the composer with continue, response or choice controls. A folded draft survives. Decision reopens composition. Queue chips offer 修改 / 让位 / 撤回. A changed world highlights the stale target and asks 复核后提交. A rejection reopens the draft with its private reason. No autoplay through decisions, no spoiler count from unreleased lines.

- At 1440 use 48 px outer margins, a 24 px gutter and leaves of 848 and 472 px. A 16 px inset gives an 816×459 plate. At 390 use 8 px edges and a 374×210.4 plate, 48 px heading, at most one 40 px status strip, 48 px tab row and 64 px action dock plus safe area. Narrative takes remaining height. Empty slots collapse. At short heights let the page scroll, preserve aspect and keep focused input above the keyboard via `visualViewport`. Offer full-screen landscape and a text target list.
- Collapse below 960 px or when zoom makes two readable columns impossible. No horizontal page scrolling. Tap arrows, use left/right outside form controls or swipe inside the plate to rotate. Tap selects, never submits. Disable edge-turn gestures in the play surface. Preserve default entry direction, once-only authored camera turns, manual orientation on same-scene refresh and zoom on folios.
- One inspector at a time. A wide comparison spread becomes a full-height bottom sheet with a single plate, angle selector and scrollable list on phones. Escape/Back closes it and returns focus. No action behind it. Memory or seat changes close it immediately. Keep touch, keyboard and screen-reader actions equivalent. Masked targets get only authorized neutral labels in every mode.

## 2.6 Stage 4 · epilogue → bound · 全书终

The last decision stops new play. Each reader finishes their released pages before opening the epilogue. The final illustration stays still. On the facing page the Keeper gives a closing line, cast fates, recognized truths, earned rewards, elapsed play time and authorship. Offer a signature or approved stamp under a chosen display name. Skipping leaves a blank line. No gallery of undiscovered secrets. A missing player cannot hold the book open forever.

```text
1440 / colophon and closed result
+---------------------------------++----------------------------------+
| 尾声                 最后一幅图 ||             全 书 终             |
| [last authorized illustration]  || 本局  02:14    共 33 回合        |
|                                 || [已知真相] [剧本署名与许可]      |
| 众人的去向                      || 留名  [林秋____] [盖章] [跳过]   |
| 林秋  ……                        || [翻回正文]        [合上书本]     |
+---------------------------------++----------------------------------+
        -> [closed volume · date · stamp]  [翻阅本局] [下载] [再开一局]
390 / epilogue               390 / bound archive
+-------------------------+  +-------------------------+
| 尾声           全书终   |  | 已装订        [我的书架] |
| [最后一页]              |  |   .-----------------.   |
| 去向 / 已知真相         |  |   |  书名 · 第 2 局 |   |
| 02:14 · [署名与许可]    |  |   |  日期     [印]  |   |
| [留名盖章] [跳过]       |  |   '-----------------'   |
| [合上书本]              |  | [翻阅本局] [下载版本]   |
+-------------------------+  | HTML   PPTX   JSON      |
                             +-------------------------+
```

合上书本 records that reader’s completion. When all finish, or a disclosed signing deadline expires, seal once. A reader who closes earlier sees the closed cover marked 等待装订 and can leave. Show 已装订 only after durable commit. Failure leaves a retryable epilogue. Returning late readers can finish their own saved sequence without adding text. Reopening a bound book goes to its contents or last bookmark, with page-by-page and continuous views, transcript search, illustrations and full roll detail. No live controls. 再开一局 creates a new copy.

# 3. Target repository and dependencies

## 3.1 Source layout

```text
story-books/
  src/storybooks/                  # python -m storybooks, stdlib only online
    __main__.py                    # composition root, CLI and HTTP wiring only
    platform/                      # nested to avoid shadowing Python platform
      ports.py  http.py  auth.py  tables.py  presets.py  sqlite.py
      sse.py  long_poll.py  assets.py  settings.py  migrations/
    engine/
      contracts.py  lifecycle.py  casting.py  intents.py  release.py
      spatial.py  masks.py  facts.py  projection.py  keeper.py
      capabilities.py  chronicle/  migrations/
    rulesets/
      coc7_d100/          # descriptor.json, chargen.py, checks.py, keeper/AGENTS.md
      cairn_d100/         # project's percentile adaptation
      narrative_freeform/ # contract test with no numeric tracks
  books/
    lightless-beacon/
      book.json  ATTRIBUTION.md  rules.py  spoilers.py
      cast/               # pregens, archetypes, presets, constraints, portrait index
      world/              # scenes, routes, anchors, masks, items, dossiers, seeds
      extensions/         # apparatus, weather, folio regions, audio recipes
      keeper/AGENTS.md
      assets/             # covers, emblems, portraits, plates, layers, props, folios
    lockwood-manor/
      book.json  ATTRIBUTION.md  rules.py  spoilers.py
      cast/  world/  keeper/AGENTS.md  assets/
      extensions/
        expedition/       # capability.json, reducer.py
        reflection/       # capability.json, read.py, optional panel.js, panel.css
        recognition/      # policy.py
        commissions/      # capability.json
  web/
    index.html  app.js  transport.js  store.js
    phases/               # desk, synopsis, casting, reading, epilogue, bound
    components/           # sheet, panorama, dice, journal, dialogs, keeper desk
    slots/  styles/  fonts/  locale/
  keeper/                 # platform AGENTS.md, agent_worker.py, kp_mcp_server.py
  tools/                  # validate, compile catalog, legacy import, offline publishing
  tests/                  # contracts, fixtures, projection, e2e, migration, deployment
  deploy/                 # example config, unit templates, release and rollback plans
```

No pack-specific file in shared `assets/`. Portrait records in `cast/` reference bytes under that book’s `assets/portraits/`. Shared UI fonts and license notices belong to `web/fonts/`. Databases, credentials, generated catalogs, frozen builds, previews and editions live outside source and webroot. No root `platform.py`, global current book or mutable singleton.

## 3.2 Strict five-layer rule

Numbers order the **allowed source dependencies**. Each layer may reference lower-numbered public contracts only. Within a layer only internal modules of the same component may import each other. No cross-book or cross-ruleset imports. Runtime calls into registered implementations use inversion of control. The executable wires registrations at startup and contains no game policy.

```mermaid
flowchart TB
  W["5 web · phase renderer and slot host"] -->|HTTP and SSE wire contract| P["1 platform · ports, identity, I/O"]
  B["4 books · data, hooks and recipes"] -->|declares system ID and version| R["3 rulesets · sheets and checks"]
  B -->|pure hook types only| E["2 engine · lifecycle, world, projection, editions"]
  R -->|implements ruleset contract| E
  E -->|uses transaction and service ports| P
```

1. **Platform** owns transports, accounts, table identity, membership, preset policy, invitation routing, revisions, asset delivery, SQLite primitives and agent polling. It accepts opaque application IDs and consults an injected service for eligibility. No catalog import, stat field or story policy.
2. **Engine** implements the application service, owns instance state, gates, queue, physical events, knowledge, reader projections and edition compiler. It defines interfaces for supplied systems and books. It can run using in-memory fakes.
3. **Rulesets** implement form description, roll generation, validation, derived tracks, conditions, checks, deltas and display models. A system never looks up a book. Common dice primitives live behind the engine contract. A freeform implementation returns empty arrays and narrative actions.
4. **Books** supply definitions and narrow pure functions over immutable values. Ruleset selection is declarative. A pack may request system services through a typed interface. No SQLite connection, socket, request, shell DOM, wall clock or random generator enters a hook.
5. **Web** consumes projected JSON, media and revision events. No Python imports or static imports from individual books. A sandboxed widget receives a constrained protocol. The shell owns navigation, the document, input and session.

Compile a release index from `books/*/book.json`, sorting canonical relative paths and hashing length-delimited path and byte pairs. Validate unique ASCII slugs, exact versions, references, geometry, capabilities, audience declarations, compatible ruleset and attribution. Resolve by index, never by request-derived import path. Load audited Python hooks under generated internal module keys. Hash book contents, ruleset contents, platform contract and composed Keeper instructions separately. Freeze mappings recursively. Multiple releases can coexist. Missing pins fail closed for that instance. An independent archive keeps its selected resources. Community/BYOM packs start data-only with built-in declarative operations. In-process Python is trusted release code, never an upload sandbox.


# 4. Deep-dive contracts

## 4.1 Instance lifecycle and SQLite

Desk and local page position are navigation. Shared phase belongs to the active instance. Turn state, reader cursor and archive job status are separate. Only the server changes shared phase. `cover` is a selected unopened copy, `synopsis` is the shared preface. Reopening the cover locally never changes an active game.

```mermaid
stateDiagram-v2
  [*] --> cover : select a published build
  cover --> synopsis : open
  synopsis --> cover : fold back
  synopsis --> casting : host opens cast
  casting --> synopsis : host returns before launch
  casting --> reading : ready gate and atomic launch
  reading --> reading : release and acknowledge beats
  reading --> epilogue : final decision with ending
  epilogue --> bound : signatures or deadline and successful seal
  bound --> [*]
  cover --> abandoned : replace or reset
  synopsis --> abandoned : replace or reset
  casting --> abandoned : replace or reset
  reading --> abandoned : explicit operator abandonment
  abandoned --> [*]
```

A reset is a transaction on the **table**, creating a different instance at `cover`. There is no backward edge from `bound`. One SQLite database in WAL mode is the proposed first release for this small host. It gives atomic cross-record launch, reset and sealing. Old per-table databases are import sources. Use short writes, busy timeout and one bounded writer queue. Set foreign keys on every connection. No transaction stays open over network, polling, model inference or document generation.

**DDL for lifecycle v1** — UTC Unix seconds, opaque random TEXT IDs, JSON serialized in canonical UTF-8. Validate JSON schemas in Python on every write. `tables.generation` selects the current instance via the unique pair. A table with generation 0 can be empty. Member IDs represent table participation during one generation, including host-controlled extra seats. A principal can own several seats. Edition grants refer to durable principals, independent of current session tokens.

```sql
PRAGMA foreign_keys = ON;

CREATE TABLE tables (
  id TEXT PRIMARY KEY NOT NULL,
  code TEXT NOT NULL UNIQUE COLLATE NOCASE,
  title TEXT NOT NULL,
  mode TEXT NOT NULL CHECK(mode IN ('open','preset')),
  status TEXT NOT NULL CHECK(status IN ('open','closed')),
  generation INTEGER NOT NULL DEFAULT 0 CHECK(generation >= 0),
  rev INTEGER NOT NULL DEFAULT 1 CHECK(rev > 0),
  created_at INTEGER NOT NULL
);

CREATE TABLE book_instances (
  id TEXT PRIMARY KEY NOT NULL,
  table_id TEXT NOT NULL REFERENCES tables(id),
  generation INTEGER NOT NULL CHECK(generation > 0),
  book_id TEXT NOT NULL, book_version TEXT NOT NULL, book_digest TEXT NOT NULL,
  ruleset_id TEXT NOT NULL, ruleset_version TEXT NOT NULL, ruleset_digest TEXT NOT NULL,
  contract_version INTEGER NOT NULL, manual_digest TEXT NOT NULL,
  phase TEXT NOT NULL CHECK(phase IN
    ('cover','synopsis','casting','reading','epilogue','bound','abandoned')),
  turn_state TEXT CHECK(turn_state IN
    ('plan','awaiting_kp','story','story_wait','awaiting_choice','result','rejected')),
  rev INTEGER NOT NULL DEFAULT 1 CHECK(rev > 0),
  world_version INTEGER NOT NULL DEFAULT 0 CHECK(world_version >= 0),
  epoch INTEGER NOT NULL DEFAULT 0 CHECK(epoch >= 0),
  active_intent_id TEXT, frontier INTEGER NOT NULL DEFAULT 0 CHECK(frontier >= 0),
  created_at INTEGER NOT NULL, started_at INTEGER, ended_at INTEGER,
  sign_until INTEGER, sealed_at INTEGER, ending_json TEXT,
  UNIQUE(table_id,generation),
  CHECK((phase='reading') = (turn_state IS NOT NULL)),
  CHECK(phase NOT IN ('reading','epilogue','bound') OR started_at IS NOT NULL),
  CHECK(phase NOT IN ('epilogue','bound') OR
        (ended_at IS NOT NULL AND ending_json IS NOT NULL AND sign_until IS NOT NULL)),
  CHECK((phase='bound') = (sealed_at IS NOT NULL))
);
CREATE UNIQUE INDEX one_unfinished ON book_instances(table_id)
  WHERE phase IN ('cover','synopsis','casting','reading','epilogue');

CREATE TABLE members (
  instance_id TEXT NOT NULL REFERENCES book_instances(id),
  id TEXT NOT NULL, principal_id TEXT NOT NULL, display_name TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('unassigned','player','keeper')),
  host INTEGER NOT NULL DEFAULT 0 CHECK(host IN (0,1)),
  agent_id TEXT, linked_to TEXT,
  status TEXT NOT NULL CHECK(status IN ('active','paused','left')),
  ready INTEGER NOT NULL DEFAULT 0 CHECK(ready IN (0,1)),
  rev INTEGER NOT NULL DEFAULT 1,
  joined_at INTEGER NOT NULL, signature_json TEXT, closed_at INTEGER,
  PRIMARY KEY(instance_id,id),
  FOREIGN KEY(instance_id,linked_to) REFERENCES members(instance_id,id),
  CHECK(agent_id IS NULL OR role='keeper'),
  CHECK(linked_to IS NULL OR (role='player' AND linked_to<>id))
);
CREATE UNIQUE INDEX one_keeper ON members(instance_id)
  WHERE role='keeper' AND status<>'left';
CREATE UNIQUE INDEX one_host ON members(instance_id)
  WHERE host=1 AND status<>'left';

CREATE TABLE characters (
  instance_id TEXT NOT NULL, id TEXT NOT NULL, seat_id TEXT NOT NULL,
  mode TEXT NOT NULL CHECK(mode IN ('pregen','custom')),
  template_id TEXT, archetype_id TEXT NOT NULL, exclusive_key TEXT,
  status TEXT NOT NULL CHECK(status IN ('draft','validated','locked')),
  rev INTEGER NOT NULL DEFAULT 1, descriptor_digest TEXT NOT NULL,
  draft_json TEXT NOT NULL, validation_digest TEXT, sheet_json TEXT,
  binding_json TEXT, locked_at INTEGER,
  PRIMARY KEY(instance_id,id), UNIQUE(instance_id,seat_id),
  FOREIGN KEY(instance_id,seat_id) REFERENCES members(instance_id,id),
  CHECK(mode<>'pregen' OR template_id IS NOT NULL),
  CHECK(status='draft' OR validation_digest IS NOT NULL),
  CHECK(status<>'locked' OR
        (sheet_json IS NOT NULL AND binding_json IS NOT NULL AND locked_at IS NOT NULL))
);
CREATE UNIQUE INDEX exclusive_cast ON characters(instance_id,exclusive_key)
  WHERE exclusive_key IS NOT NULL;

CREATE TABLE chapters (
  instance_id TEXT NOT NULL REFERENCES book_instances(id),
  ordinal INTEGER NOT NULL CHECK(ordinal > 0), title TEXT NOT NULL,
  first_seq INTEGER NOT NULL CHECK(first_seq > 0), last_seq INTEGER,
  opened_at INTEGER NOT NULL, closed_at INTEGER,
  PRIMARY KEY(instance_id,ordinal), UNIQUE(instance_id,first_seq),
  CHECK(last_seq IS NULL OR last_seq >= first_seq),
  CHECK((last_seq IS NULL) = (closed_at IS NULL))
);
CREATE UNIQUE INDEX open_chapter ON chapters(instance_id) WHERE closed_at IS NULL;

CREATE TABLE bound_editions (
  id TEXT PRIMARY KEY NOT NULL, instance_id TEXT NOT NULL REFERENCES book_instances(id),
  audience_key TEXT NOT NULL, reader_id TEXT,
  source_seq INTEGER NOT NULL CHECK(source_seq > 0),
  policy_digest TEXT NOT NULL, compiler_version INTEGER NOT NULL,
  manifest_ref TEXT NOT NULL, manifest_sha256 TEXT NOT NULL,
  created_at INTEGER NOT NULL,
  UNIQUE(instance_id,audience_key),
  FOREIGN KEY(instance_id,reader_id) REFERENCES members(instance_id,id),
  CHECK((audience_key='table' AND reader_id IS NULL) OR
        (reader_id IS NOT NULL AND audience_key='seat/' || reader_id))
);
CREATE TABLE edition_grants (
  edition_id TEXT NOT NULL REFERENCES bound_editions(id),
  principal_id TEXT NOT NULL, granted_at INTEGER NOT NULL, revoked_at INTEGER,
  PRIMARY KEY(edition_id,principal_id)
);
CREATE TRIGGER edition_no_update BEFORE UPDATE ON bound_editions
BEGIN SELECT RAISE(ABORT,'immutable edition'); END;
CREATE TRIGGER edition_no_delete BEFORE DELETE ON bound_editions
BEGIN SELECT RAISE(ABORT,'immutable edition'); END;
CREATE TRIGGER terminal_instance BEFORE UPDATE ON book_instances
WHEN OLD.phase IN ('bound','abandoned')
BEGIN SELECT RAISE(ABORT,'terminal instance'); END;
```

Store human principal recovery separately from short-lived seat and agent sessions. Offer an opt-in private recovery bookmark for guests. Losing anonymous credentials cannot be recovered from the public table code. Delegated control is explicit, revocable and never an archive grant. Keep old member rows for attribution under the original instance. A reset issues new memberships. Separate retention administration can revoke grants or retire encrypted content per approved policy. The normal game service cannot delete editions.

**Companion records** — prefix every primary and foreign key below with `instance_id`. The migration must include corresponding composite foreign keys. These are logical record signatures, separate from the six lifecycle tables.

| Record and key | Payload and invariant |
|---|---|
| `intents(id)`, `commands(id)`, `command_slots(command_id)` | seat ID, priority, revision, base version, status, payload, ordered sequence, epoch. Unique open intent per seat and at most one active per instance |
| `mutations(principal,seat,request_id)` | canonical body hash, result reference. Same body returns prior outcome with fresh authorized state, different body conflicts |
| `beats(id)`, `events(seq)` | story, position, queued/released, audience, immutable released text, actor, typed effects, provenance, time, references. Only unreleased tails may be replaced |
| `world_facts(key)`, `scene_memory(scene)`, `inventory(seat,item_instance)` | Typed values, source sequence, masks and overrides by stable ID, counts and positions |
| `knowledge(seat,fact)`, `unlocks(seat,asset)`, `recognition(seat,subject)` | grant/revocation sequence, policy and reason. Expand shared grants to participating seats |
| `snapshots(seat,beat)`, `receipts(seat)` | frozen safe display values, fact ceiling, journal maximum, frame recipe ref and current released cursor. Store projection data without URLs |
| `rolls(id)`, `chargen_draws(seat,pool,attempt)` | immutable expression, rule version, inputs, individual faces, result, command/epoch or draft slot and consumption. No reroll by deleting a draft |
| `claims(key)`, `seal_jobs(audience_key)`, `artifacts(edition_id,format)` | multiple exclusive resources per character, staged manifests and retryable format outputs. Unique work key, status, hash and content reference |

**Transition rules and concurrency**

- Begin each mutation with `BEGIN IMMEDIATE`. Check authenticated scope, current table generation, instance and idempotency before revision checks. Use per-character revisions for drafts, table revision for roster/host commands and world version plus intent revision for play. Increment visible revisions once per commit. Send SSE invalidations only after commit. Presence heartbeats must not invalidate a draft or a turn.
- Host `open / cast / back` follows the diagram. Returning to synopsis clears readiness but preserves cards under the same build. Book replacement before launch abandons the old copy, cancels invitations, invalidates drafts and creates new generation with freshly confirmed seats. Same-book launch checks all locks, reservations and Keeper assignment, writes starting sheets, facts, items, chapter 1, opening event, snapshots and phase together.
- A terminal decision with a valid ending closes the chapter, retires queued/review/yielded intents, clears the active slot and turn state, fences the Keeper and records end time. A reader behind the frontier sees their earlier receipt until caught up. Epilogue accepts catch-up and signatures only. Duration is `ended_at − started_at`, signed in UTC, independent of signing time.
- Freeze inputs at all closures or the signing deadline, including the timestamp and signature set. Build manifests incrementally outside the writer lock. Atomically rename durable content-addressed files before a short compare-and-set transaction inserts editions and grants and marks `bound`. Recheck frozen digest, source sequence and phase. Retry the same keys after a crash. Sweep unreferenced staged files later. A format failure does not unseal a book.
- Reset requires operator authority for presets. Refuse a pending seal. Live abandonment is a distinct confirmed operation, preserving incomplete history without claiming 全书终. Otherwise increment generation once, revoke previous interactive scopes, cancel work, create `cover` and leave edition grants untouched. Replaying an edition is a read. Starting over always allocates a new instance.

## 4.2 Book and capability contracts

Example **server-only** `books/lockwood-manor/book.json` for the proposed migration. Version 2.0.0 distinguishes the new contract from PoC 1.0.0. Paths resolve within this build. The root descriptor is never a static download.

```json
{
  "schema": 1, "id": "lockwood-manor", "version": "2.0.0",
  "title": "洛克伍德庄园的遗忘", "locale": "zh-CN",
  "public": {
    "tone": "哥特奇幻", "setting": "瀑布城以北",
    "players": {"min": 1, "max": 4}, "minutes": [120, 240],
    "synopsis": "庄园沉寂了数十年。有人寻找安娜的旧物，有人追问村中怪病的缘由。",
    "hooks": ["米洛女士的委托", "白鸦的请求"],
    "rulesSummary": "百分制豁免，逐席探索，留意光照与时间。",
    "cover": "cover", "emblem": "briar"
  },
  "theme": {
    "binding": "cloth", "cloth": "#173935", "stock": "laid",
    "paper": "#F3EAD6", "ink": "#20312C", "seal": "#923D34",
    "accent": "#38655B", "titleFace": "song", "bodyFace": "song", "uiFace": "hei"
  },
  "credits": {
    "byline": "Yochai Gal / Adam Hensley / Cairn Press",
    "sourceLabel": "CAS-4 原作", "source": "https://cairnrpg.com/adventures/first-party/cas-4/",
    "licenseLabel": "CC BY-SA 4.0", "license": "https://creativecommons.org/licenses/by-sa/4.0/",
    "attribution": "ATTRIBUTION.md"
  },
  "ruleset": {"id": "cairn_d100", "version": "1.0.0"},
  "chargen": {"policy": "pregen_or_custom", "constraints": "cast/constraints.json"},
  "cast": "cast/index.json", "world": "world/index.json", "assets": "assets/index.json",
  "keeper": "keeper/AGENTS.md",
  "capabilities": [
    {"id": "expedition", "v": 1, "slots": ["stage-top-bar", "ambient-chrome"]},
    {"id": "reflection", "v": 1, "slots": ["viewport-action", "inspector-modal"]},
    {"id": "commissions", "v": 1, "slots": ["drawer-tab"]},
    {"id": "recognition", "v": 1, "slots": ["entry-transform"]}
  ]
}
```

The credits record is mandatory in a distributable build. Public links use reviewed labels and destinations. Resolve each capability using `extensions/<id>/capability.json` and verify the declared slots and version. A descriptor declares phases, required permissions, read input and output schema, optional intent schema, Keeper-only effect schema, and widget fallbacks. Fixed schemas forbid additional keys. Session-local opaque handles in a response map back to the internal namespace `(book_digest, capability_id, v)`. Do not expose dormant capabilities through a global listing.

```json
{
  "id": "reflection", "v": 1, "phases": ["reading"],
  "permission": "active_reader_at_frontier",
  "read": {
    "input": {"required": ["target","angle"], "properties": {"target":"handle","angle":"handle"}},
    "output": "inspection.v1"
  },
  "slots": [
    {"name":"viewport-action","component":"button","label":"窥镜"},
    {"name":"inspector-modal","component":"plate-picker","fallback":"captioned-list"}
  ]
}
```

**Port signatures** — read-only value objects in, schema-validated values out. Deterministic order is system validation, book validation, ordered reduce, audience check, projection, final policy enforcement. The same reducer runs in dry-run and commit with recorded entropy.

```text
System.describe(policy) -> FormDescriptor
System.validate(draft, draws, constraints) -> Sheet | FieldErrors
System.resolve(check, sheet, draws) -> RollCard + SheetPatch
System.apply(sheet, patch) -> Sheet + DisplayDelta[]
Book.bind(cast, archetypes, choices) -> StartBundle[] | BindingErrors
Book.seed(bundles, draws) -> World + Opening[]
Book.validate(snapshot, effect) -> Errors
Book.reduce(snapshot, event, rolls) -> PatchSet
Book.spoilers.check(fragment, readerFacts, recognition) -> Allow | Violation
Capability.offer(readerContext) -> SlotModel[]
Capability.read(readerContext, validatedInput) -> Inspection
Capability.intent(readerContext, validatedInput) -> IntentDraft
Policy.restrict(projection, recognition) -> NarrowerProjection
```

`PatchSet` lists object changes, inventory moves, seat sheet patches, conditions, grants, revocations, cues and authorized presentation recipe IDs. Book functions cannot update a receipt, declare a reader authenticated or issue a URL. The engine refuses unknown references, invalid deltas, arbitrary raw views and effects in an undeclared namespace. Random starting weather, checks and setup rolls use server-recorded draws.

**Two dispatch traces** — the following fixtures illustrate the private and reader-facing shapes separately. They use the same typed slot protocol. Labels and tier names come from the book or system. All handles below are illustrative.

```json
{
  "keeperEffect": {"id":"apparatus","v":1,"op":"power","args":{"on":false}},
  "readerOutput": {
    "slots":[
      {"slot":"stage-top-bar","component":"status","text":"断电"},
      {"slot":"ambient-chrome","component":"audio","noiseGain":0.08,"humGain":0}
    ],
    "sheet":{"tracks":[{"label":"理智","value":"52 / 60"}]},
    "roll":{"label":"观察","result":"32","threshold":"55","grade":"常规","tone":"success"}
  }
}
```

```json
{
  "readerOutput": {
    "rev":42, "policyRev":3,
    "slots":[
      {"slot":"stage-top-bar","component":"status","text":"探索 03 · 提灯"},
      {"slot":"viewport-action","component":"button","label":"窥镜","handle":"c4"},
      {"slot":"inspector-modal","component":"plate-picker","handle":"c4",
       "options":[{"target":"t8","angle":"a1","label":"西廊 · 从西端看"},
                  {"target":"t8","angle":"a2","label":"西廊 · 从东端看"}]}
    ]
  },
  "afterAuthorizedRead": {
    "rev":42,"policyRev":3,"title":"西廊","caption":"转角被遮挡",
    "frame":{"media":"g82","alt":"西廊的一端"},
    "options":[{"target":"t8","angle":"a1","label":"从西端看"},
               {"target":"t8","angle":"a2","label":"从东端看"}],
    "entities":[]
  }
}
```

Only `readerOutput` is sent on state refresh. The first example’s authorized Keeper effect goes through reduction and the system supplies the independent sheet and roll. In the second example, choosing the offered button opens a picker from the authorized slot model. The host sends the selected handles to `GET I/capabilities/c4/read?target=t8&angle=a1&rev=42`. The second response contains only `afterAuthorizedRead`. Withdrawing the offer removes the matching picker and revokes its media grants.

**HTTP surface** — `I = /api/v1/instances/{instance_id}`. `GET I/state` returns authorized phase, revision, cursor, `policyRev`, permitted commands and slot models. `GET I/events` is an authenticated SSE invalidation stream with rev only. All capability requests resolve the pinned instance, seat and currently offered handle again.

| Operation | Contract |
|---|---|
| `GET I/capabilities/{handle}/read?target=T&angle=A&rev=42` | Require active offer, matching revision, permission and current policy in one read snapshot. Return `{rev,policyRev,title,caption,frame,options,entities}` with authorized media. No grants, moves, clock or receipts |
| `POST I/capabilities/{handle}/intents` | `{requestId,baseWorldVersion,input}`. Canonicalize projected handles, validate and enqueue through normal OCC. Return queue receipt only. No client-applied effects |
| Keeper `publish` | An approved beat may contain `effects.extensions:[{id,v,op,args}]`. Resolve only allowed operations against the pinned build, simulate ordered tail then commit on release |
| Unavailable | Unoffered or unauthorized resources get indistinguishable 404 responses. Stale authorized revisions get 409 and a refresh instruction. Stop pending fetches and discard responses with old session, rev or policy |

| Slot | Maximum host behavior | Example |
|---|---|---|
| `stage-top-bar` | One status strip, compact overflow | Cycle, light, condition badges |
| `viewport-action` | Two visible buttons plus overflow outside the picture | Move light, open an eligible inspection |
| `inspector-modal` | One accessible dialog with focus return and cancel | Mirror, artifact, zoomable folios |
| `drawer-tab` | Tab or overflow sheet with normalized lists | Commissions and attribution |
| `entry-transform` | Host renders approved emphasis, omissions and neutral placeholders on already sanitized entries | Memory notice. Server applies recognition first |
| `ambient-chrome` | Bounded palette, sound and effect parameters. No pointer capture | Storm, dim interior, local phosphorescence |

Prefer built-in components. An optional audited pack module and its CSS live in a dedicated sandboxed iframe on a cookieless isolated origin, `sandbox="allow-scripts"` only. Use restrictive CSP, hashed scripts/styles, no connections, external media, forms, popups, downloads or navigation privileges. Host owns buttons, modal boundaries and fetches. Pass a one-use `MessageChannel` to the expected frame, validate schema, nonce, revision, size and rate. Send only its projected data and authorized image bytes if necessary. Ignore arbitrary HTML, URLs and action names. Revoke ports, clear DOM and media on exit or policy change. Timeout falls back to built-ins. Untrusted BYOM cannot ship code. Shadow DOM alone provides styling isolation only.

## 4.3 Proof by mapping both books

| Book-owned input and invariant | Server model and output | Browser behavior |
|---|---|---|
| Beacon `generator_roof_fixed`, storm clock and `power` | `apparatus` validates Keeper effects, stores roof/power once, derives light and cue. Preserve historical notes as provenance | `ambient-chrome` filtered storm noise and location-dependent hum, status in top bar |
| Tower lens/bulb, `hall`, `lantern=off/held/stairs/table` | Main lamp and carried light have distinct identities. The existing manual lines 86–91 rule out relighting the tower that night. A held lamp offers local aim with bounded coordinates | Project placed prop, light pool or cue via numeric recipes. Moving the local aim cannot clear a mask |
| `radio=damaged/burned/working` and `radio_fixed` | One authoritative object, derive legacy note on import. Neutral label until knowledge. A proposed `signal` capability can carry a flare event and availability flag | Cue and journal through standard slots. **No explicit flare state found in the source pack**. Keep this optional addition disabled for parity and B445T2 |
| Beacon `coc7_d100`, hidden rooms, painted evidence | System owns four tracks, thresholds, bonus/penalty and reward display. Pack binds background letters, door facts, aliases, cropped folio regions and cue recipes | Generic sheet, dice, artifact inspector, per-page crop metadata and weather. No filename tests |
| Manor `expedition` | Port `rules.step/tick/light`. A cycle completes only after all active seats have acted or passed. Keep events due, stay, time, rest, theater, exploration and encounter clocks independent | Top strip shows `cycle+1`, acted/pass indicator and localized light. Condition chip uses a stable condition ID. Moss progression mirrors `rules.py:631–634` at 24 and 720 game hours |
| Manor `reflection` | `offer` and `read` both require active seat, live frontier, reading phase, private chambers, healed glass and `mirror.network`. Authorize current angle and physical occupants. Use `spatial.MIRRORS` for eight normal rooms, kitchen top-down and west hall’s two angles. Exclude workshop, Blue Room and concealed corner. Darkness and physical occlusion differ | Compact button and modal with authorized picker, spectral recipe and neutral silhouettes. Wrong location, paused, catching up, ended or reset removes both offer and read. No change to party location or knowledge |
| Manor blind vials | Server keeps colors, remaining 3/1/2/1 for red/black/blue/purple, owners and effect map. `appendix` lists possible effects separately. Require individual `vial.<color>.identified` before joining an effect to a color | Item shows color word, neutral art and remaining uses only. No semantic slug in media, accessible labels, tooltip, options or errors |
| Void Ichor | Permanent reader-to-subject recognition restrictions for affected acquaintances including paused seats. Preserve spirit exceptions, immutable evidence and original subject IDs internally | Replace name/role, withhold portrait, suppress revealing entries, invalidate old surfaces and exports. See 4.6 |
| Dual commissions | Preserve `milo` and `ravens` as independently deliverable. Existing `deliver` checks evidence, knowledge and resolution. Awards are 100 per party member and 500 plus favor respectively | Public hook titles at synopsis, progress in drawer after opening, typed rewards in epilogue. No SAN label forced |
| Manor credits | Carry forward `ATTRIBUTION.md` including Yochai Gal, Adam Hensley, Yossi Krausz, Derek B., Cairn Press, historical Fog Harbor attribution, translation/conversion, spatial and art disclosures, original source and CC BY-SA 4.0 links. Append migration changes. Preserve exclusion of Robbi Burns artwork | Generic credits component in preface, drawer, ending and every edition. Keep Beacon rights separate. Its manifest lacks equivalent license metadata, so confirm permitted distribution before enabling public export |

Also port greenhouse exposure, shared doors/window, sheets, passage, shard, theater, grave, cure, room movement and entity events through the same ordered reducer. Use the existing `PICKS/COVER/SEAMS` and `PHYSICAL_COVER`, reciprocal `EXITS` and shared objects. A hidden passage and the supernatural mirror are independent. Reuse all artwork without authoring additional illustrations.


## 4.4 Character creation · 车卡 contract

A seat is a member ID. A character has its own ID. A template contributes content. An archetype defines admissible roles and hooks. User-entered names must render as text, including in the seat switcher that currently concatenates `other.name` in `seats.js:59`. The server may grant the same qualification to a pregen and a custom character. Display names, portrait filenames and biography never grant privileges.

### HTTP and revision semantics

Use same-origin authenticated requests, protected write requests and an explicit active seat selection for linked readers. `T = /api/v1/tables/{code}`, `I` as above, `C = I/characters/{character_id}`. Every write has `requestId` and carries the current generation on existing instances. Use `If-Match` for the referenced resource revision, returning the new ETag on success. Seat and table authorization is checked even when a request ID has been seen before. Browsers receive no reusable credentials in SSE URLs.

| Method and path | Input and result |
|---|---|
| `GET /api/v1/desk`, `GET /api/v1/books/{id}/synopsis` | Mode-filtered public library, current principal’s archive links and reviewed public book subset only |
| `POST /api/v1/tables`, `GET T`, `POST T/join` | Create with `{title,bookId,displayName}` when enabled. Resolve invite to minimal desk card. Join with `{displayName,role}` to receive membership and phase. First eligible preset join becomes host atomically |
| `POST T/keeper-invitations`, `POST T/keeper-invitations/{id}/cancel` | Host invites an allowed agent or reserves a human Keeper seat. Return invitation status |
| `POST T/replace-book`, `POST T/reset` | `{bookId,expectedGeneration}` with table ETag. Respect preset allowlist. Replacement prelaunch only. Reset follows 4.1 |
| `POST I/transitions` | `{op:"open" or "cast" or "back" or "start"}` with table ETag. Return new phase or structured blocking reasons |
| `GET I/cast`, `GET I/chargen` | Public template summaries, roster readiness, occupancy and system descriptor intersected with pack constraints. Omit private seed data |
| `POST I/characters` | `{mode,templateId?,archetypeId}`. Claim seat’s draft and any unique template in one write. Return 201, character ID, draft, revision and limits |
| `GET C`, `PATCH C` | Owner only. `{changes:{fieldId:value}}` for allowed inputs. Persist partial drafts, clear validation and readiness. Unknown fields fail. Conflicting tabs receive 409 with owner-safe current revision |
| `POST C/draws` | `{poolId,attempt}`. Check allowance and generate once. Return draw ID, faces, values, assignments permitted and remaining attempts. No editable result field |
| `POST C/validate` | Rehydrate server rolls, normalize, recompute points and derived tracks, check skill caps, names, portrait and hook compatibility. Return field errors or `{validationDigest,preview,rev}` |
| `POST C/lock`, `POST C/unlock` | Lock with `{validationDigest}`. Recheck revision, ruleset and book pins, resources and prerequisites under write lock. Save canonical sheet and private binding. Unlock only during casting, clearing digest, ready and tentative resource claims |
| `DELETE C` | Release draft/template and reservations while editable. Retain per-seat draw history. A locked character must first unlock |
| `POST I/members/{seat}/ready` | `{ready:true}` requires a locked character or assigned Keeper. A permitted controller acts for a specified seat. Host gets server-computed launch blockers |
| `POST I/epilogue/close` | `{signature?,stampId?}` or empty. Validate preapproved stamp, short plain display name and recognition policy, record once. A separate system task finalizes after deadline |

Use 403 for explicit forbidden operations, 404 for inaccessible private resources, 409 for stale versions, conflicts or occupied seats, 422 for field errors with stable codes, 429 for throttling. Return `{code,fieldErrors:[{fieldId,code,message}],rev}` without other readers’ values. Presence changes publish minimal revision hints. Expire abandoned pregame reservations under an announced timeout, with reconnect grace and a warning. Never free a reading seat because of a missed heartbeat.

### Descriptor, canonical data and binding

Example **proposed guided preset**, with illustrative house budgets. The PoC supplies pregens and existing checks, no standard custom point-buy schedule. Balance and approve each preset before enabling it. The descriptor is a closed list of fields and constraints. No executable formulas are sent to the browser.

```json
{
  "schema": 1, "system": "cairn_d100", "policy": "pregen_or_custom",
  "steps": [
    {"id":"identity","fields":["name","archetype","portrait"]},
    {"id":"numbers","fields":["method","attributes","skills"]},
    {"id":"motive","fields":["hook","reason","privateBio"]},
    {"id":"proof","fields":["derived","conditions"]}
  ],
  "fields": {
    "name":{"kind":"text","maxLength":24,"required":true},
    "archetype":{"kind":"choice","source":"allowedArchetypes"},
    "portrait":{"kind":"portrait","source":"allowedPortraits"},
    "method":{"kind":"choice","values":["budget","roll"]},
    "attributes":{"kind":"allocation","keys":["str","con","siz","dex","app","int","pow","edu"],
      "budget":480,"min":30,"max":80,"step":5,"drawPool":"abilities"},
    "skills":{"kind":"allocation","source":"allowedSkills","budget":120,"step":5,"max":80},
    "hook":{"kind":"choice","source":"allowedHooks"},
    "reason":{"kind":"text","maxLength":120,"visibility":"owner_keeper"},
    "privateBio":{"kind":"multiline","maxLength":500,"visibility":"owner_keeper"},
    "derived":{"kind":"tracks","readOnly":true},
    "conditions":{"kind":"badges","readOnly":true}
  },
  "draws":[{"id":"abilities","attempts":1,"count":8,"mode":"assign_once"}]
}
```

The example budget spends 480 total attribute points and 120 skill increments above supplied bases. Roll mode instead assigns a server-generated eight-value pool exactly once each. A sample server preset uses eight independent `(2d6+4)×5` draws for 30–80. Select the method before the first draw, then bind it to seat and instance. This proposed distribution is independent of the CoC preset. A ruleset may supply a fixed array, no dice, or a different occupational allocation. Descriptors include localized labels, allowed IDs, bases, units, valid choices and group limits resolved by the server. Unsupported required field kinds block installation. Render a native form with inline errors and a live remaining budget. The client’s arithmetic is advisory.

```text
draft -> validated -> locked -> ready -> launched
   ^       |             |        |
   +-------+-------------+--------+   edits before launch clear readiness
```

`validationDigest` covers canonical draft, system/pack pins, descriptor, roll IDs, archetype and constraints. A character lock freezes build choices. Gameplay changes only the current sheet through validated system patches. Preserve the launch version as an immutable event.

| Stored object | Example fields | Audience |
|---|---|---|
| Selection | `characterId, seatId, templateId?, archetypeId, portraitRef, method, allocations, drawRefs, hookId, reason, privateBio` | Owner during casting. Keeper receives authorized committed fields on launch |
| System sheet | `schema, attributes, skills, tracks:[{id,current,max?}], conditions, derived` | Server canonical. Owner UI gets labels, current values, thresholds and formatted changes. Public cast sees only approved summary |
| Private binding | `startRole, qualificationTags, publicHookIds, privateFactIds, backgroundCardIds, itemGrants, keeperContextRefs` | Stored server-side. Projected separately per audience |
| StartBundle | `seatId, characterId, sheet, binding, initialLocation, inventoryInstances` | Engine applies once keyed by instance, seat and grant ID |

**Worked examples.** An approved Beacon correspondent archetype may reserve the former Allen contact bundle. A custom reader receives the related note and starting objects once without becoming `allen`. David’s private letter is its own exclusive background. Ruth/Clara’s original Luck behavior is captured as setup draws where applicable. No reroll on reconnect. A Lockwood herbalist archetype grants `qualified_herbalist`. The cure predicate checks qualification or approved outside help plus the existing knowledge, timing and relative requirements. Both commissions remain available to every valid cast. The hook chosen for personal motivation does not disable the other. Scenario-critical facts must have a solo-compatible path.

The Keeper inbox contains actual committed characters, stable IDs, authorized motivations, qualification tags, current inventory, system summaries, recognition limits and private references indexed by seat. Narration targets IDs. A custom 林秋 receives no default David or Erin memories. Personal text is bounded, labeled untrusted player content in structured data. It is never interpolated into the trusted manual, system policy, file paths or rule expressions.

## 4.5 OCC, physical world and release

```mermaid
sequenceDiagram
  participant A as Reader A
  participant B as Reader B
  participant E as Engine
  participant K as Keeper
  A->>E: submit at world 7
  E->>K: promote A, issue command and epoch
  B->>E: submit at world 7
  E-->>B: queued with priority
  K->>E: ordered IDs, epoch, rolls, beats
  E->>E: simulate batch and retained tail per audience
  E-->>A: release first receipt
  E-->>B: release own safe receipt
  A->>E: continue to decision
  E->>E: advance world to 8, mark B for review
  B->>E: catch up through own snapshots
  B->>E: reconfirm at world 8
  E->>K: promote only after reader barrier clears
```

- `POST I/intents` takes `{requestId,baseWorldVersion,actionId,target:{handle,dir,x,y},itemHandle?,detail}`. Support target kinds self, ambient, point, zone and hotspot per descriptor. Browser positions are plate-relative percentages after removing letterboxing. Recompute hit with the reader’s current projected ellipses. Fog wins overlaps. Reconstruct labels, actor, skill values, valid items and direction on server. No client-provided effects.
- `POST I/intents/{id}/actions` takes `{op,revision,baseWorldVersion,...}` for revise, withdraw, yield and reconfirm. Preserve priority for edits, move yielded entries behind others on reentry, never silently replay stale choices. A stale head blocks promotion until resolved or yielded. An optional system initiative filter restricts eligibility. NPC turns go to the Keeper.
- `POST I/receipts` takes `{beatId,op,optionHandle?,text?}`. Continue consumes released snapshots first. Only a current frontier reader can release the next line. Only the designated reader may answer a response/choice. Preserve interjection, proposal, acknowledgement and ordered extra command IDs. Paused readers do not block promotion and catch up after return.
- Keeper publish validates `instance + generation + epoch + ordered command IDs` under the writer lock. Verify pending identity, action slot, ruleset roll receipts, entire new batch and retained tail. Release only the first eligible beat. A choice interrupts the tail. Resume revalidates it. Reject returns a private editable draft without advancing world time. Recovery increments epoch and invalidates old output. Duplicate request IDs never apply deltas twice.
- At release, apply scene transition, shared masks, per-seat overrides, object/effect and sheet changes, grants, recognition and journal events in the same transaction before per-seat snapshots. Each shared portal maps to one fact with multiple authored faces. Revisiting restores masks by scene and seat. Preserve `fog / blur / failed / cleared`, group edits and exact calibrated shapes. A turn decision finishes the active intent, increments world version and marks queued intents for review. Do not conflate SSE rev, OCC world version, epoch, chapter, game time, exploration cycle and system round.

## 4.6 Anti-spoiler projection and media delivery

**Invariant** — a reader receives only what was visible and known at the selected receipt, further restricted by what they are permitted to recognize now. A later discovery cannot rewrite an earlier view. A later memory loss can narrow a previous view. Physical truth, optical visibility, semantic identification and recognition are four different inputs.

```mermaid
flowchart LR
  A["Identity, instance, phase"] --> B["Seat cursor and journal ceiling"]
  B --> C["World at receipt and personal masks"]
  C --> D["Audience and knowledge at receipt"]
  D --> E["Current recognition restrictions"]
  E --> F["Safe text, slots and frame recipes"]
  F --> G["Final allowlist and media grants"]
  G --> H["State, inspector or edition"]
```

1. **Public boundary.** Publish separate allowlisted desk, synopsis and casting DTOs. No world module, raw book manifest, manual, secret credits notes, hidden widget strings, NPC portrait lists, future asset names, route graph or private clue data in markup, initial state, CSS, source maps or preloads. Review cover pixels independently. If the old north plate is unsafe, keep it as gameplay art and use the existing emblem on a typographic cloth cover.
2. **Ordered validation.** Simulate effects per beat for every affected audience, including paused readers who can later catch up. Apply that beat’s authorized grants and restrictions before checking text. Never borrow a later grant or another seat’s fact. Check shared text for every recipient, private text only for its recipients and shared physical effects for everyone affected. Include narration, actions visible to others, rejection reasons, labels, options, dice, captions, handouts, alt text, signatures, achievements and endings. Require tagged references and validated prerequisites for sensitive facts. Pack lexical checks supplement structured references. Ambiguous prose is withheld or returned to the Keeper for revision. Automatic text matching alone cannot guarantee semantic secrecy.
3. **Project from a positive schema.** Start from the reader snapshot, limit journal by `journalMax` and audience, derive safe scene labels and silhouettes, neutralize unknown contacts, replace semantic keys with opaque handles. Private beats produce a neutral placeholder for others only if timing requires it. No raw `environment`, pending payloads of other players, secret option keys, skill metadata or unopened room identifiers. Use explicit opaque reader-local subject handles where recognition could otherwise be inferred.
4. **Apply recognition last to all surfaces.** Bind entries to subject IDs and aliases at authoring. A new recognition restriction also filters historical search, player names, portraits, card images, party, old choices, NPC references, inspector, captions, notification text, drafts, epilogue and archive. Restrict further or omit when safe transformation is impossible. Recheck the visible render tree after extensions. Increment `policyRev`, clear affected client DOM, draft cache, active requests, object URLs, decoded images and secondary preview. Broadcast invalidation across tabs. Do not overwrite the authoritative journal. Already perceived or independently copied information cannot be recalled.
5. **Authorize pixels, not just paths.** Each asset index record names a local resource, digest, MIME, dimensions, kind, permitted audiences and reveal predicates. Deny directory serving, traversal and symlink escapes. Allow only reviewed public resources by digest. Private `GET /api/v1/media/{opaqueGrant}` requires session authentication and a short-lived grant bound to principal, seat, instance/generation, receipt or edition, resource variant, policy revision, expiry and nonce. Resolve server-side and recheck eligibility on every fetch. Private responses are `no-store`. Never ship the full original for a secret hidden by CSS, a crop, an SVG layer or a canvas overlay.
6. **Reuse original bytes safely.** Keep original JPG/WebP and geometry byte-for-byte in each pack. At future release build time classify each plate and patch. Where existing concealed plates and gated layers suffice, serve them directly. For baked-in secrets, prepare deterministic, occluded delivery copies or disjoint safe tiles from existing artwork and existing masks offline. These are mechanical derivatives, with no new artwork. Withhold overlapping sensitive pixels until all applicable conditions permit them. Apply soft feathering only outside the protected core. Occlude hidden portions of layers, sprite sheets and folio atlases as well. A missing safe variant yields a neutral placeholder and release failure for that scene. No image processing on Aliyun. No derivatives were made for this design pass.
7. **Shared rendering.** The safe manifest supplies ordered plate, crop, patch, sprite, glow and mask operations with normalized bounds, approved sources and alt labels. Preserve deterministic noise, scale and fog-last precedence. Client lighting changes presentation only. Decode the current face, then at most one eligible neighbor under a small memory cap. Never speculate on future scenes. Reuse the exact receipt recipe for replay.

A representative check for Beacon is a reader outside an unopened room. The door can be selected by a physical description. Neither room name nor interior pixels, clue titles, route ID, accessible text or filenames are available. Opening the door changes physical state. Identification is a separate grant. A second reader waiting on the prior beat still sees their earlier door. Apply the same test to a mirror reading a remote scene through its own visibility rules.

## 4.7 Native chronicle and bound archive

The canonical material is the ordered released event ledger plus authorized historical snapshots. Save exact submitted/resolved text, including meaningful whitespace and markup, speaker ID, event type, roll inputs and faces, timestamp, chapter, audience, subject references, unlock sequence and frame reference. Drafts, unreleased beats, operational payloads and Keeper notes never become chronicle entries. One renderer may group consecutive entries but must retain a lossless mapping to source IDs for its authorized audience.

```json
{
  "format": "storybooks.edition/1", "editionId": "ed_27",
  "title": "本局书名", "perspective": "personal",
  "chapters": [{"number":1,"title":"第一章","first":"e1"}],
  "entries": [
    {"id":"e1","kind":"narration","speaker":"守秘人","text":"你听见一声轻响。",
     "frame":"f1","origin":"live"},
    {"id":"e2","kind":"roll","speaker":"林秋","text":"观察",
     "card":{"label":"观察","result":"32","threshold":"55","grade":"成功"}}
  ],
  "frames": [{"id":"f1","media":"m1","alt":"门边的微光","direction":"东"}],
  "media": [{"id":"m1","mime":"image/jpeg","file":"media/001.jpg"}],
  "colophon": {"durationSeconds":8040,"signatures":[],"creditsRef":"credits.txt"}
}
```

The example illustrates a public-safe serialization. Store source-to-edition mapping, pinned build, ledger hash, per-resource hashes and full provenance privately. Use contiguous local IDs to avoid revealing omitted events. Approved personal editions include only that reader’s projected words and media. Shared editions, if enabled, use the intersection across all participating readers, omit whispers and private actions, and require consent. An organizer has no automatic omniscient edition. For memory gaps, exclude restricted text entirely from the downloadable payload, including metadata, thumbnails, PPTX notes and hidden DOM. “Verbatim” applies to authorized text. Mark authorized neutral substitutions as editorial placeholders.

| Interface | Result |
|---|---|
| `GET /api/v1/editions` | Authenticated principal’s authorized shelf, independent of current room code |
| `GET /api/v1/editions/{id}`, `GET /api/v1/editions/{id}/pages?after=...` | Immutable contents, paged replay, eligible media and credits. Bookmark preference is a separate mutable user record |
| `POST /api/v1/editions/{id}/exports` | `{format:"html" or "pptx" or "json",requestId}`. Return existing artifact or 202 and job ID. Recheck grant at enqueue and download |
| `GET /api/v1/exports/{jobId}`, `GET /api/v1/exports/{jobId}/file` | Status, size, digest and streamed download with neutral filename. Expired derivatives can be rebuilt from sealed inputs |

HTML is self-contained for offline reading, escaped and paginated with continuous/slide modes and zoom. JSON contains structured events, rolls, approved media manifest, embedded media bytes for portable mode and credits. PPTX uses editable text runs, repeatable chapter layouts, native continuation pages and embedded approved frames, with no external relationships. Bundle the actual credit text in every format. Keep separate source hashes for raw text and rendered runs. Preserve original roll records without inferring missing alternatives. Test Unicode, bold runs, long lines, repeated folios, overflow and accessible reading order.

Generate canonical manifests by streaming on the server. Large HTML media packaging and PPTX layout/OOXML assembly use a **pull-only publication job** on an approved separate worker with read access only to that edition’s sealed material and narrow result upload. No model, campaign database or Keeper credentials. A small stdlib ZIP/XML writer can reuse the existing relationship and shape audits. Optional browser rendering and media verification stay offline. Reject incomplete media, retry interrupted jobs and publish files atomically. An unavailable worker leaves the native bound reader and JSON usable.

## 4.8 AI Keeper and Option A

**Deployment constraints supplied by the owner** — Aliyun `47.104.97.88`, 1.7 GiB host, game service below 192 MB, preset-only production, one-way outbound transport from `270kplus` and zero new listeners there. The older webhook deployment guide is historical. A worker without an HTTP server can still have a listening forwarding socket if its tunnel uses `ssh -L`. The example at `agent_worker.py:6–7` therefore needs a different transport for the literal zero-listener target.

```text
Players -> existing Aliyun HTTPS edge -> loopback game service -> SQLite
                                               ^
                                               | room-scoped HTTP, SSE stays at edge
270kplus  worker ---- outbound SSH direct channels or approved HTTPS ----+
           |  stdin/stdout only
           +-- isolated agy -> stdio kp_game MCP -> outbound scoped channel
           +-- optional independent publisher -> edition jobs only
```

Use an outbound SSH client connection with direct stdio forwarding (`ssh -W` to the approved game loopback endpoint) for each bounded transport stream, or an existing authenticated outbound HTTPS endpoint where permitted. No local port forward, reverse port, local multiplexing socket, callback, monitoring server or local gateway. A 25-second poll and room calls need independent channels so a pending poll never blocks a reply. With stdio forwarding, replace URL-only `urllib` calls in worker **and MCP** with a small request/response transport over the pipe, using a fixed destination, verified host identity, timeouts and bounded bodies. A trusted supervisor owns the SSH process. For the room tool, a fixed stdio launcher passes the connected data pipes to the MCP process. The MCP process retains its no-subprocess contract and has no access to tunnel credentials. No shell tool for the Keeper. Use approved existing coding-plan authentication without a new gateway. If an existing host-wide listener exists, validate the zero-listener condition for this deployment’s processes, without changing unrelated services.

### Protocol continuity

1. Retain `GET /api/agent/work?cursor=<cursor>&wait=25`, unchanged control/room separation, invitations, assignments, closed records and condition-variable wakeups. Full reconciliation on start/reconnect, bounded jitter on failures, no lock or SQLite connection held while waiting. Keep `room, generation, phase, pending, epoch`. Add `instance_id, book_id, book_version, book_digest, ruleset_id, ruleset_version, ruleset_digest, contract_version, manual_digest`. Advertise protocol version. Map pregame to wire `phase=lobby` and active reading to `phase=in_game` for the current dispatch guard at worker lines 490–493. Send actual lifecycle separately as `book_phase`. On epilogue emit a generation-specific closed-work record and drop the assignment while the reader archive stays open. Compatibility adapter derives old `scenario, scenario_version, rules_digest` only for old games and workers during drain. Never pretend a v2 composite manual is the v1 digest.
2. `agent_api.py` becomes transport handlers calling injected Keeper ports. Preserve `GET /api/agent/invites`, `POST /api/agent/invites/{id}/{accept|decline}`, `POST /api/agent/status`, `POST /api/agent/rooms/{code}/token` and control-only `recover`. Scope tokens to account/agent, table, generation, instance, expiry and active Keeper assignment. Recheck inside each mutation. Close/reset invalidates outstanding tokens and in-flight turns. Disable the legacy authority exception. Select the correct protocol pool before accepting invitations.
3. `agent_worker.py` keeps per-account polls, per-room serialization, bounded global semaphore, token refresh, repeated pending checks and private status file. Compare assignment, token issuance, inbox and locally installed identity before dispatch. Missing fields, mismatched pins or missing manuals stop that assignment visibly. Provision `account/table/generation/instance/buildDigest/manualDigest` uniformly. Cache tokens, conversation IDs and MCP settings only within that identity. Drop old generation state on reset. Never resume an old conversation on partial equality.
4. Compose exact trusted UTF-8 bytes in deterministic order with length-prefixed sections and stable separators. **Platform base** holds tool limits, untrusted-input policy, audience rules, ordered command fencing, reject and recovery. **Ruleset manual** supplies creation and check semantics, valid conditions and roll receipts. **Book manual** supplies scene geography, private introductions keyed by start roles, extensions, language and endings. Verify component hashes and SHA-256 of the rendered `AGENTS.md` before spawn. Deliver actual player data only through the inbox. A book cannot broaden tool authority. Data-only user packs contribute vetted structured content, never arbitrary privileged instructions.
5. `kp_mcp_server.py` stays a stdio adapter. Keep seven tool names. `kp_get_inbox` → `inbox` includes all locked participants, current actor, eligible actions, individualized knowledge, grants, recent journal, pending IDs and epoch. `kp_get_scenario` → `scenario` returns the pinned Keeper reference, geometry and registered extension schemas. `kp_roll_dice` → `roll` delegates to system resolution with command/epoch and returns an immutable roll ID. `kp_publish_beats` → `publish` consumes allowed IDs and verifies `extra_cmd_ids`. `kp_reject_action` → `reject` validates a safe reason. `kp_set_masks` → `mask` and `kp_update_notes` → `notes` use fenced, versioned operations. World-affecting changes require the ordinary reducer. Private notes never enter the projection. Human Keeper uses identical validation.
6. After a timeout, fetch inbox before retrying. If commands have changed, skip stale output. No automatic invented rolls or default fallback book. Track only operational IDs, latency, status and error classes in logs. Keep secrets out of shell arguments, URLs, status files and build archives.

### Resource envelope to prove

Keep online runtime Python stdlib, SQLite and plain ES modules. Replace unbounded request/thread growth and per-client quarter-second SQL loops (`server.py:222–248,490`) with bounded request slots and a shared revision notifier. Cap active SSE streams and reserve worker/short-request capacity. Use paged journals, small SQLite caches, incremental checkpoints and chunked media reads. No decoded plates, browser runtime, inference, Pillow, full export buffers or pack-wide image preloads on Aliyun.

| Proposed game-unit target | Budget |
|---|---:|
| Python, compiled catalog, loaded hooks | 40 MiB |
| SQLite caches and active transactions | 20 MiB |
| Bounded HTTP/SSE/poll workers and buffers | 32 MiB |
| Projection, hot snapshots and seal batches | 24 MiB |
| File-cache and variable headroom | 28 MiB |
| **Planning total** | **144 MiB** |

Target `MemoryHigh=176M` (about 184.55 decimal MB), subject to measured headroom and any stricter existing limit. This is a pressure threshold, not a measured peak or a hard cap. Gate release on cgroup peak below 192,000,000 bytes, no OOM or sustained pressure, acceptable co-tenant latency and no swap growth under the agreed concurrency. Start rehearsal with four tables × four players plus Keepers, simultaneous SSE, reconnects, long polls and a seal. Tune caps from measurements. Never increase limits or run a second full stack on the shared host merely to pass a test.


# 5. Migration and verification · M0 → M5

## 5.1 Baseline locks established during this design pass

Read-only inventory, **no new artwork**. Preserve all originals, including alternate and unused plates. Classify delivered variants separately. File counts are observations of this tree, not a claim that every file has undergone visual review.

| Source | Bytes and contents | SHA-256 of sorted inventory |
|---|---|---|
| `assets/` | 53,534,282 bytes, 149 files. 133 JPG, 8 PNG, 4 SVG, 2 WOFF2 and 2 text licenses | `18da06a4955fd6fec3c0079174826deb22ef1a235b86383edf3f2ddb4fc688a5` |
| `scenarios/lockwood/assets/` | 28,030,188 bytes, 179 WebP. 76 cardinal, 3 inspection, 39 layers, 18 pack sprites, 26 items, 10 portraits, 6 cards, 1 cover | `e490b3e1e08071f3cf1911b4eae27e3f112667c3aeb9b57096980671339fc1a4` |

Inventory algorithm per tree — sort original relative POSIX paths including the listed prefix, concatenate UTF-8 lines `path + TAB + lowercase SHA256(file bytes) + LF`, then SHA-256 that stream. Compare renamed destinations through an explicit source→destination map. Preserve old geometry sources, `tests/spatial-lock.json`, `scenarios/beacon/scenes.py:281–291` snapshot compatibility, `SPATIAL-AUDIT.md` and `LOCKWOOD-FLOORPLAN.md` in migration evidence. Hash canonical per-view mask/anchor coordinates and render order independently of renamed paths. Preserve all ten Beacon positions × four views, including actual path exceptions, and nineteen manor positions including distinct 3a and 3b.

**B445T2 replay contract.** `exports/B445T2-session-log.json` SHA-256 is `f85a71ff1d5eda075f1a023bf5aa1bdd731554ec493fb05600f68aa01bb0b202`, matching `archive_source` in the rehearsal database. Stored columns match the JSON source for 42 commands, 261 journal rows and 155 story beats. The JSON also has parsed convenience fields. The journal spans 33 rounds and includes 34 player actions, 8 player story choices, 29 dice rows, 32 clues and one rejection. `rehearsal/frames/david-auto.json` lists 155 frames. All 155 file hashes matched the index. `visual_events` has 45 `B445T2:reviewed` and 110 `B445T2:carry` rows. These overlays are reconstruction, not original session testimony.

Import this as an immutable personal edition, with explicit mapping from legacy David to an opaque seat. Use original journal order and receipt ceilings, preserve captions and frame direction, label reconstructed visuals, never synthesize missing die faces. The old exporter’s label predicate matches 33 rows. Keep an optional compact grouping with an expand affordance, and an exact transcript retaining those rows. Retain the original 36-slide verbatim deck as a comparison artifact. New pagination may differ. Compare coverage, text, sequence, illustration and credit associations. Do not run legacy reconstruction against production files or make archived material public by room code.

**Design verification performed** — The lifecycle DDL was executed in an in-memory SQLite database with foreign keys enabled. A sample cast moved through launch, epilogue, seal and a fresh generation. A second unfinished copy, duplicate Keeper, bound-instance edit and edition deletion were rejected. The old edition grant remained available after reset. All JSON examples parsed. This verifies schema mechanics and fixture evidence only. Production memory, accessibility, semantic redaction, runtime integration and cutover remain acceptance gates.

## 5.2 Milestones and exit criteria

| Milestone | Work in a future authorized implementation | Gate before promotion |
|---|---|---|
| **M0 · Freeze and isolate** | Create a separate `story-books` repository after naming decision. Record source revision, artifact map, game fixtures and test baselines. Copy via read-only sources and consistent SQLite backups including committed WAL state. Exclude secrets, sessions and generated runtimes from releases. Establish neutral configuration and CI | Two identical inventory runs, reproducible B445T2 counts, restore rehearsal, documented license ledger and old service rollback baseline |
| **M1 · Empty platform** | Build five-layer skeleton, migrations, catalog compiler, desk through binding, fake Keeper and a small freeform contract fixture. Add phase APIs, authority, SSE and OCC first. Implement data-only capability loading | Empty catalog starts cleanly. Freeform seat finishes without skills, percent dice, weather or custom CSS. Concurrent launch/reset tests pass. No runtime legacy imports |
| **M2 · Beacon parity** | Move all root book art and geometry by mapping, extract `coc7_d100` and Beacon seed/recipes. Split manual. Port pregens, background cards and old KPs’ object state. Import B445T2 and compare playback before allowing new mechanics | 40 directions and visibility hashes, all four pregen flows, correct unoccupied David behavior, scoped clues and equipment, all 155 frames and all original transcript rows reconciled |
| **M3 · Manor parity** | Move entire Lockwood pack and credits, adapt `cairn_d100`, normalize `step` and replace shared mirror/HUD/condition/recognition code with capabilities. Run both games simultaneously | 76+3 views, complete asset map, two-angle blind corner, independent clocks and hooks, solo alternative, paused-memory cases and both books’ endings. Add/remove a third book without a core diff |
| **M4 · Workshop and editions** | Enable approved guided rulesets, linked seat controls, custom binding, Keeper context, signatures and durable personal archives. Integrate download job worker and accessible book shell | Full desktop/phone E2E for each policy, cross-reader privacy assertions, credit parity and file audits. Crash/retry seal at every durable boundary. Reset twice and open both old editions |
| **M5 · Rehearse and cut over** | Deploy a versioned candidate in isolation, rehearse Option A with stubs then real approved test accounts, measure constrained load, canary one fresh preset of each book and expand by table | Real turn, restart, reconnect, stale-generation refusal, reset, full binding and download succeed. Capacity and co-host health gates pass. Rehearsed rollback preserves every accepted write |

**Legacy data routing.** Map `beacon → lightless-beacon`, `lockwood → lockwood-manor` only in the importer. Preserve old build version, manual checksum, table code and monotonic generation as provenance. Never assume unknown rows belong to Beacon. Quarantine ambiguous saves. For audited old Beacon-only fixtures map `investigator_json` to David and other seats to their own sheets, retaining inactive/unused distinctions. For Lockwood import the actual seat sheets, ignoring the compatibility singleton. Resolve receipts by stored actor, command slot and roster evidence. Ambiguous actor matches require review. Preserve queue priority, revisions, epochs, intentions, retained tails, journal limits, overrides, `scene_memory`, legacy `scene_states`, facts and provenance. Reissue interactive sessions. Prefer draining ongoing games to converting a live pending command. Never replay a completed game into current rules to infer what readers knew.

## 5.3 Automated acceptance matrix

The following are **future runs in an isolated test tree**. Some original harnesses create temporary folders inside their source tree. Copy and adapt them first. Do not invoke them in the protected PoC.

| Suite | Concrete assertions |
|---|---|
| Python contract checks | `python3 -B -m unittest discover -s tests` in the new repo, plus explicit script runners for original non-discoverable suites. Adapt `tests/registry.py`, `migration.py`, `multi_scenario.py`, `spatial.py`, `lockwood_spatial.py` and `lockwood_art.py`. Assert immutable catalog, missing pins rejected, registry isolation, reciprocal exits, sightlines, visibility and rollback |
| Boundary lint | Walk Python AST and JS module imports, inspect HTML, CSS selectors, client resources and production defaults. Reject named packs/actors, `BEACON_*`, `LEGACY_SHEET`, old brand, story paths, `/api/mirror`, named object/condition keys, hardcoded stat tracks and branches using book identity in platform, engine, web and worker. Allow identity as opaque data. Allow literal content in packs, rulesets as appropriate, import tools and fixtures only. Remove each pack independently and run the other |
| Transaction tests | Race two claims, duplicate draws, simultaneous edits and launch, abandon stale preparation, disconnect/reconnect, same display names, extra seat, delegated control and removal. Inject failure after validation, first release, staged manifest, seal and export. Verify idempotency, no duplicate roll/award, no orphaned active slot or partially visible instance |
| Per-reader tests | Two active seats plus paused reader. Inspect projected bytes, events, resource index, DOM, accessibility tree, alt labels, errors, search results and all export internals at synopsis, casting, closed door, private reveal, newly forgotten and bound. Assert no recipient inherits another’s information. Test memory change during modal load, stale asset grant, and missing safe plate |
| Playwright | Port `tests/table.cjs` harness, `lobby.cjs`, `panorama.cjs`, `scenes.cjs`, `vision.cjs`, `occ.cjs`, `story.cjs`, `phase.cjs`, `lockwood_ui.cjs` and `chronicle.cjs`. Run 1440×900 and touch 390×844, add 320 px, landscape, reduced motion and 200% text. Verify every stage, deep links, keyboard-only controls, IME, safe areas, close/reopen, view geometry and no horizontal overflow or uncaught errors |
| Chronicle | Compare authorized text and event IDs before/after serialization, first-reveal sequence, frames, roll detail, signatures and credit text across in-browser, HTML, PPTX and JSON. Parse ZIP/XML, unique relationship and shape IDs, media hashes, overflow and absence of hidden private data. Reopen offline without external requests |
| Option A | Adapt `cloud_stack/verify_option_a.py`, `verify_anti_spoiler.py` and the real-model portion of `verify_live_coding_plan.py`. Keep webhook `verify_local_stack.py` as legacy comparison only. Local connected poll wake p95 target under 250 ms per existing harness. Measure network and model latency separately |

## 5.4 Live rehearsal, cutover and rollback

1. **Baseline.** Measure existing game workload, disk/WAL space, proxy routing, memory pressure, and service health for `paseo-relay`, `public-info-portal` and `beszel` using approved monitoring. Record process start times and availability. No host reboot, package replacement, shared firewall changes, co-tenant unit changes or shared proxy restart.
2. **Prepare separately.** Use a new release directory, isolated state, service account, runtime ID, loopback endpoint and worker scope. Keep old binaries, assets, sessions and storage intact. Where dual operation would exceed measured headroom, run the candidate on a temporary separate host behind the existing routing tier. Do not depend on fitting two full stacks into the game budget.
3. **Verify on dedicated presets.** Use non-player invites and separate account mappings. Verify no public creation/list, correct agent acceptance, generation, manual digests, pregen and custom contexts. Submit one real turn per book, interrupt the worker, reconnect with pending commands, exercise concurrent seats, inspect delivery and close one campaign while offline. Confirm repeated notifications do not duplicate turns. Reset and verify old token denial, fresh conversation and surviving personal edition. Check for zero deployment-owned listening sockets on `270kplus`. Monitor memory, 5xx, SSE recovery, queue age and co-host probes throughout.
4. **Route by ownership.** Use a game-only route map at an existing reload-safe ingress. Pin HTML, versioned assets, API, SSE and worker assignments to the same owner for the lifetime of each instance. Use distinct versioned paths for new traffic. Preserve old deep links and keep existing streams on the draining backend. Disable new allocations on the old owner for each migrated preset before new admission. Check that only one side accepts writes. No mirrored adjudication or shared writable DB.
5. **Expand gradually.** Move fresh tables first, then idle presets, then finished tables after backups and archive comparison. Apply a validated graceful route update only if necessary. If the shared ingress cannot change without interrupting unrelated services, use an isolated game endpoint until safe routing is available. Require uninterrupted co-host checks and unchanged unrelated service start times. Stop expansion on any privacy failure, divergent ledger, duplicate turn, persistent SSE failure, budget breach or co-host regression.
6. **Rollback.** Route fresh admissions back to the previous verified release. Leave accepted new instances pinned to their compatible writer or restore a compatible release from the same schema generation, replaying the validated durable tail. Pause affected writes if integrity is uncertain. A pre-cutover snapshot alone would lose new play. Keep old immutable editions and grants. Retire the old game endpoint only after streams drain, restore checks pass and no active owner remains.

## 5.5 Owner decisions before implementation

| Decision | Recommended starting point | Alternative or consequence |
|---|---|---|
| 1. Repository and remote | New sibling `/home/paseo/workspaces/story-books` with remote named `story-books`. Leave `sgstory-books` and its existing stories intact | Rename the existing repository only with a history, remote and link migration plan |
| 2. 车卡 depth | Release pregens plus guided, book-approved archetypes after balance review. Retain pregen-only switches per book | Introduce unrestricted character rules in a later version, or launch both packs pregen-only |
| 3. Preset archive policy | Auto-bind completed copies before reset. Default to personal editions, optional signatures, 24-hour deadline with early seal when everyone closes | Approve retention interval, guest recovery rules and whether unanimous consent enables shared editions |
| 4. Distribution | Private authorized downloads when the pack permits them. Preserve Lockwood attribution and review Beacon distribution terms before enabling public sharing | Keep specific packs in-browser until distribution scope is resolved |
| 5. Beacon scope | Preserve existing lighthouse constraints and keep flare capability off for parity | Author an explicit optional signal mechanic in a separately versioned edition |

**Definition of done** — A reader can open a volume, choose or build a legal character, play through a private and shared discovery, close the book, then read exactly their authorized chronicle after the table resets. A new book can deliver that same journey without modifying shared game code, shell markup, deployment settings or another book.

