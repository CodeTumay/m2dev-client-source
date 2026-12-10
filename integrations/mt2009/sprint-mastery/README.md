# Golden Age Sprint Mastery

Left Shift toggles Sprint at any rank. Item 72351 grants one rank, up to ten. Each rank reduces Sprint stamina consumption by 8% of the original cost and increases total movement speed by 0.5%. At rank ten the bonuses are 80% stamina savings and 5% movement speed. The engine rounds its movement-speed stat to the nearest whole point.

Apply the existing Auto Hunt native patches before `patch-native.py`, then build the existing Win32 client. For an archive without Sprint Mastery, apply `patch-root.py` first. Run `patch-tooltips.py ROOT LOCALE` on the Sprint Mastery root archive and its `locale` directory containing `tr` and `en`, then repack both archives. The book and skill share current and next rank values, and show a completion message at rank ten. `SprintSpeed` updates the movement stat in the character window and `SprintMastery` reports a successful upgrade. The existing Sprint skill slot shows the active rank and both bonuses in Turkish or English.
