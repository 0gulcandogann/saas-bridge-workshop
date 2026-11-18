# Optional pen drawings

Black ink on white paper. The site looks complete without these: on the hero the ink is inverted to white lines on cobalt, in the venue section it sits on the light background. Drop a file here with the exact name and it appears on the next page load (rebuild the agent image for the bundle).

| File | Where it shows | Size |
|---|---|---|
| `venue.webp` | Venue section, above the route map | 1600×900 (16:9), under 400 KB |
| `hero.webp` | Behind the hero, replaces the line-art bridge | 2400×1030 (21:9), under 400 KB |

Convert with: `cwebp -q 80 -resize 1600 0 input.png -o venue.webp`
| `setup.webp` | Setup page, right side of the blue band | 1200×900 (4:3), under 200 KB |
| `speakers/<name>.webp` | Speaker tiles, e.g. `mira-kovacs.webp`, `automation-oktay.webp` | 600×600, under 60 KB each |
