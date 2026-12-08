# Golden Age gameplay completion

Run `python patch-root.py ROOT` against the unpacked release 48 root. Repack the archive. Apply `patch-native.py` through the existing native build entry point. This uses the Ikarus native patch to retain existing Sprint Mastery and patcher compatibility. The Game server supplies country badges, whisper flags, weekly and overall scores, and the target's current drop odds. The client reuses its existing Granny models for animated Wiki previews. Country badges use national flag assets from the referenced Country Flag System repository.

For release 50 apply `patch-target-button.py ROOT` and then `patch-target-panel.py ROOT`. The separate target details and damage calculation panels use the matching Game replies for health, drops and individual attack steps.
