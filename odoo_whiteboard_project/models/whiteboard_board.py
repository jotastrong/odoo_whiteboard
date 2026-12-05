from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError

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
    # List column: the project name only for users who may read the project
    # (a plain many2one shows its display name read as superuser).
    project_label = fields.Char(
        string="Project Name",
        compute="_compute_project_label",
        compute_sudo=False,
    )

    @api.depends("project_id")
    @api.depends_context("uid")
    def _compute_project_label(self):
        for board in self:
            project = board.project_id.with_env(self.env(su=False))

            if not project:
                board.project_label = False
            elif project.has_access("read"):
                board.project_label = project.name
            else:
                board.project_label = _("Project not accessible")

    # -- write guard --------------------------------------------------------

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            vals_list = [
                self._validated_link_vals(vals, self.env["project.project"],
                                          self.env["project.task"])
                if LINK_FIELDS.intersection(vals) else vals
                for vals in vals_list
            ]
        return super().create(vals_list)

    def write(self, vals):
        if self.env.su or not LINK_FIELDS.intersection(vals):
            return super().write(vals)

        # Owner check first, so others never learn whether a link is valid.
        self._check_board_write_fields(vals)

        for board in self:
            board_vals = self._validated_link_vals(
                vals, board.project_id, board.task_id,
            )
            super(WhiteboardBoard, board).write(board_vals)

        return True

    def _link_record(self, model, value):
        """Record for a many2one write value, in the writer's environment."""
        records = self.env[model].with_env(self.env(su=False))

        if isinstance(value, models.BaseModel):
            value = value.id

        return records.browse(value) if value else records

    def _validated_link_vals(self, vals, current_project, current_task):
        """Apply the set_board_* rules to a plain create/write.

        The writer must be able to read the project and task; a task must
        belong to the board's project, or be a to-do (no project). Changing
        the project drops a task of the old project but keeps a to-do.
        """
        vals = dict(vals)
        project = current_project

        if "project_id" in vals:
            project = self._link_record("project.project", vals["project_id"])

            if project and not (project.exists() and project.has_access("read")):
                raise AccessError(_("You cannot access this project."))

        if "task_id" in vals:
            task = self._link_record("project.task", vals["task_id"])

            if task and not (task.exists() and task.has_access("read")):
                raise AccessError(_("You cannot access this task."))
        else:
            task = current_task

        task_project = task.sudo().project_id

        if task and task_project and task_project.id != project.id:
            if "task_id" in vals:
                raise ValidationError(_(
                    "The task must belong to the board's project."
                ))
            # Project changed or removed: the old project's task goes too.
            vals["task_id"] = False

        return vals

    def _check_board_write_fields(self, vals):
        super()._check_board_write_fields(vals)

        if self.env.su or not LINK_FIELDS.intersection(vals):
            return

        for board in self:
            if board.user_id.id != self.env.uid:
                raise AccessError(_(
                    "Only the board owner can link it to a project or task."
                ))

    def _duplicate_board_notices(self, source_board):
        notices = super()._duplicate_board_notices(source_board)

        # The links are not copied (copy=False): say so.
        if source_board.sudo().project_id or source_board.sudo().task_id:
            notices.append(_("The copy does not keep the link to the project or task."))

        return notices

    # -- RPC ---------------------------------------------------------------

    @api.model
    def get_board_link_view_ids(self):
        """Form view ids for the panel's "New" dialogs.

        project_todo is optional: without it the to-do form falls back to
        the task quick-create form. Only ids are returned (env.ref resolves
        the external id; the views themselves are not read).
        """
        def view_id(xmlid):
            view = self.env.ref(xmlid, raise_if_not_found=False)
            return view.id if view else False

        task_form = view_id("project.quick_create_task_form")
        return {
            "project_form": view_id("project.project_project_view_form_simplified"),
            "task_form": task_form,
            "todo_form": (
                view_id("project_todo.project_task_view_todo_quick_create_form")
                or task_form
            ),
        }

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

        # write() drops a task of the old project and keeps a to-do.
        board.write({"project_id": project.id or False})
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
