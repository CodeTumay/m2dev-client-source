# Golden Age refined equipment glow

The +7 to +9 glow follows the model reach already measured by the existing weapon trail. On long swords and two-handed blades, the existing particles travel from the hilt to the tip on every cycle. Short weapons keep their original configuration. Body armor keeps its existing effect and adds a brief moving particle effect to each available foot bone. Armor replacement clears the old effect handles before attaching new ones.

Apply `patch-client.py` to the MT2009 `Source Client` tree before building the Win32 executable. To build the additive effect pack, extract the current `pc_1` pack under `STAGE/pc_1/pc_1`, then run `build-effects.py STAGE CURRENT_PACK_DIR PACKMAKER_EXE PACKMAKER_JSON`. Install the generated `Index`, `origins_glow.index`, and `origins_glow.data` together with the executable. The asset builder derives six small assets from the installed game pack and confirms the generated archive round trips correctly.
