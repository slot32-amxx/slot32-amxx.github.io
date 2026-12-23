# Slot32 website

Catalog of the Slot32 plugins: https://slot32-amxx.github.io

The site has no texts of its own about the plugins. `build.py` takes the description, the screenshots and the settings from the README of every plugin and the version history from its releases.

- **Add a plugin:** put the name of its repository into `plugins.json`.
- **Show a new release at once:** run the Pages workflow by hand. Otherwise the site is rebuilt every night.
- **Build locally:** `python build.py`, the result is in `dist/`. Python 3.11 or newer, no packages needed. Set `GITHUB_TOKEN` if you hit the request limit of GitHub.
