# Golden Age offline shop search

Run `python patch-root.py ROOT` against the current unpacked root archive, then repack it. The existing shop search window adds seller search (`@Seller`), exact item name search (`=Item Name`), and a button to repeat the last name search in the current game session. Localized exact names resolve through the existing item-name catalogue. The corresponding Game server routes these searches to the existing nearby shop map markers.

The native patch is used by the existing client build scripts. It keeps the Sprint Mastery patch and checks pack file name lengths before forming the index path.
