from odoo import _, api, fields, models
from odoo.exceptions import AccessError

# Fields only the board owner may change (validated in _check_board_write_fields).
LINK_FIELDS = {"project_id", "task_id"}


class WhiteboardBoard(models.Model):
    _inherit = "whiteboard.board"

    project_id = fields.Many2one(
        "project.project",
        string="Project",
        ondelete="set null",
        index=True,
        copy=False,
    )
    # A task of project_id, or a to-do (a task without project).
    task_id = fields.Many2one(
        "project.task",
        string="Task",
        ondelete="set null",
        index=True,
        copy=False,
    )

    # -- write guard --------------------------------------------------------

    def _check_board_write_fields(self, vals):
        super()._check_board_write_fields(vals)

        if self.env.su or not LINK_FIELDS.intersection(vals):
            return

        for board in self:
            if board.user_id.id != self.env.uid:
                raise AccessError(_(
                    "Only the board owner can link it to a project or task."
                ))

    # -- RPC ---------------------------------------------------------------

    def _board_for_link(self, board_id):
        """Board the current user manages, or an error dict."""
        board = self._get_accessible_board(board_id, access_mode="read")

        if not board:
            return None, dict(self._access_denied_error(), ok=False)

        if not self._board_permissions(board)["can_manage"]:
            return None, {"ok": False, "error": "forbidden"}

        return board, None

    def _readable_record(self, model, record_id):
        """Record of ``model`` the current user may read, or an empty set."""
        records = self.env[model].with_env(self.env(su=False))
        normalized_id = self._normalize_board_id(record_id)

        if not normalized_id:
            return records

        record = records.browse(normalized_id).exists()
        return record if record and record.has_access("read") else records

    @api.model
    def set_board_project(self, board_id, project_id):
        """Link the board to a project (or unlink it with False).

        Only the board manager may do it. Not a drawing edit: the revision
        and the edit turn are left alone.
        """
        board, error = self._board_for_link(board_id)

        if error:
            return error

        project = self.env["project.project"]

        if project_id:
            project = self._readable_record("project.project", project_id)

            if not project:
                return {"ok": False, "error": "project_access"}

        vals = {"project_id": project.id or False}

        # A task of another project goes with the old project; a to-do stays.
        if board.project_id.id != project.id and board.task_id.sudo().project_id:
            vals["task_id"] = False

        board.write(vals)
        return {"ok": True, "project": self._board_project_info(board)}

    @api.model
    def set_board_task(self, board_id, task_id):
        """Link the board to a task of its project or to a to-do."""
        board, error = self._board_for_link(board_id)

        if error:
            return error

        if not task_id:
            board.write({"task_id": False})
            return {"ok": True, "task": False}

        task = self._readable_record("project.task", task_id)

        if not task:
            return {"ok": False, "error": "task_access"}

        if task.project_id and (
            not board.project_id or task.project_id.id != board.project_id.id
        ):
            return {"ok": False, "error": "task_project"}

        board.write({"task_id": task.id})
        return {"ok": True, "task": self._board_task_info(board)}

    # -- payload (read with the viewer's own rights, never sudo) ------------

    def _board_payload_extras(self, board):
        return {
            **super()._board_payload_extras(board),
            "project": self._board_project_info(board),
            "task": self._board_task_info(board),
        }

    def _board_project_info(self, board):
        project = board.project_id.with_env(self.env(su=False))

        if not project:
            return False

        if not project.has_access("read"):
            return {"no_access": True}

        if not project.active:
            return {"id": project.id, "name": project.name, "archived": True}

        status = project.last_update_status
        labels = dict(
            project._fields["last_update_status"]._description_selection(self.env)
        )
        show_stage = self.env.user.has_group("project.group_project_stages")

        return {
            "id": project.id,
            "name": project.name,
            "user_name": project.user_id.name or "",
            "stage_name": (project.stage_id.name or False) if show_stage else False,
            "status": status,
            "status_label": labels.get(status, ""),
            "archived": False,
        }

    def _board_task_info(self, board):
        task = board.task_id.with_env(self.env(su=False))

        if not task:
            return False

        if not task.has_access("read"):
            return {"no_access": True}

        is_todo = not task.project_id
        stage = task.personal_stage_type_id if is_todo else task.stage_id

        return {
            "id": task.id,
            "name": task.name,
            "assignee_names": task.user_ids.mapped("name"),
            "stage_name": stage.name or False,
            "date_deadline": (
                fields.Datetime.to_string(task.date_deadline)
                if task.date_deadline
                else False
            ),
            "other_project": (
                bool(task.project_id)
                and task.project_id.id != board.project_id.id
            ),
            "is_todo": is_todo,
        }
