# Golden Age Half-human Sword refinement glow

The original moving glow travels from the hilt to the tip of the Half-human Sword at +7, +8, and +9. The change applies to item codes `3157`, `3158`, and `3159`.

Apply `patch-client.py` to the MT2009 `Source Client` tree before building the Win32 executable. To build the additive effect pack, extract the current `pc_1` pack under `STAGE/pc_1/pc_1`, then run `build-effects.py STAGE CURRENT_PACK_DIR PACKMAKER_EXE PACKMAKER_JSON`. Install the generated `Index`, `origins_yari_insan.index`, and `origins_yari_insan.data` together with the executable. The asset builder derives three small assets from the installed game pack and verifies the generated archive.
