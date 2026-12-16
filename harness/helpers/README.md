# Shared helpers

Run `bash harness/helpers/build.sh` before adding or editing code and after implementation. It selects SDK 8 through root `global.json`, calls `dotnet build` on NewMod.csproj, and propagates failure. Run from any directory using the script's absolute path. It does not install tModLoader: the project still requires `../tModLoader.targets` and its referenced assemblies. Save the command, exit status, and output in the verifier handoff/build log. A failed baseline permits scoped repairs or helper work recorded by the orchestrator, but never counts as a passing build.
