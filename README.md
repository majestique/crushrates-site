# crushrates.com

Static site served by a Cloudflare Worker (`raspy-surf-7254`). Every push to `main`
is built and deployed by Cloudflare Workers Builds.

- `public/index.html` — crushrates.com placeholder ("coming soon")
- `public/kids/` — **Hatchling**, kids tools at https://crushrates.com/kids
  (toothbrush, hand-wash and bath timers, egg and rock surprises, collection, music)
- `public/kids/music/` — background songs and sound effects (MP3)
- `tools/compose.py` — how the music was arranged and rendered (FluidSynth + FluidR3 GM, MIT)

Music: Twinkle, Row Your Boat and Ode to Joy are public-domain melodies; Bubbly Bop is original.

## Updating

Edit files under `public/` and push to `main`; Cloudflare rebuilds and the change is live
at crushrates.com within a minute or two.
