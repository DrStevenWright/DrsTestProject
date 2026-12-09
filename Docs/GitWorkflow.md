# Git workflow

DrsXrTestProject follows [`Conventions/GitWorkflow.md`](Conventions/GitWorkflow.md), and adds:

## Scopes

| Scope | Area |
|---|---|
| `config`, `content` | `Config/` and `Content/` |
| `metaxr` | The `Plugins/MetaXR` submodule |

## Commits

- Commits made before 2026-11-11 have no type prefix. Leave them as they are.

## Breaking changes

- The project follows DrsXrFramework's version (see `Plugins/DrsXrFramework/Docs/GitWorkflow.md`).

## Merging

- The MetaXR fork takes Meta's releases into its `drs` branch with a merge commit, not a squash; see [`Plugins/MetaXR/README.md`](../Plugins/MetaXR/README.md).
