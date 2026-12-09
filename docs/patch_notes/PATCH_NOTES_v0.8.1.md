# Patch Notes v0.8.1

## Fixed
- Fixed `TypeError: unhashable type: 'list'` when a new project loaded settings previously saved as JSON.
- RGB colour tuples are now restored correctly when reading session settings, startup defaults, presets and project files.
- Renderer cache keys now defensively freeze legacy list values, so older settings files continue to work without manual deletion.

## Compatibility
- Existing v0.8.0 projects and `%APPDATA%\TheBlackPlanetGenerator\settings` files are migrated transparently when loaded.
- No user settings or local fonts need to be removed.
