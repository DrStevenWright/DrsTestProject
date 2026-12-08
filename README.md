# DrsXrTestProject

The development and test environment for [DrsXrFramework](https://github.com/DrStevenWright/DrsXrFramework),
on Unreal Engine 5.8. It holds test content and dev-only plugins (in `Plugins/Dev/`) that the
framework itself must never depend on. DrsXrFramework development happens in this project's
`Plugins/DrsXrFramework` submodule.

## Getting started

Requires Unreal Engine 5.8 (launcher install, or a registered source build such as 5.8-drs).

```
git clone --recurse-submodules https://github.com/DrStevenWright/DrsXrTestProject.git
cd DrsXrTestProject
powershell -ExecutionPolicy Bypass -File Plugins/DrsXrFramework/Tools/Bootstrap.ps1 -Build
```

Then open `DrsXrTestProject.uproject`.

## Running the framework tests

In the editor: Tools > Session Frontend > Automation, filter on `Drs`. Or from the command line:

```
UnrealEditor-Cmd.exe <path>/DrsXrTestProject.uproject -ExecCmds="Automation RunTests Drs; Quit" -unattended -nullrhi -nosplash
```

## Licence

MIT. See [LICENSE](LICENSE).
