# A feature list and pictures for every app and site

Definition: [A feature list and pictures for every app and site](README.md#a-feature-list-and-pictures-for-every-app-and-site).

Every app and website project has a `features/` folder. In it is one list, with a row for every feature we have,
every feature we plan and every competitor feature we lack, plus a page for each feature we have or are building,
and two pictures drawn from the list. Owner looks at the wide picture: the steps of the user's journey run across,
the versions run down, and each feature is one coloured card. The agents read the list and the pages and work from
them at every step. This studio has its own map, in this folder.

**State: live since 12 Nov 2026.** Proved 13 Nov 2026: six project maps passed the drawing tool's check. The PDF
copy (19 Nov) passed qa-verifier on the sample and Aide Journal's map, and on Owner's iPad the same day: "it is
perfect". The Mac app's expanded view is not confirmed yet.
Picture: `SummerCloude studio Map.png` in this folder, the studio's own map. The made-up model is
`../reference/feature-map-sample/features/Receipt Keeper Map.png`.

## Sub-features

- **The list** (`features/README.md`). One row per feature, in the order a user meets them. Its columns: feature,
  area (the step of the journey), who has it, whether users expect it, our decision (keep, copy, do better, skip),
  version, state (live, building, planned, idea, skipped) and the date it was last proved. Owner decides each
  row's decision and version. Claude recommends, with evidence.
- **What each feature is.** Under the table, one short definition per row: what the user can do and why, what it
  includes, and where the next feature starts, so the meaning stays the same when read months later (Owner, 22 Nov
  2026). Each row's name links to its write-up, one click from the table. The drawing tool names every row without
  one, and every row whose link misses it.
- **A page per feature.** What the user sees, its sub-features, every way to reach it, how to try it with the
  result that proves it, and the traps. It is written before the feature is built and says what "done" means.
- **The pictures.** The wide board (areas across, versions down) goes to Owner as `<Product> Map.pdf` with every map he
  approves and with every report: vector, so it is sharp at any zoom, and sized so the Claude app's preview opens
  it ready to read, with no clicks. `<Product> Map.png` is
  the same board as an image. `<Product> Map (phone).png` is upright and is sent only when he asks for it. Each
  picture is named after the product in the list's `# ` heading, such as `Easy Keyboard Map.pdf`, so several maps
  open at once are told apart (Owner, 22 Nov 2026: "else when opening multiple files will be confusing which is
  which"). Colours: green is
  live, blue is being built, amber is planned, grey is an idea, a dashed outline is skipped. A filled competitor mark
  means they have it and we do not yet. A red "NOT PROVED" means it is live with no proof.
- **The check.** The drawing tool with `--check` writes nothing. It says whether the pictures still match the list.
- **It refuses a list that contradicts itself.** It names the row and draws nothing.
- **Private.** It never sits in a folder that gets published. For a website, the map sits in the site's folder
  outside `public/`, the only part that is published, and never in Knowledge (rules file, "Knowledge").
- **A project without one** sets it up at its next planned job: today's features, pages for the three to five main
  ones, and the pictures. Competitor rows come with the research for the next version.

## How a user gets to it

- Owner: the wide picture arrives with every map he approves and with every report.
- In any chat for a project, ask to see its feature map.
- The files: each project's `features/` folder, and this one for the studio.

## How to try it

Work on a copy in a folder the test makes itself, never on a project's own list.

- **Draw.** Copy `/Users/you/Summercloude/claude-agents/reference/feature-map-sample/features/README.md`
  into the throwaway folder, then run
  `/usr/bin/python3 -I /Users/you/Summercloude/claude-agents/tools/feature_map_view.py <the copy>`.
  Look for five "wrote" lines: `Receipt Keeper Map.svg`, `Receipt Keeper Map.pdf`, `Receipt Keeper Map.png`, `Receipt Keeper Map (phone).svg`,
  `Receipt Keeper Map (phone).png`. Open `Receipt Keeper Map.png`:
  five areas across (Capture, Organise, Find, Share, Account), versions 1.0, 1.1 and 1.2, then Later and Skipped.
  Open `Receipt Keeper Map.pdf` and zoom in: the same board, one page 0.875 times the width in the "wrote … Receipt Keeper Map.svg" line, and
  the text stays sharp. Opened in the Claude app's preview, it shows at 100%, or fitted to the pane's width when the
  pane is narrower, with no clicks.
  `sips -g pixelWidth "Receipt Keeper Map.png" "Receipt Keeper Map (phone).png"` gives the width in the "wrote … Receipt Keeper Map.svg" line for the
  first, and twice the width in the "wrote … Receipt Keeper Map (phone).svg" line for the second.
- **Check.** The same command with ` --check` at the end prints "The pictures match the list." and exits 0.
- **Catch a stale picture.** Rename one feature in the copy and run the check again. It prints "OUT OF DATE: Receipt Keeper Map
  and Receipt Keeper Map (phone) no longer match the list. Draw them again." and exits 1.
- **Catch a missing definition.** In the copy, change the heading `### Tags` to `### Labels` and run the check. It
  prints "1 of 11 features have no definition under "## What each feature is": Tags" and "Definitions with no row
  of that name: Labels". These lines only inform: they don't change the exit code.
- **Catch a bad row.** In the copy, change the state of "Team sharing" from `skipped` to `live`. Drawing stops with
  "The feature list has 2 problem(s); nothing was drawn" and names row 9 twice: a skipped feature needs both
  decision skip and state skipped, and a live feature needs a version number.
- **Check every project.** Run the check on each project's `features/README.md`. Each should print "The pictures
  match the list." (14 Nov 2026: all 20 maps matched: the 13 `features/` folders under Summercloude and the 7 maps in Knowledge.
  19 Nov 2026: all 24 `features/` maps under Summercloude matched; the Knowledge maps no longer exist.)

## Gotchas

- Until 13 Nov 2026 the check called a picture stale when its "Drawn" date had wrapped onto a second line and the
  day had changed, with no change to the list (the sample's phone picture did this). The check now redraws with
  the date already in the picture. After changing the drawing tool, run the check on every map.
- The note `feature-map.md` is copied into `~/.claude/rules/`, not linked. An edit made to the copy there must be
  copied back into this repo's `rules/`. On 13 Nov 2026 the two had drifted, and the repo was brought up to date.
- Until 22 Nov 2026 every project's pictures were named `map.svg`, `map.pdf`, `map.png`, `map-phone.svg` and
  `map-phone.png`, the names the notes below still use. Drawing a map deletes those old names beside it, so a
  folder never holds the same map twice. A list whose heading changes leaves its pictures under the old product
  name; delete them by hand.
- The tool reads only the first table with a Feature column. A link in a feature's name is drawn as its text only.
- A red "NOT PROVED" is the honest state of a live feature with no dated proof. It is not a fault of the map.
- Zoomed in, the Claude app's picture viewer shows one PNG pixel as one screen point. Until 14 Nov 2026 `map.png`
  had two pixels per point, so zoomed in it was twice its intended size and spread past the screen; fitted to the
  window, its text was too small (Owner: "resolution is too big"). The wide PNG now has one pixel per point; the
  phone PNG keeps two, because a phone fits a picture to its width. The check compares only the SVG, so it cannot
  see the PNG size: a map drawn before 14 Nov keeps its double-size PNG until it is drawn again.
- That one-pixel PNG is blurry when zoomed, on an iPad and in the Mac app's expanded view (Owner, 19 Nov 2026:
  "keep the resolution but reduce the display size"). Tested 19 Nov in the app's browser engine (Chrome 156): it
  ignores a PNG's density marks, pHYs and a correctly formed EXIF block alike, so a sharper PNG shows bigger. A JPEG
  with the same EXIF block shows at half its pixels, but is sharp only up to twice the zoom. (A first test wrote
  the full pixel size into the EXIF block, which the HTML standard says a browser must ignore.) So since 19 Nov
  the tool also writes `map.pdf`, a vector copy at half the drawing's
  size made with the Mac's own WebKit (`tools/svg2pdf.swift`), and that is what Owner is sent. The check does not
  look at the PDF: a map drawn before 19 Nov has none until it is drawn again.
- The PDF can feel slow to open on Owner's device (19 Nov 2026: "I find the pdf kind of slow in loading"). On the
  Mac, in the app's browser engine, it showed at once (58 KB, against 912 KB for the PNG). An SVG of the same map
  at the same half size was sent to compare. Owner chose the PDF ("PDF"), because the SVG showed at the wrong
  size on his device ("svg has size issue"): its fixed 1,142-point width cut off the right side on an iPad-width
  screen. An SVG with no fixed size, only its proportions, fits any screen in the app's engine (tested at desktop,
  tablet and in a 900-wide box); on his device it was "About the same. Just keep to pdf" (19 Nov 2026). So the
  PDF stays; an SVG is not the answer to its speed.
- The PDF's page size is the size the Claude app's preview opens it at. That preview is Chrome's own PDF viewer: it
  opens a page at 100% when the page fits the pane's width, and fits it to the width when it doesn't (tested 21 Nov
  2026 in the app's browser at Owner's pane width, 2,125 points: the half-size Mouse Aide map opened at 100%; the
  new one opened fitted to the width, at 98%). At half size Owner zoomed each map to 175% to read it (21 Nov 2026,
  with a screenshot: "i have to click a few times to view it properly"), so since 21 Nov the PDF is drawn at
  0.875 of the drawing (0.5 x 1.75). Owner opened the redrawn Mouse Aide map: "Right size" (21 Nov 2026). A viewer that fits the page to its width, such as an iPad's, looks the same
  at either size, because the PDF is vector (not re-checked on the iPad). Every project's `map.pdf` was redrawn at
  the new size on 21 Nov, except the website's, which another chat had open: it changes at its next drawing.
  A board too wide for the pane opens fitted to the width (the studio's ten areas opened at 81% beside the page
  thumbnails), because a bigger page would need sideways scrolling.
