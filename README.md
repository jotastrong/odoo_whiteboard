# Whiteboard for Odoo

A secure, responsive, multi-board whiteboard application for Odoo.

The module is implemented as an OWL client action and uses a locally bundled
Fabric.js library for canvas rendering and object manipulation.

## Supported versions

| Odoo version | Branch | Status |
|---|---|---|
| Odoo 20 | `20.0` | Supported |
| Odoo 19 | `19.0` | Supported |

This branch contains the Odoo 20 edition.

The legacy Odoo 16 edition is maintained separately in its original repository
under the technical module name `odoo_v16_whiteboard`.

## Features

- Multiple private boards per user
- Freehand drawing
- Eraser tool
- Text boxes
- Rectangles, circles, triangles, and lines
- Arrows and connectors
- Flowchart elements
- Mind-map templates
- Ready-to-use board templates
- Object selection and manipulation
- Undo and redo
- Manual save and autosave
- Optimistic concurrency protection
- Board thumbnails
- Zoom (10 %–400 %, Ctrl/Cmd + wheel or pinch towards the cursor, fit to
  content) and panning (wheel, Space + drag or middle-button drag); the view
  is not saved and is available to every role
- PNG export of the whole board at 100 %, whatever the current zoom
- View mode: a board opens read-only; "Edit" starts editing and "Finish
  editing" saves and returns to view mode (after 5 minutes without activity
  the board saves and leaves edit mode by itself)
- Responsive layouts
- RTL layout support
- User and company data isolation

## Direct ORM/RPC writes

Board content (`data_json`, `thumbnail`) written directly through the ORM or
RPC must state the revision it was based on, so it cannot silently overwrite
newer changes:

```python
board.with_context(whiteboard_expected_revision=board.revision).write({
    "data_json": new_json,
})
```

The editor uses `save_my_board()`, which applies the same check.

## Extensibility

Whiteboard exposes overridable hooks for companion addons to extend board
access, naming scopes, quota behavior, and server-controlled creation
metadata while preserving the standalone module's personal-board security
model.

Hooks used by board sharing (see `odoo_whiteboard_share`); the standalone
defaults keep every board personal:

| Hook | Standalone default |
|---|---|
| `_board_access_domain(access_mode)` | the user's own boards |
| `_board_permissions(board)` → `is_owner`, `can_write`, `can_rename`, `can_manage`, `uses_lock` | owner: all true, `uses_lock` false |
| `_check_board_write_fields(vals)` | no restriction (called by `write()` and `save_my_board()`) |
| `_board_lock_info(board)` / `acquire_board_lock(board_id)` | no edit turn |

Extension point for panels and extra data:

| Hook | Purpose |
|---|---|
| `_board_payload_extras(board)` | returns a dict added to the board payload as `extras` (empty by default) |
| client registry `odoo_whiteboard.board_panels` | components shown over the canvas, in view and edit mode, receiving the payload `extras` |

`odoo_whiteboard_project` uses both. `release_board_lock(board_id)` releases
the edit turn when the user finishes editing (a no-op in the standalone
module).

Client RPCs: `duplicate_board(board_id)` copies any readable board into a new
own board; `get_board_status(board_id)` returns the revision, permissions and
edit turn. Access errors carry `"access_denied": True`.

## Companion addons

| Addon | What it adds |
|---|---|
| `odoo_whiteboard_share` | share a board with internal users as editor or viewer, with an edit turn (one editor at a time). See its README |
| `odoo_whiteboard_project` | link a board to a project of the Project app and to one task of that project or a to-do. See its README |

They are optional and independent: `odoo_whiteboard_project` works with or
without `odoo_whiteboard_share`.

### Community, Enterprise and Odoo.sh

The three modules depend only on Community modules (`odoo_whiteboard`,
`project`) and use no `web_enterprise` code, no Enterprise theme classes or
templates and no external dependencies, so they are meant to work on Odoo
Community, Enterprise and Odoo.sh. **Enterprise and Odoo.sh compatibility was
reviewed by reading the code only: there was no Enterprise licence in the test
environment, and nothing was run on Enterprise or Odoo.sh.** Everything
reported below was tested on Odoo 20 Community. Known difference: the
Community app menu is text-only, so the Odoo 20 menu icon
(`icon_odoo20.png`) only shows on Enterprise's home menu, which has not been
checked either.

## Security and data integrity

Whiteboard includes backend validation and access protections for:

- Per-user board ownership
- Multi-company isolation
- Strict board identifier validation
- Board-name normalization, length limits, and duplicate-name protection
- Maximum board quotas
- Maximum canvas object counts
- Maximum JSON payload sizes
- Restricted Fabric.js object types
- Rejection of unsafe object keys
- Rejection of unsupported external image sources
- Thumbnail validation and resizing
- Optimistic revision checks to prevent silent overwrite conflicts
- Save-conflict recovery: keep the local version as a new board, export it,
  or discard it and load the latest saved version
- Database-enforced unique board names for concurrent requests

## Technical overview

