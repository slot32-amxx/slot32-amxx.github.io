# Slot32 website

Catalog of the Slot32 plugins: https://slot32-amxx.github.io

The site has no texts of its own about the plugins. `build.py` takes the description, the screenshots and the settings from the README of every plugin and the version history from its releases.

The picture in the list is the first screenshot of the plugin, except `before.png`: that one shows the game without the plugin. A plugin without screenshots gets the icon of the site.

The search, the sorting and the screenshot viewer are in `static/site.js`. The search knows the name, the description and what is written in `code` in the first column of the tables Commands and Configuration. The downloads are those of the `.zip` and `.amxx` files of all releases without pre-releases, counted when the site is built.

- **Add a plugin:** put the name of its repository into `plugins.json`.
- **Show a new release at once:** run the Pages workflow by hand. Otherwise the site is rebuilt every night.
- **Build locally:** `python build.py`, the result is in `dist/`. Python 3.11 or newer, no packages needed. Set `GITHUB_TOKEN` if you hit the request limit of GitHub.
