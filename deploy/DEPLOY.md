# story-books Split Production Deployment Guide (Option A)

## Overview
- **Cloud Edge Host (low-RAM Linux, e.g. 1.7 GiB RAM):** runs only `storybooks-http.service` (`python3 -B -m storybooks serve`, stdlib Python + WAL SQLite, loopback `127.0.0.1:8766`, `MemoryHigh=176M`, `MemoryMax=256M`) behind Nginx `:443` with `/api/agent/* -> 404`.
- **Control Plane Host (e.g. `270kplus`):** runs `storybooks-agent.service` (`keeper/agent_worker.py` + `keeper/agy_runner.py`) communicating strictly outbound (`ssh -W 127.0.0.1:8766` or restricted outbound tunnel) with ZERO listening TCP/UDP sockets on the control plane host.

## Packaging
```bash
# Public release (repo books only)
python3 -B tools/package_release.py -o dist/story-books-release.tar.gz

# Private operator release (adds local non-CC overlay packs from books.local/)
python3 -B tools/package_release.py --include-local-books -o dist/story-books-private-release.tar.gz
```

## Required Cloud Environment (`/etc/story-books/http.env`, `0640`)
- `STORYBOOKS_HOST=127.0.0.1`
- `STORYBOOKS_PORT=8766`
- `STORYBOOKS_DATA_DIR=/var/lib/story-books`
- `STORYBOOKS_DB=/var/lib/story-books/game.sqlite`
- `STORYBOOKS_ASSET_KEY=<64-hex-secret>`
- `STORYBOOKS_PRESET_ONLY=1`
- `STORYBOOKS_MULTI_TABLE_AGENT=1`
- `STORYBOOKS_MAX_ROOM_PROBES_PER_MIN=12`

## Safe Cutover & Co-Hosted Protection
1. Never disturb `:80` ACME challenge routes or co-hosted services (`paseo-relay`, `public-info-portal`, `beszel`).
2. Keep previous release directory and database backup untouched before cutover.
3. Validate `/api/health`, preset invite lookup (`404` on unknown code, rate-limited `429`), SSE stream, and one live AI Keeper turn before switching traffic.
