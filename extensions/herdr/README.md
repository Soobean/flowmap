# Flowmap for Herdr

An optional read-only macOS panel for [Flowmap](https://github.com/Soobean/flowmap). Use it to inspect the latest revision of each map, review the previous revision, and open the matching offline HTML.

## Install

Start Herdr once. Create a map with the main skill or use the sample maps in the repository. Run this command from the extracted extension folder or `extensions/herdr/` with Python 3.9 or later.

```sh
python3 install.py --maps "/path/to/your-project/flowmap"
```

Select a trusted directory containing the generated HTML and JSON pairs. The installer records that absolute path only in your local copy of the panel. Distribute the original ZIP to others.

The installer uses `~/.config/herdr-app/mods/flowmap/` by default. For a custom configuration, pass `--home` or set `HERDR_APP_HOME`. It preserves existing modules and layouts. The panel requests placement on the right. Visibility can vary with custom layouts.

## Use

- **Flows** groups connections by business flow and displays sources and open questions.
- **Changes** compares stable IDs with the previous revision. A missing or unreadable predecessor disables comparison for that revision.
- **Components** groups resources by zone.
- **Open map** opens the matching HTML in your default browser. Only open files from a trusted source.

The panel watches one folder for `<name>-v<number>.json` files. To upgrade or switch folders, run the installer with `--maps` and `--update`. The old panel is backed up outside the mods directory. To uninstall, move the installed module outside the mods directory. The original maps stay in place.

## License

Copyright (c) 2026 Soobean. See the [MIT License](https://github.com/Soobean/flowmap/blob/main/LICENSE).
