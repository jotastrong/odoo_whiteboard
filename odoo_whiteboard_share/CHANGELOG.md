# Changelog

## [20.0.1.2.1] - 2026-12-07 (Del Pacífico deployment)

### Changed

- "Shared with me" becomes "Shared": boards shared with me plus my own boards
  that have at least one member, with an Owner column and the search filters
  "Shared with me" and "Shared by me". The domain only filters the view;
  access rules are unchanged.
- "New" is available in "Shared" and creates a board owned by the current
  user, as in "My Boards". Delete stays disabled in that list.
- Migration 20.0.1.2.1 resets the stored translations of the renamed menu and
  action so the update loads "Compartidas" instead of keeping the old name.

## [Unreleased]

### Changed

- The edit turn is taken when the user clicks "Edit" and released when they
  click "Finish editing" (new `release_board_lock()`), instead of being held
  2 seconds after each save. The 2 s grace period is removed. The 30 s expiry
  (renewed while editing) stays, so a closed tab frees the board.
- Boards open in view mode, so just opening a board never takes the turn.
- Package icon (`static/description/icon.png`, the core module's icon).

## [20.0.1.0.0] - 2026-12-04

### Added

- Share a board with internal users of its company as editor or viewer;
  only the owner manages members.
- "Shared with me" menu and a "Sharing" tab on the board form.
- Server-side enforcement of the roles, also for direct ORM/RPC calls.
- Edit turn on shared boards: one editor at a time, 2 s grace after a save,
  30 s expiry, 3 s polling. The turn is also required for direct ORM/RPC
  writes of the saved content (`data_json`, `thumbnail`, `name`), on top of
  the core revision check; only superuser code is exempt.
- Spanish translation (`i18n/es.po`).

### Security

- A membership cannot be moved to another board (it would grant access to a
  board its owner does not own).
- The edit turn fields cannot be set by a client, not even with the internal
  context key: only the module's own superuser calls change them.
