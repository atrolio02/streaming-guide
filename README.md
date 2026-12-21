# Streaming guide

A free, ad-free guide: search any show, movie, genre, team or sport and see which streaming service has it, with a Live view and a Coming soon view.

Site: https://anthonytrolio.github.io/streaming-guide/

## How it stays up to date (free)

- `.github/workflows/live.yml` runs every 15 minutes. `scripts/build_live.py` pulls games, start times, scores and channels from ESPN's public scoreboards, writes `docs/data/live.json` and publishes `docs/` to GitHub Pages. The page counts down to each start and flips to Live and Final by itself.
- `.github/workflows/nightly.yml` runs once a day. `scripts/build_catalog.py` rebuilds `docs/data/titles.json` from TVmaze (shows, posters, next episodes) and Wikidata (season counts, movies). If a source is down, the previous data is kept.
- Hand-checked lists live in `data-src/`: `catalog.txt` (popular titles and leagues), `events.txt` (fights, Super Bowl, awards) and `premieres.txt`. Edit them on GitHub and the next run picks them up.

Both scripts use only the Python standard library. Run them locally with `python scripts/build_live.py` and `python scripts/build_catalog.py`, then open `docs/` with any static server.

Data: ESPN public scoreboards (unofficial, no key), [TVmaze](https://www.tvmaze.com) (CC BY-SA), Wikidata (CC0). Not affiliated with any streaming service.
