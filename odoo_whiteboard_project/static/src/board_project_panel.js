/** @odoo-module **/

import { Component, proxy, t, useProps } from "@odoo/owl";
import { ConfirmationDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { _t } from "@web/core/l10n/translation";
import { deserializeDateTime, formatDate } from "@web/core/l10n/dates";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { useService } from "@web/core/utils/hooks";
import { FormViewDialog } from "@web/views/view_dialogs/form_view_dialog";
import { SelectCreateDialog } from "@web/views/view_dialogs/select_create_dialog";

// Flat task list in the selectors (the default list groups by stage, which
// hides the rows inside collapsed groups).
const TASK_LIST_CONTEXT = { list_view_ref: "project.project_task_view_tree_main_base" };

// last_update_status -> dot colour class (to_define has no colour).
const STATUS_CLASSES = {
    on_track: "is-on_track",
    at_risk: "is-at_risk",
    off_track: "is-off_track",
    on_hold: "is-on_hold",
    done: "is-done",
    to_define: "is-to_define",
};

export class BoardProjectPanel extends Component {
    static template = "odoo_whiteboard_project.BoardProjectPanel";

    props = useProps({
        board: t.object(),
        editing: t.boolean(),
        reload: t.function(),
        finishEditing: t.function(),
    });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.dialog = useService("dialog");
        this.notification = useService("notification");
        this.state = proxy({ busy: false });
        this._viewIds = null;
    }

    // -- data --------------------------------------------------------------

    get extras() {
        return this.props.board.extras || {};
    }

    get project() {
        return this.extras.project || false;
    }

    get task() {
        return this.extras.task || false;
    }

    get canManage() {
        return Boolean(this.props.board.permissions?.can_manage);
    }

    get hasProject() {
        return Boolean(this.project);
    }

    /** Linked project the viewer can open (archived included). */
    get projectOpenable() {
        return Boolean(this.project && !this.project.no_access && this.project.id);
    }

    /** Tasks can be linked only to a readable, active project. */
    get canLinkTask() {
        return this.projectOpenable && !this.project.archived;
    }

    get isVisible() {
        return this.hasProject || Boolean(this.task) || this.canManage;
    }

    get statusClass() {
        return STATUS_CLASSES[this.project.status] || "is-to_define";
    }

    get taskDeadline() {
        const value = this.task?.date_deadline;

        if (!value) {
            return "";
        }

        const date = deserializeDateTime(value).setZone("default");
        // DD-MM-AAAA in Spanish; the user's date format otherwise.
        return (user.lang || "").startsWith("es")
            ? date.toFormat("dd-MM-yyyy")
            : formatDate(date);
    }

    get taskAssignees() {
        return (this.task?.assignee_names || []).join(", ");
    }

    // -- navigation --------------------------------------------------------

    async _leaveBoard() {
        // Same as "Done" first: save, release the turn, back to view mode.
        // If the board cannot leave edit mode, stay on it.
        return Boolean(await this.props.finishEditing());
    }

    async openProject() {
        if (!this.projectOpenable || this.state.busy) {
            return;
        }

        this.state.busy = true;

        try {
            if (!(await this._leaveBoard())) {
                return;
            }

            const action = await this.orm.call(
                "project.project",
                "action_view_tasks",
                [[this.project.id]]
            );
            await this.action.doAction(action);
        } finally {
            this.state.busy = false;
        }
    }

    async openTask() {
        const task = this.task;

        if (!task || task.no_access || !task.id || this.state.busy) {
            return;
        }

        this.state.busy = true;

        try {
            if (!(await this._leaveBoard())) {
                return;
            }

            await this.action.doAction({
                type: "ir.actions.act_window",
                res_model: "project.task",
                res_id: task.id,
                views: [[false, "form"]],
            });
        } finally {
            this.state.busy = false;
        }
    }

    // -- linking -----------------------------------------------------------

    async _getViewIds() {
        if (!this._viewIds) {
            this._viewIds = await this.orm.call(
                "whiteboard.board",
                "get_board_link_view_ids",
                []
            );
        }

        return this._viewIds;
    }

    async _canCreate(model) {
        try {
            return Boolean(await user.checkAccessRight(model, "create"));
        } catch {
            return false;
        }
    }

    _errorMessage(result) {
        switch (result?.error) {
            case "forbidden":
                return _t("Only the board owner can change its links.");
            case "project_access":
                return _t("You cannot access this project.");
            case "task_access":
                return _t("You cannot access this task.");
            case "task_project":
                return _t("The task does not belong to the linked project.");
            default:
                return result?.error || _t("The link could not be saved.");
        }
    }

    async _call(method, value) {
        let result;

        try {
            result = await this.orm.call(
                "whiteboard.board",
                method,
                [this.props.board.id, value]
            );
        } finally {
            await this.props.reload();
        }

        if (!result?.ok) {
            this.notification.add(this._errorMessage(result), { type: "danger" });
            return false;
        }

        return true;
    }

    linkProject(projectId) {
        return this._call("set_board_project", projectId || false);
    }

    unlinkProject() {
        return this.linkProject(false);
    }

    async selectProject() {
        const canCreate = await this._canCreate("project.project");

        this.dialog.add(SelectCreateDialog, {
            resModel: "project.project",
            title: _t("Link project"),
            multiSelect: false,
            noCreate: !canCreate,
            onSelected: async ([projectId]) => {
                await this.linkProject(projectId);
            },
            onCreateEdit: () => this.createProject(),
        });
    }

    async createProject() {
        const { project_form } = await this._getViewIds();

        this.dialog.add(FormViewDialog, {
            resModel: "project.project",
            title: _t("New project"),
            // The simplified form without its footer (whose button opens the tasks).
            viewId: project_form,
            context: { default_type_ids: [] },
            onRecordSaved: async (record) => {
                await this.linkProject(record.resId);
            },
        });
    }

    /**
     * A to-do is personal: warn before linking it to a board that may be
     * shared. Cancelling links nothing.
     */
    async linkTask(taskId, isTodo) {
        if (!taskId) {
            return this._call("set_board_task", false);
        }

        if (isTodo) {
            const confirmed = await new Promise((resolve) => {
                this.dialog.add(
                    ConfirmationDialog,
                    {
                        title: _t("Personal to-do"),
                        body: _t(
                            "This to-do is personal. If you share this board, "
                            + "you may be sharing personal information. Link it anyway?"
                        ),
                        confirmLabel: _t("Link"),
                        cancelLabel: _t("Cancel"),
                        confirm: () => resolve(true),
                        cancel: () => resolve(false),
                    },
                    { onClose: () => resolve(false) }
                );
            });

            if (!confirmed) {
                return false;
            }
        }

        return this._call("set_board_task", taskId);
    }

    unlinkTask() {
        return this.linkTask(false);
    }

    async selectTask() {
        if (!this.canLinkTask) {
            return;
        }

        const projectId = this.project.id;
        const canCreate = await this._canCreate("project.task");

        this.dialog.add(SelectCreateDialog, {
            resModel: "project.task",
            title: _t("Link task"),
            multiSelect: false,
            noCreate: !canCreate,
            domain: [["project_id", "=", projectId]],
            context: { ...TASK_LIST_CONTEXT, default_project_id: projectId },
            onSelected: ([taskId]) => {
                // Not awaited: the selector closes before any follow-up.
                void this.linkTask(taskId, false);
            },
            onCreateEdit: () => this.createTask(projectId),
        });
    }

    async createTask(projectId) {
        const { task_form } = await this._getViewIds();

        this.dialog.add(FormViewDialog, {
            resModel: "project.task",
            title: _t("New task"),
            viewId: task_form,
            context: { default_project_id: projectId },
            onRecordSaved: (record) => {
                void this.linkTask(record.resId, !record.data.project_id);
            },
        });
    }

    async selectTodo() {
        const canCreate = await this._canCreate("project.task");

        this.dialog.add(SelectCreateDialog, {
            resModel: "project.task",
            title: _t("Link to-do"),
            multiSelect: false,
            noCreate: !canCreate,
            domain: [["project_id", "=", false], ["user_ids", "in", [user.userId]]],
            context: TASK_LIST_CONTEXT,
            onSelected: ([taskId]) => {
                // The selector closes first; then the personal-data warning.
                void this.linkTask(taskId, true);
            },
            onCreateEdit: () => this.createTodo(),
        });
    }

    async createTodo() {
        const { todo_form } = await this._getViewIds();

        this.dialog.add(FormViewDialog, {
            resModel: "project.task",
            title: _t("New to-do"),
            // project_todo's quick-create form when installed, else the task one.
            viewId: todo_form,
            context: { default_user_ids: [user.userId] },
            onRecordSaved: (record) => {
                // A new to-do stays created even if the warning is cancelled.
                void this.linkTask(record.resId, !record.data.project_id);
            },
        });
    }
}

registry.category("odoo_whiteboard.board_panels").add("project", {
    Component: BoardProjectPanel,
    sequence: 10,
});
