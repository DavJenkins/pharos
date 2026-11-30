# Desktop and startup artwork

On Raspberry Pi OS Desktop, **Open Data Ark** opens the local dashboard in the browser. It is available on the desktop and in the application menu. It uses `http://127.0.0.1/`, so it does not depend on hostname discovery or internet access.

The Pharos scene is used for the desktop wallpaper, login background and native Plymouth boot splash. The approved widescreen artwork fills a 16:9 display without side bars. The original illustration remains a separate asset. The default fill mode crops edges rather than stretching the picture. The mode can be changed to fit when preserving the entire scene on another screen shape matters more than filling it.

`config/desktop.json` controls the shortcut label, artwork paths, wallpaper mode and background color, login background and boot splash. The installer discovers existing PCManFM monitor configurations, including named HDMI outputs, and preserves their other preferences. Hosts without this desktop are skipped; no graphical environment is installed on a headless server.

To apply the configuration:

```bash
sudo /usr/bin/python3 /opt/dataark/deploy/install_desktop.py
```

Existing settings are backed up under `/var/backups/dataark-desktop/`. The previous Plymouth theme name is recorded there. The native Pi splash script is reused with Ark artwork, and the normal initramfs updater rebuilds the boot images. Repeating the installer with unchanged settings does not rebuild them again.

The `icons` section controls a top-centered row, its spacing and its distance from the top. A desktop-session helper groups the visible icons above the lighthouse and recalculates positions when monitors, mounted drives or desktop files change. The optional native container uses configured DEJ navy, gold and light text. Its `order` lists file shortcuts, Trash and mounted drives; the default puts Open Data Ark before Trash. The container stays behind application windows and retains normal opening actions. Setting another layout disables this automatic arrangement.

The desktop reads its configuration when it starts. An already running PCManFM session can reload it with `pcmanfm --reconfigure` as the desktop user. The login background and splash are visible on the next login or boot; applying artwork does not require restarting the current web service.

## Configuration field reference

The active source is `/opt/dataark/config/desktop.json`, schema integer `1`. `enabled` controls whether the installer applies branding. `shortcut.name` and `shortcut.comment` are desktop-entry text; newlines are rejected. `shortcut.url` is fixed to `http://127.0.0.1/`. `shortcut.icon` and `wallpaper.source` name existing repository assets; absolute paths and parent-directory traversal are rejected. `wallpaper.mode` is one of `fit`, `crop`, `center`, `stretch` or `tile`; the supplied mode is `crop`. `wallpaper.background` is the desktop background color.

`login_background` and `boot_splash` are booleans selecting those installation targets. `icons.layout: "top-center"` enables automatic grouping; `top`, `spacing` and `cell_width` are pixel measurements. `icons.order` orders the file-shortcut, Trash and mounted-drive groups. `icons.panel.enabled` enables the visual container; its `background`, `border` and `text` are colors and `radius` is pixels. Supplied geometry is top 60, spacing 132, width 124 and radius 12. These are shipped values, not permission to overwrite an owner's desktop on every maintenance pass.

Apply through the installer above; the file itself contains no credentials or personal equipment data. Backups under `/var/backups/dataark-desktop` support restoration. Public software distribution can include this generic branding configuration; it must not include a user's unrelated desktop files.
