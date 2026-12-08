# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

DrsXrTestProject is the UE 5.8 host project for developing and testing **DrsXrFramework**, an XR framework (Meta Quest over Link and standalone Android), included as a submodule at `Plugins/DrsXrFramework`. Almost all real code is there; this repo holds test content (`Content/Maps/DrsTestMap`), config and an empty game module. **For the framework's architecture and layer rules, see `Plugins/DrsXrFramework/CLAUDE.md`.**

- `Plugins/MetaXR` is the private MetaXR fork, a submodule on its `drs` branch ([DrStevenWright/MetaXR](https://github.com/DrStevenWright/MetaXR)). Clones without access don't fetch it, and everything builds and runs without it. The `.uproject` lists `OculusXR` disabled by default (enable it there or in the editor's Plugins window) and `Optional`, so an enabled entry is skipped when the fork is missing. It is integrated with DrsXrFramework's XR arbiter, so its modules load only when the arbiter picks Meta. DrsXrFramework must never depend on it.
- `Plugins/Dev/` holds dev-only plugins, such as MCP tooling. **DrsXrFramework must never depend on anything in `Plugins/Dev/` or on this project.**
- The project enables only `DrsCore`, which enables the rest of the framework through its `.uplugin`. The `.uproject` also enables the MCP editor plugins (`ModelContextProtocol`, `AllToolsets`, `Terminal`), which bring in GameFeatures; that is why `DefaultGame.ini` scans `GameFeatureData` assets.
- `Config/DefaultEngine.ini` sets `/DrsCore/BP_DrsGameMode` as the global game mode and `/DrsCore/BP_DrsGameInstance` as the game instance, and sets up XR rendering (forward shading, MSAA, instanced stereo / mobile multi-view, no Lumen, no virtual shadow maps) and Android/Quest packaging (arm64, Vulkan, SDK 32).

## Commands

From the project root in PowerShell. Bootstrap fetches submodules, finds the engine from `EngineAssociation` (launcher install or registered source build), generates project files and builds `DrsXrTestProjectEditor` Win64 Development. Options: `-EngineDir <path>`, `-SkipSubmodules`, `-ProjectFile <path>`.

```
powershell -ExecutionPolicy Bypass -File Plugins/DrsXrFramework/Tools/Bootstrap.ps1 -Build
```

To rebuild without regenerating project files:

```
& "<EngineDir>\Engine\Build\BatchFiles\Build.bat" DrsXrTestProjectEditor Win64 Development -Project="<root>\DrsXrTestProject.uproject" -WaitMutex
```

The framework's test and layer-check commands are under Commands in `Plugins/DrsXrFramework/CLAUDE.md`; use `DrsXrTestProject.uproject` as the host, and run the checks inside `Plugins/DrsXrFramework`.

## Conventions

The shared conventions are [DevConventions](https://github.com/DrStevenWright/DevConventions), a submodule at `Docs/Conventions/`, with the brand values in [`Branding.json`](Branding.json). New conventions go there unless they name something only this project has; see "Where a new rule goes" in [`Docs/Conventions/README.md`](Docs/Conventions/README.md). Ask when unsure.

- **Code style:** [`Docs/Conventions/UnrealCpp.md`](Docs/Conventions/UnrealCpp.md). In short: Epic's standard with the `Drs` prefix, except that arguments and locals are camelCase with no `b`, and every code file starts with the MIT copyright line.
- **Git:** [`Docs/GitWorkflow.md`](Docs/GitWorkflow.md), which builds on [`Docs/Conventions/GitWorkflow.md`](Docs/Conventions/GitWorkflow.md). In short: Conventional Commits (`feat(core): summary`), no breaking-change markers while the framework's major version is 0, no AI attribution, squash merges. Framework changes go in the submodule first, with their own PR; the pointer here moves only after that PR merges, to its squash commit on DrsXrFramework `main`.

## The MetaXR fork

Two lines of history:

- `main` holds Meta's releases only, one commit per release, tagged with the version (`v1.209.0`). Binaries, Intermediate and source `.fbx` files are left out, and files are in plain git, not LFS.
- `drs` is the fork, which the submodule tracks. Releases are merged into it from `main` with a merge commit, never squashed: a squash drops the link to the release, so the next upgrade would re-conflict on files already resolved. GitHub allows both squash and merge commits there, so pick per PR (rebase merging is off).

Every change on `drs` carries a `DRS:` comment (`// DRS:` in code, `<!-- DRS: -->` in XML, `; DRS:` in ini files, a `DrsComment` key in the `.uplugin`), so searching for `DRS:` lists them; binary asset changes are tagged in their commit message. Patches reach `drs` through **squash-merged** PRs, one commit per patch. Don't reformat Meta's code.

To upgrade: import the release onto `main` and tag it, merge the tag into `drs`, then update the submodule pointer here. Conflicts appear only where a `DRS:` patch meets Meta's changes. After a merge, check the `.uplugin`: every new module needs `LoadingPhase` `None` and its real phase in `ArbitratedLoadingPhase`.

With DrsXrFramework:

- The fork never loads OVRPlugin (a `DRS:` patch in `FOculusXRHMDModule::PreInit`), since it runs on Epic's OpenXR only (`XrApi=NativeOpenXR`).
- `OculusXRShaders` is its unarbitrated module that maps its shader directory (see "Vendor shaders" in `Plugins/DrsXrFramework/Platform/DrsXrPlatform/CLAUDE.md`).
- It doesn't set the Android manifest entries that DrsXrPlatform's `DrsXrPlatform_UPL.xml` adds.

## Tooling

The editor's MCP server (`http://127.0.0.1:8000/mcp`) comes from the `unreal-mcp` plugin, which `.claude/settings.json` enables from the `drs-claude-tools` marketplace ([DrStevenWright/DrsClaudeTools](https://github.com/DrStevenWright/DrsClaudeTools)). It is reachable only while the editor runs. It shows as `plugin:unreal-mcp:unreal-mcp`, its tools are `mcp__plugin_unreal-mcp_unreal-mcp__*`, and it connects by itself when the editor starts after the session; if not, press Reconnect on Unreal MCP under Connectors (`/mcp` in a terminal session). Don't add `unreal-mcp` back to a project `.mcp.json`: a project server of the same name hides the plugin's and can't be reconnected in a running session.
