# Optional photos

The site looks complete without these. Drop a file here with the exact name and it appears on the next page load (rebuild the agent image for the bundle).

| File | Where it shows | Size |
|---|---|---|
| `venue.webp` | Venue section, above the route map | 1600×900 (16:9), under 400 KB |
| `hero.webp` | Behind the hero, replaces the line-art bridge | 2400×1030 (21:9), under 400 KB |

Convert with: `cwebp -q 80 -resize 1600 0 input.png -o venue.webp`
