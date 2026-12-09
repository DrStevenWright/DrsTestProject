---
name: drs-asset-find
description: Find candidate assets for a DrsXr test or showroom map from a brief - searching Poly Haven, ambientCG, Kenney and engine content, ranking them by fit and Quest cost - and publish a private shortlist page for the user to pick from. Use when the user needs a model, material or skybox for a DrsXr map, or asks to find, search for, source or suggest assets. After the pick, run drs-asset-fetch.
---

# Find assets for a brief

Find turns a brief into a ranked shortlist page. The user picks from it; nothing is downloaded before that.

## The brief

Get these from the user, asking only for what is missing:

- what the object is
- its role: scenery, or something pushed or touched
- its style: realistic, or a toy look
- its rough size in cm
- the map it is for

Realistic objects come from Poly Haven and ambientCG; abstract stylised ones are made in step 3. Kenney is only for a toy look. Licence rules are in `Plugins/DrsXrTestContent/CLAUDE.md`. Check the sources' licence pages again if they haven't been checked recently (the step 2 plan records the date).

## Search

```
python -I .claude/skills/drs-asset-find/scripts/find_assets.py "<query>" --type model|material|hdri [--size W D H] [--limit 8] [--sources polyhaven,ambientcg,kenney] > <scratchpad>/find.json
```

- **Sources:** Poly Haven (its own ranked search), ambientCG for materials and HDRIs, and Kenney when `kenney` is added to `--sources`. Kenney covers kits already in DrsAssets, by their model names, and kits on Kenney's tag pages.
- **Ranking:** each candidate gets a `score` from relevance, size fit against `--size`, and cost. Cost uses 10,000 triangles as the guide for one prop, within the ~1.55M-triangle frame budget. Each source gets a share of the list, so one can't crowd out the others.
- **Nothing is dropped for cost.** `flags` say what an option would need: LODs, a height change in Prepare, a credit.
- **Try more than one query** when results are thin, such as "side table" and "nightstand". Merge the `candidates` lists before building the page.

**Engine content** is searched in the open editor. Use `find_assets` in the MCP AssetTools on `/Engine` and the engine plugins' content, by name. For each hit worth showing:

1. Get its counts from the MCP StaticMeshTools.
2. Take a thumbnail with `CaptureAssetImage` and decode it to a PNG.
3. Add it to the candidates by hand: `"source": "Engine"`, `"licence": "Engine content (referenced, not copied)"`, `"page"` set to its asset path, and `"thumbnail"` set to the PNG's path.

## Shortlist page

1. **Look at the candidates' previews** before judging them. Open the thumbnail URLs in the browser pane, or decode an engine capture and read it. Keep three to five that fit the brief.
2. **Write the judgement into the JSON:**
   - `title`: the finding, such as "Template table: Wooden Table 02, raised to standing height"
   - `lead`: the pick and why, in one or two sentences
   - per kept candidate: `note` (how it fits), `tag` (such as Pick, Alternative or Style reference), and `pick: true` on one
   - Candidates without a note are left off the page.
3. **Build it:**

   ```
   python -I .claude/skills/drs-asset-find/scripts/build_shortlist.py <scratchpad>/find.json <scratchpad>/shortlist
   ```

   The thumbnails are embedded, since the page can't load remote images. Models get a to-scale height comparison, with the wanted height marked.
4. **Publish** `<scratchpad>/shortlist/index.html` as a new private artifact with `publish_files`, titled `<Object> shortlist`, with icon `table`. Give the user the link, name the pick in a line, and ask which one they want.

The user's pick goes to drs-asset-fetch, using the candidate's `fetch` command.
