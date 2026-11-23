# cncMarc — notes for Claude

## Rule: every config upload also goes to the SD card

Every time a new `config.yaml` (or any other board flash file: macros, `macrocfg.json`,
`index.html.gz`) is uploaded to the board, also put a copy on the board's SD card backup:

| Board flash file | SD card copy |
|---|---|
| `/config.yaml` (POST `http://192.168.69.73/files`) | `/cncMarc_backup/board_flash/config.yaml` (POST `http://192.168.69.73/upload`, `path=/cncMarc_backup/board_flash/`) |
| macros / `macrocfg.json` / `index.html.gz` | same file name in `/cncMarc_backup/board_flash/`; macros (`*.nc`) also in `/macros/` |
| board NVS settings changed (`$...=` that is not in config.yaml) | refresh `/cncMarc_backup/board_settings/nvs_settings.txt` from `$SC` |
| `README.md` or `scripts/*` changed | same file under `/cncMarc_backup/pc_tools/` |

**SD upload gotcha:** FluidNC's `/upload` ignores the `path` form field and puts the file
in the SD root unless the multipart *filename* is the full path, e.g.
`-F "myfile[]=@macros/lathe_start.nc;filename=/macros/lathe_start.nc"`. Verify with
`curl "http://192.168.69.73/upload?path=/macros/"` (JSON list of that folder only);
`$SD/List` output does not show clearly which folder a file is in. HTTP 200 from `/upload` does NOT
prove the write: when the card stopped responding (2026-11-23) uploads still returned 200. Always
check the size in the folder listing. If the card times out, the board must be power-cycled.

`scripts/upload_config.ps1` already does the config.yaml copy. When uploading with curl
directly, do the SD copy by hand, then check with `curl "http://192.168.69.73/upload?path=/cncMarc_backup/board_flash/"`
that the size matches. If the SD card is missing or the upload fails, tell the user.

SD card layout (see `/cncMarc_backup/README_RESTORE.txt` on the card):
`/cncMarc_backup/{README_RESTORE.txt, board_flash/, board_settings/, pc_tools/}`, `/macros/` (lathe macros) and `/jobs/` for G-code.