- Odoo version: 20.0
- Technical module name: `odoo_whiteboard`
- Visible application name: `Whiteboard`
- Frontend framework: OWL
- Canvas library: Fabric.js 5.3.0
- License: LGPL-3
- Fabric.js license: MIT

The Fabric.js distribution is bundled locally. No external CDN is required.

## Installation

1. Copy the `odoo_whiteboard` addon folder into an Odoo addons directory.
2. Add the parent directory to the Odoo `addons_path`.
3. Restart Odoo.
4. Update the Apps list.
5. Search for **Whiteboard**.
6. Install the module.

Example installation from the command line:

```bash
./odoo-bin \
  -d YOUR_DATABASE \
  -i odoo_whiteboard \
  --stop-after-init
```

On Windows PowerShell:

```powershell
python .\odoo-bin `
  -c ".\odoo20.conf" `
  -d YOUR_DATABASE `
  -i odoo_whiteboard `
  --stop-after-init
```

## Testing

Verified result of the Odoo 20 (Community) backend regression suite on a fresh
database (as reported by the Odoo test runner), core module alone:

```text
0 failed, 0 error(s) of 98 tests
```

With the three addons installed and tested together
(`--test-tags=/odoo_whiteboard,/odoo_whiteboard_share,/odoo_whiteboard_project`):

```text
0 failed, 0 error(s) of 199 tests
```

Two real database transactions are also exercised by
`whiteboard_dev/concurrency_check.py` (simultaneous saves and renames).

Run the module tests with:

```bash
./odoo-bin \
  -d YOUR_TEST_DATABASE \
  -u odoo_whiteboard \
  --test-tags="/odoo_whiteboard" \
  --stop-after-init \
  --log-level=test
```

Windows PowerShell:

```powershell
python .\odoo-bin `
  -c ".\odoo20.conf" `
  -d YOUR_TEST_DATABASE `
  -u odoo_whiteboard `
  --test-tags="/odoo_whiteboard" `
  --stop-after-init `
  --log-level=test
```

The frontend was browser-tested on Odoo 20 for:

- Board creation, drawing tools, shapes, autosave and manual save
- Persistence after reloading the page
- Save conflicts between two sessions (save as a new board, PNG export,
  discard and load the latest version)
- Failed saves while the server is unreachable, and automatic retry
- PNG export
- Zoom, panning, fit to content and PNG export while zoomed
- View mode with Edit / Finish editing, on personal and shared boards,
  including taking and releasing the edit turn
- Project panel of `odoo_whiteboard_project`: linking and unlinking a project,
  a task and a to-do, a user without access to the project, opening a project
  or task and coming back to the same board
- Per-user and per-company isolation, including direct RPC calls
- Browser-console and network error checks

Not browser-tested: Odoo Enterprise and Odoo.sh (code review only, see
above); RTL and responsive layouts, every template and connector, and
failed-load recovery (listed for previous versions, not re-tested on Odoo 20);
the 5-minute idle exit with the real 5-minute wait (browser-tested with a
shortened timer); the to-do panel without
`project_todo` installed; short viewports, where the project panel may overlap
the zoom bar.

## Upgrading from 19.0

Board names are kept unique per user and company by a partial unique index
(`whiteboard_board_unique_active_name`) on
`(user_id, company_id, lower(btrim(name)))` for active boards. If an existing
database already contains duplicates, the module update still succeeds but the
index is not created: Odoo only logs `could not create unique index
"whiteboard_board_unique_active_name"`, and names are then protected by the
application checks only. Check before upgrading:

```sql
SELECT user_id, company_id, lower(btrim(name)) AS normalized_name, count(*)
FROM whiteboard_board
WHERE active
GROUP BY 1, 2, 3
HAVING count(*) > 1;
```

Rename or archive the duplicates, then update the module. Companion addons that
change the name scope (for example, shared boards) can redefine
`_unique_active_name` in an `_inherit` of `whiteboard.board`, together with
`_board_name_scope_domain()`.

## Repository structure

```text
odoo_whiteboard/
├── odoo_whiteboard_share/   (optional: shared boards, roles, edit turn)
├── odoo_whiteboard_project/ (optional: link a board to a project, task or to-do)
├── odoo_whiteboard/
│   ├── models/
│   ├── security/
│   ├── static/
│   │   ├── description/
│   │   └── src/
│   ├── tests/
│   ├── views/
│   ├── __init__.py
│   └── __manifest__.py
├── LICENSE
├── THIRD_PARTY_NOTICES.md
├── CHANGELOG.md
└── README.md
```

## Third-party software

This module includes Fabric.js 5.3.0 under the MIT license.

See:

- `THIRD_PARTY_NOTICES.md`
- `odoo_whiteboard/THIRD_PARTY_NOTICES.md`
- `odoo_whiteboard/static/src/lib/FABRIC_LICENSE.txt`

## License

Whiteboard is released under the GNU Lesser General Public License,
version 3.0.

See `LICENSE` and `odoo_whiteboard/LICENSE`.

## Author

Gadeer Mahmoud
