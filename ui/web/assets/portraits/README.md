# Static dimensional portraits

2026-10-06: nine existing T2 characters restyled with the built-in image generator using the approved gat-wearing character as the visual reference. The PNGs preserve transparency and blank eye cavities; `visuals.js` supplies the existing pupil layer at recalibrated local coordinates. No cheek, hair, or breathing animation was added.

Order: gat male, braided female, headband male, tiger, cream dog, rabbit, bear, orange fox, turtle.

Generation prompt: Restyle the existing nine-character transparent portrait atlas to match the approved reference's soft sculpted illustration shading, plump cheeks, warm highlights, softly textured painted surfaces and dark outlines. Preserve all character identities, garments, hats, smiles, row-major ordering and blank white rounded rectangular eyes. Use genuine alpha transparency, without labels or external shadows. Static illustration only, without photorealistic or plastic 3D rendering.

The generated atlas was mechanically separated into individual PNGs to prevent neighboring portraits from appearing within rectangular atlas crops. The original `../portraits.png` remains available as the prior art source.

Screen assets: `01~09.webp` are generated from these PNGs by `ui/tools/make_webp_assets.py`, which keeps the alpha channel (RGBA WebP, long side 320px). Saving a transparent portrait as plain RGB WebP paints the transparent area black, so `ui/tools/verify_webp_assets.py` (run from `predeploy_check.sh`) fails when a transparent PNG's WebP sibling has lost its alpha.
