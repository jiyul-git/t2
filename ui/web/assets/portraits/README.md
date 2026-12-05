# Static dimensional portraits

2026-10-06: nine existing T2 characters restyled with the built-in image generator using the approved gat-wearing character as the visual reference. The PNGs preserve transparency and blank eye cavities; `visuals.js` supplies the existing pupil layer at recalibrated local coordinates. No cheek, hair, or breathing animation was added.

Order: gat male, braided female, headband male, tiger, cream dog, rabbit, bear, orange fox, turtle.

Generation prompt: Restyle the existing nine-character transparent portrait atlas to match the approved reference's soft sculpted illustration shading, plump cheeks, warm highlights, softly textured painted surfaces and dark outlines. Preserve all character identities, garments, hats, smiles, row-major ordering and blank white rounded rectangular eyes. Use genuine alpha transparency, without labels or external shadows. Static illustration only, without photorealistic or plastic 3D rendering.

The generated atlas was mechanically separated into individual PNGs to prevent neighboring portraits from appearing within rectangular atlas crops. The original atlas is kept as art source at `art/sources/portraits_atlas.png` (not shipped to the game).
