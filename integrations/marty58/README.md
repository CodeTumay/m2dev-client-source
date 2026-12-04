# Aervyron launcher for MartySama 5.8

Compile `launcher/Launcher.cs` with this integration's `ClientUpdater.cs` instead of the regular updater. The MartySama launcher uses the existing loopback bridge and accepts EIX/EPK packs. Its separate GitHub release channel is `client-marty58-stable`, with `client-update-marty58.json` as the manifest asset. Updated assets use the `client-marty58-` version prefix.

Run `python adapt_transport.py <path-to-MartySama-Srcs-Client>` before compiling the MartySama client. The resulting `Metin2_Release.exe` and prepared pack must be colocated with `Launcher.exe`. This branch provides the launcher integration only. Obtain the game client sources and data separately.
