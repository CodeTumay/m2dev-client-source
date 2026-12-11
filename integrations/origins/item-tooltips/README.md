# Localized MT2009 item tooltips

Resolve tooltip titles from the active locale by item VNUM. Exact entries take precedence over range defaults. Every tooltip rebuild hides its old controls before presenting the new item.

Unpack the client root pack, run `python apply.py path/to/root`, and repack it in a clean directory. Use the locale pack shipped with the same client release. The Auto Hunt Pack has a title override until both locale catalogs include its VNUM.

Item properties still come from the existing client proto. Skill-book titles and polymorph titles continue to use their socket data. An item absent from the name catalog shows its code without inheriting the placeholder item's properties.
