# Whiteboard Projects (`odoo_whiteboard_project`)

Optional companion addon for [Whiteboard for Odoo](../README.md) on Odoo 20.
It links a board to a project of the Project app and, optionally, to one task
of that project or to a to-do (a task without project).

Depends only on `odoo_whiteboard` and `project` (both Community), so it works
on Community, Enterprise and Odoo.sh. It works with or without
`odoo_whiteboard_share`, and does not need `project_todo`.

## Installation

1. Install `odoo_whiteboard` (20.0) first.
2. Copy `odoo_whiteboard_project` next to it in the addons path.
3. Update the apps list and install **Whiteboard Projects** (installs Project
   if needed).

## Rules

- A board has at most one project and at most one task or to-do.
- Only the board owner links, changes or removes the project and the task.
  This is checked on the server, not only hidden in the interface, and the
  same rules apply to a plain create/write through the ORM or RPC: the
  owner must be able to read the project and the task, and a task must
  belong to the board's project or be a to-do.
- A task must belong to the linked project. A to-do needs no project.
- Changing or removing the project removes a linked project task; a to-do
  stays.
- Linking is not a drawing edit: it does not change the board revision and
  does not take the edit turn.
- Everyone sees the link with their own access rights. A user who cannot
  read the project or task sees "no access" and no data. To-dos are private
  to their assignees, so other board members normally see "no access".
- Deleting the project or task removes the link. An archived project is shown
  as archived.
- The project stage is shown only to users with project stages enabled.

## Server API

| Method | Result |
|---|---|
| `set_board_project(board_id, project_id or False)` | `{"ok": True, "project": ...}` or `{"ok": False, "error": "forbidden" \| "project_access"}` |
| `set_board_task(board_id, task_id or False)` | `{"ok": True, "task": ...}` or `{"ok": False, "error": "forbidden" \| "task_access" \| "task_project"}` |

The board payload carries `extras["project"]` and `extras["task"]`.

In the backend list of boards there is a Project column and the filters
"With project" / "Without project". The column shows the project name only
to users who can read the project, and "Project not accessible" otherwise.
There is no "group by Project", because group headers would show the name.

### Note on raw RPC reads

A raw RPC `read` of `project_id` or `task_id` on a board the user can read
returns the linked record's id and name, even when the user cannot read
that project or task. This is Odoo's standard many2one behaviour: the
display name is read as superuser. The interface of this addon never shows
it to users without access. It uses `project_label` and the payload extras,
which are read with the viewer's own rights.

## License

LGPL-3. Author: JP Rodríguez.
