# Golden Age in-game Auto Hunt

Auto Hunt opens from a button beneath the minimap. It supports monster and Metin filters, three search distances, eight skill slots, and red and blue potion slots. Drag skills from the skill window or potions from the inventory. Right-click a slot to remove it. The client uses the normal target, attack, skill and item functions. The hunt stops on death, on leaving the selected area, and when the game phase closes.

Build the MT2009 Win32 client after applying `patch-native.py` to the current `Source Client` tree. Preserve prior MT2009 integrations in the build. Run `pack-root.py STAGE CURRENT_PACK_DIR PACKMAKER_EXE PACKMAKER_JSON uiautohunt.py` to generate the updated root archive. Install `Metin2_Release.exe`, `pack/root.index`, and `pack/root.data` together.
