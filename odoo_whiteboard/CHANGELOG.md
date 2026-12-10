# Changelog

All notable changes to this project are documented in this file.

The version format follows the Odoo module convention:

```text
ODOO_MAJOR.MODULE_MAJOR.MODULE_MINOR.PATCH
```

## [20.0.1.2.2] - 2026-12-10

### Fixed

- App icon on the Enterprise home screen: the root menu declares `web_icon`.
- `static/description/icon.png` reduced from 1254x1254 (1.2 MB) to 256x256 (same design).

## [20.0.1.2.1] - 2026-12-07 (Del Pacífico deployment)

### Changed

- The app opens "My Boards" (now the first submenu and the root menu action).

### Removed

- "Open Whiteboard" menu. The client action stays; board buttons use it.

## [Unreleased]

### Added

- Hooks for companion addons: per-board permissions in the board payload,
  `_check_board_write_fields()` (also applied by `save_my_board()`),
  `duplicate_board()`, `get_board_status()` and an edit turn
  (`acquire_board_lock()`, `release_board_lock()`, `_board_lock_info()`; a
  no-op in the standalone module).
- The client honors the permissions: read-only canvas and "Read only" badge,
  locked board name, "Duplicate as my board", and an alert with "save my
  version as a new board" / "export PNG" when access to the open board is
  lost. On shared boards it takes turns editing (green / amber border).
  A denied turn drops only the change that needed it; older unsaved work
  stays on screen with the conflict choices.
- Optional addon `odoo_whiteboard_share`: share a board with internal users
  as editor or viewer.
- View mode: a board opens read-only. "Edit" switches to editing (and takes
  the edit turn on shared boards); "Finish editing" (Spanish: "Terminar")
  saves, releases the turn and returns to view mode. After 5 minutes without
  activity in edit mode the board saves and returns to view mode by itself;
  when that save fails, the edit turn is released (never held forever) and
  the work stays on screen. "New board" and "Duplicate as my board" finish
  editing first and open the new board in view mode. Zoom and panning work
  in both modes.
- Extension point for companion addons: `_board_payload_extras(board)` adds
  data to the board payload (`extras`), and the client registry
  `odoo_whiteboard.board_panels` lets an addon show a panel over the canvas
  (it scrolls instead of covering the Edit bar on short screens).
  `_duplicate_board_notices(source_board)` lets an addon add warnings to
  `duplicate_board()` (key `notices`), shown after a duplicate.
- Optional addon `odoo_whiteboard_project`: link a board to a project and to
  one task of that project or a to-do.
- Zoom and panning: zoom buttons, percentage (click for 100 %) and fit to
  content; Ctrl/Cmd + wheel or pinch zooms towards the cursor, the wheel
  pans, Space + drag or middle-button drag pans. New shapes appear in the
  centre of the visible area. The view is never saved.

### Changed

- The canvas fills the visible area (no fixed minimum size with scrollbars);
  larger boards are reached by panning and zoom.
- PNG export and thumbnails cover the whole board at 100 % (the canvas area
  grown to include every object), independent of the current view.

## [20.0.1.0.0] - 2026-12-04

### Changed

- Ported to Odoo 20: manifest version, OWL 3 client action (state proxies,
  signal refs, `useProps`), Material Symbols icons, `ir.access` security and
  `check_access()`.
- Direct ORM/RPC writes of board content now require the
  `whiteboard_expected_revision` context key and apply to one board at a time.
- The generated thumbnail is read-only in the board form view.

### Fixed

- Default values (`default_*` context keys, `ir.default`) are validated on
  board creation, like explicit values.
- Boards are isolated by the user's active companies.
- Duplicate active board names are prevented by a unique database index, also
  under concurrent renames or reactivations.
- Boards without a company stay reachable by their owner.
- Content writes on an empty recordset are a no-op.
- "Save as a new board" works with long board names, keeps edits made while it
  runs, reports the server's reason on failure and does not leave an empty
  copy behind.

### Added

- Save-conflict panel: save the local version as a new board, export it as
  PNG, or discard it and load the latest version after confirmation.
- Spanish translation (`i18n/es.po`).

### Changed (translations)

- Status texts, notifications, confirmations, tooltips and template contents
  in the client action are now translatable (`_t()` and static attributes).

## [19.0.1.0.3] - 2026-09-01

- Added an overridable server-side board creation metadata hook for companion addons.
- Preserved the standalone Whiteboard ownership, company, and revision behavior.
- Allows companion addons to define shared board ownership safely without post-create rewrites.

## [19.0.1.0.2] - 2026-08-30

- Added extensibility hooks for companion addons.
- Added separate read/write board access domains for safe integrations.
- Added overridable personal-board quota and board-name scope hooks.
- Preserved existing personal board ownership and security behavior.
- Moved access-control tests to post-install execution for compatibility with fully loaded Odoo environments.

## [19.0.1.0.1] - 2026-08-10

### Fixed

- Prevented duplicate active board names for the same user and company.
- Improved OWL handling of backend validation errors.
- Prevented repeated autosave retries for validation failures until the invalid value is corrected.

### Changed

- Updated the Odoo Apps presentation for multi-version availability.
- Updated the application cover to represent Odoo 17, 18, and 19.

## [19.0.1.0.0] - 2026-07-31

### Added

- Initial Odoo 19 release.
- Multi-board whiteboard application implemented as an OWL client action.
- Freehand drawing and eraser tools.
- Text, geometric shapes, lines, arrows, and connectors.
- Flowchart and mind-map tools.
- Ready-to-use whiteboard templates.
- Undo and redo history.
- Manual save and autosave.
- Board thumbnails.
- PNG export.
- Responsive and RTL layouts.
- Per-user board ownership.
- Multi-company isolation.
- Optimistic revision-based concurrency protection.
- Backend validation for board data, object types, payload sizes, and thumbnails.
- 64 backend regression tests.

### Changed

- Renamed the technical module to `odoo_whiteboard`.
- Updated the module manifest and asset namespace for Odoo 19.
- Migrated list views to the Odoo 19 `list` view architecture.
- Updated OWL action-hook imports for Odoo 19.
- Updated test-user group assignment to the Odoo 19 `group_ids` field.
- Updated publication metadata for Odoo 19.

### Fixed

- Loaded Fabric.js as a plain third-party browser asset to prevent Odoo from
  interpreting its Node.js `jsdom` fallbacks as frontend module dependencies.
- Preserved an opaque white canvas background when generating JPEG thumbnails.
- Prevented malformed frontend responses from corrupting board state.
- Preserved board selection when loading another board fails.
- Guarded PNG export against initialization and serialization failures.
- Restored a recoverable state after fatal frontend initialization failures.
- Preserved unsaved work during failed saves and navigation attempts.

### Security

- Enforced board ownership and company boundaries.
- Added strict board-ID validation.
- Added board-name normalization and maximum-length enforcement.
- Added canvas JSON size and object-count quotas.
- Restricted permitted Fabric.js object types.
- Rejected unsafe prototype-related keys.
- Rejected unsupported external image sources.
- Added server-side thumbnail validation and resizing.
- Added optimistic revision checks to prevent silent concurrent overwrites.

### Testing

- Backend: 64 tests, 0 failures, 0 errors.
- Frontend: full manual regression checklist completed on Odoo 19.
