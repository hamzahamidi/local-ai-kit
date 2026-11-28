# Game asset recipe

This recipe creates one inventory icon, sprite concept, or isolated prop as a transparent PNG. It runs [FLUX.2 Klein](../images.md) to generate the image, then runs [BiRefNet](../background-removal.md) through rembg to remove the background. Install both pinned environments and model snapshots first.

```sh
mkdir -p .local/game-assets
./scripts/ai-kit run game-asset --seed 317 \
  --prompt 'One round mint green ceramic potion bottle with a golden stopper. Centered fantasy inventory icon with empty margins, solid magenta background, no lettering or shadow.' \
  --output .local/game-assets/mint-potion.png
```

Use a prompt with one clearly separated subject, a contrasting flat background and room around the edges. The default canvas is 512 × 512. Set `--width` and `--height` to multiples of 16 from 256 to 1024. Use `--seed` to record the generation seed. The final image preserves the full canvas so it can be aligned consistently in a game scene.

The recipe checks that the cutout model is present before generation. It saves the final PNG only when the decoded image has an alpha channel with fully transparent pixels and a nearly opaque foreground. Existing assets are protected from overwrite. The generated source is a temporary intermediate, and the two stages take the shared inference lock separately. Review the silhouette visually before importing the asset into a game. [Offline verification](../../benchmarks/game-asset-apple-silicon.md)
