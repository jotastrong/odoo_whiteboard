from odoo.exceptions import AccessError, ValidationError
from odoo.fields import Command
from odoo.modules.module import get_manifest
from odoo.tests.common import TransactionCase, tagged


def _share_installed(env):
    return "whiteboard.board.member" in env


@tagged("post_install", "-at_install")
class TestBoardProject(TransactionCase):
    """Synthetic data only.

    María Soto owns the board; Juan Pérez is the project manager of
    "Proyecto Demo"; Pedro Rojas is a board member (when sharing is
    installed). Everyone is a Project user.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        project_user = cls.env.ref("project.group_project_user")
        Users = cls.env["res.users"].with_context(no_reset_password=True)

        def user(login, name):
            return Users.create({
                "name": name,
                "login": login,
                "email": f"{login}@example.invalid",
                "company_id": cls.env.company.id,
                "company_ids": [Command.set([cls.env.company.id])],
                "group_ids": [Command.set([project_user.id])],
            })

        cls.juan = user("wbp_juan", "Juan Pérez")
        cls.maria = user("wbp_maria", "María Soto")
        cls.pedro = user("wbp_pedro", "Pedro Rojas")
        cls.owner = cls.maria

        Project = cls.env["project.project"].with_context(mail_create_nolog=True)
        cls.project = Project.create({
            "name": "Proyecto Demo",
            "user_id": cls.juan.id,
            "privacy_visibility": "employees",
        })
        cls.project_2 = Project.create({
            "name": "Proyecto Demo 2",
            "privacy_visibility": "employees",
        })
        cls.private_project = Project.create({
            "name": "Proyecto Privado Demo",
            "user_id": cls.juan.id,
            "privacy_visibility": "followers",
        })
        Task = cls.env["project.task"].with_context(mail_create_nolog=True)
        cls.task = Task.create({
            "name": "Tarea Demo",
            "project_id": cls.project.id,
            "user_ids": [Command.set([cls.maria.id])],
        })
        cls.task_2 = Task.create({
            "name": "Tarea Demo 2",
            "project_id": cls.project_2.id,
        })
        cls.private_task = Task.create({
            "name": "Tarea Privada Demo",
            "project_id": cls.private_project.id,
            "user_ids": [Command.set([cls.juan.id])],
        })
        # A to-do is a task without project, private to its assignees.
        cls.todo = cls.env["project.task"].with_user(cls.maria).create({
            "name": "Por hacer Demo",
            "user_ids": [Command.set([cls.maria.id])],
        })

        created = cls.env["whiteboard.board"].with_user(cls.owner).create_board(
            "Pizarra proyecto demo"
        )
        cls.board = cls.env["whiteboard.board"].browse(created["id"])

    # -- helpers -----------------------------------------------------------

    def Board(self, user=None):
        return self.env["whiteboard.board"].with_user(user or self.owner)

    def extras(self, user=None):
        data = self.Board(user).get_board_data(self.board.id)
        self.assertNotIn("error", data)
        return data["extras"]

    def add_member(self, user, role):
        return self.env["whiteboard.board.member"].with_user(self.owner).create({
            "board_id": self.board.id,
            "user_id": user.id,
            "role": role,
        })

    def link(self, project, user=None):
        return self.Board(user).set_board_project(
            self.board.id, project.id if project else False,
        )

    def link_task(self, task, user=None):
        return self.Board(user).set_board_task(
            self.board.id, task.id if task else False,
        )

    def add_to_private_team(self, user):
        # In Odoo 20 a "followers" (team members only) project is readable by
        # its allowed internal users, not by mere followers.
        self.private_project.allowed_internal_user_ids = [Command.link(user.id)]

    # -- project -----------------------------------------------------------

    # -- duplicate ---------------------------------------------------------

    COPY_NOTICE = "The copy does not keep the link to the project or task."

    def test_duplicate_linked_board_has_notice(self):
        self.link(self.project)
        result = self.Board().duplicate_board(self.board.id)
        self.assertNotIn("error", result)
        self.assertEqual(result["notices"], [self.COPY_NOTICE])
        copy = self.Board().browse(result["id"])
        self.assertFalse(copy.project_id)
        self.assertFalse(copy.task_id)

    def test_duplicate_todo_board_has_notice(self):
        self.link_task(self.todo)
        result = self.Board().duplicate_board(self.board.id)
        self.assertEqual(result["notices"], [self.COPY_NOTICE])

    def test_duplicate_unlinked_board_has_no_notice(self):
        result = self.Board().duplicate_board(self.board.id)
        self.assertNotIn("error", result)
        self.assertEqual(result["notices"], [])

    def test_owner_links_project(self):
        result = self.link(self.project)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["project"]["name"], "Proyecto Demo")
        project = self.extras()["project"]
        self.assertEqual(project["id"], self.project.id)
        self.assertEqual(project["name"], "Proyecto Demo")
        self.assertEqual(project["user_name"], "Juan Pérez")
        self.assertEqual(project["status"], "to_define")
        self.assertTrue(project["status_label"])
        self.assertIs(project["archived"], False)

    def test_unlink_project(self):
        self.link(self.project)
        result = self.link(False)
        self.assertTrue(result["ok"], result)
        self.assertIs(result["project"], False)
        self.assertIs(self.extras()["project"], False)

    def test_non_owner_cannot_link(self):
        if not _share_installed(self.env):
            self.skipTest("odoo_whiteboard_share not installed")
        self.add_member(self.pedro, "editor")
        self.add_member(self.juan, "viewer")
        for user in (self.pedro, self.juan):
            result = self.link(self.project, user)
            self.assertEqual(result, {"ok": False, "error": "forbidden"})
            result = self.link_task(self.todo, user)
            self.assertEqual(result, {"ok": False, "error": "forbidden"})
        self.assertFalse(self.board.project_id)
        with self.assertRaises(AccessError):
            self.board.with_user(self.pedro).write({"project_id": self.project.id})

    def test_non_owner_write_check(self):
        # Without sharing a non-owner never reaches the board; the hook
        # still refuses the link fields for anyone but the owner.
        with self.assertRaises(AccessError):
            self.board.with_user(self.pedro)._check_board_write_fields(
                {"project_id": self.project.id}
            )
        with self.assertRaises(AccessError):
            self.board.with_user(self.pedro)._check_board_write_fields(
                {"task_id": self.task.id}
            )
        self.board.with_user(self.owner)._check_board_write_fields(
            {"project_id": self.project.id}
        )

    def test_cannot_link_unreadable_project(self):
        result = self.link(self.private_project)
        self.assertEqual(result, {"ok": False, "error": "project_access"})
        self.assertFalse(self.board.project_id)

    def test_cannot_link_missing_project(self):
        result = self.Board().set_board_project(self.board.id, 99999999)
        self.assertEqual(result, {"ok": False, "error": "project_access"})

    def test_extras_member_without_project_access(self):
        if not _share_installed(self.env):
            self.skipTest("odoo_whiteboard_share not installed")
        self.add_to_private_team(self.owner)
        self.assertTrue(self.link(self.private_project)["ok"])
        self.add_member(self.pedro, "viewer")
        self.assertEqual(self.extras(self.pedro)["project"], {"no_access": True})
        self.assertEqual(self.extras()["project"]["name"], "Proyecto Privado Demo")

    def _set_stage(self):
        stage = self.env["project.project.stage"].create({"name": "Etapa Demo"})
        self.project.sudo().stage_id = stage
        self.link(self.project)

    def test_stage_hidden_without_group(self):
        self._set_stage()
        self.assertIs(self.extras()["project"]["stage_name"], False)

    def test_stage_shown_with_group(self):
        self._set_stage()
        self.owner.group_ids = [
            Command.link(self.env.ref("project.group_project_stages").id)
        ]
        self.assertEqual(self.extras()["project"]["stage_name"], "Etapa Demo")

    def test_archived_project(self):
        self.link(self.project)
        self.project.active = False
        project = self.extras()["project"]
        self.assertIs(project["archived"], True)
        self.assertEqual(project["name"], "Proyecto Demo")

    def test_deleted_project_unlinks(self):
        project = self.env["project.project"].create({"name": "Proyecto Borrable"})
        self.link(project)
        project.unlink()
        self.assertIs(self.extras()["project"], False)

    def test_link_does_not_bump_revision(self):
        before = self.board.revision
        self.link(self.project)
        self.link_task(self.task)
        self.board.invalidate_recordset()
        self.assertEqual(self.board.revision, before)
        self.assertEqual(self.Board().get_board_data(self.board.id)["revision"], before)

    # -- task / to-do ------------------------------------------------------

    def test_link_task_of_project(self):
        self.link(self.project)
        result = self.link_task(self.task)
        self.assertTrue(result["ok"], result)
        task = self.extras()["task"]
        self.assertEqual(task["id"], self.task.id)
        self.assertEqual(task["name"], "Tarea Demo")
        self.assertEqual(task["assignee_names"], ["María Soto"])
        self.assertIs(task["other_project"], False)
        self.assertIs(task["is_todo"], False)
        self.assertIn("stage_name", task)
        self.assertIs(task["date_deadline"], False)

    def test_task_deadline_string(self):
        self.task.date_deadline = "2027-01-15 12:00:00"
        self.link(self.project)
        self.link_task(self.task)
        self.assertEqual(self.extras()["task"]["date_deadline"], "2027-01-15 12:00:00")

    def test_task_from_other_project_rejected(self):
        self.link(self.project)
        result = self.link_task(self.task_2)
        self.assertEqual(result, {"ok": False, "error": "task_project"})
        self.assertFalse(self.board.task_id)

    def test_task_requires_project(self):
        result = self.link_task(self.task)
        self.assertEqual(result, {"ok": False, "error": "task_project"})

    def test_link_todo_without_project(self):
        result = self.link_task(self.todo)
        self.assertTrue(result["ok"], result)
        task = self.extras()["task"]
        self.assertEqual(task["name"], "Por hacer Demo")
        self.assertIs(task["is_todo"], True)
        self.assertIs(task["other_project"], False)
        self.assertIs(self.extras()["project"], False)

    def test_unlink_task(self):
        self.link_task(self.todo)
        result = self.link_task(False)
        self.assertEqual(result, {"ok": True, "task": False})
        self.assertIs(self.extras()["task"], False)

    def test_unlinking_project_keeps_todo(self):
        self.link(self.project)
        self.link_task(self.todo)
        self.link(False)
        self.assertEqual(self.extras()["task"]["name"], "Por hacer Demo")
        self.link(self.project_2)
        self.assertEqual(self.board.task_id, self.todo)

    def test_todo_of_other_user_not_readable(self):
        if not _share_installed(self.env):
            self.skipTest("odoo_whiteboard_share not installed")
        self.link_task(self.todo)
        self.add_member(self.pedro, "viewer")
        self.assertEqual(self.extras(self.pedro)["task"], {"no_access": True})

    def test_changing_project_clears_task(self):
        self.link(self.project)
        self.link_task(self.task)
        self.link(self.project_2)
        self.assertIs(self.extras()["task"], False)

    def test_relinking_same_project_keeps_task(self):
        self.link(self.project)
        self.link_task(self.task)
        self.link(self.project)
        self.assertEqual(self.board.task_id, self.task)

    def test_unlinking_project_clears_task(self):
        self.link(self.project)
        self.link_task(self.task)
        self.link(False)
        self.assertIs(self.extras()["task"], False)

    def test_task_moved_to_other_project_flagged(self):
        self.link(self.project)
        self.link_task(self.task)
        self.task.project_id = self.project_2
        self.assertIs(self.extras()["task"]["other_project"], True)

    def test_task_without_access(self):
        if not _share_installed(self.env):
            self.skipTest("odoo_whiteboard_share not installed")
        self.add_to_private_team(self.owner)
        self.link(self.private_project)
        self.assertTrue(self.link_task(self.private_task)["ok"])
        self.add_member(self.pedro, "viewer")
        self.assertEqual(self.extras(self.pedro)["task"], {"no_access": True})

    def test_cannot_link_unreadable_task(self):
        result = self.link_task(self.private_task)
        self.assertEqual(result, {"ok": False, "error": "task_access"})

    def test_deleted_task_unlinks(self):
        self.link(self.project)
        self.link_task(self.task)
        self.task.unlink()
        self.assertIs(self.extras()["task"], False)

    # -- plain ORM/RPC writes follow the same rules ---------------------------

    def owner_board(self):
        return self.board.with_user(self.owner)

    def test_write_unreadable_project_rejected(self):
        with self.assertRaises(AccessError):
            self.owner_board().write({"project_id": self.private_project.id})
        self.assertFalse(self.board.project_id)

    def test_write_unreadable_task_rejected(self):
        with self.assertRaises(AccessError):
            self.owner_board().write({"task_id": self.private_task.id})
        self.assertFalse(self.board.task_id)

    def test_write_task_from_other_project_rejected(self):
        self.owner_board().write({"project_id": self.project.id})
        with self.assertRaises(ValidationError):
            self.owner_board().write({"task_id": self.task_2.id})
        with self.assertRaises(ValidationError):
            self.owner_board().write({
                "project_id": self.project_2.id, "task_id": self.task.id,
            })
        self.assertFalse(self.board.task_id)

    def test_write_project_task_without_project_rejected(self):
        with self.assertRaises(ValidationError):
            self.owner_board().write({"task_id": self.task.id})
        self.assertFalse(self.board.task_id)

    def test_create_with_unreadable_project_rejected(self):
        with self.assertRaises(AccessError):
            self.env["whiteboard.board"].with_user(self.owner).create({
                "name": "Pizarra creada", "project_id": self.private_project.id,
            })

    def test_write_valid_links(self):
        self.owner_board().write({
            "project_id": self.project.id, "task_id": self.task.id,
        })
        self.assertEqual(self.board.task_id, self.task)

    def test_write_changing_project_clears_task_keeps_todo(self):
        self.owner_board().write({
            "project_id": self.project.id, "task_id": self.task.id,
        })
        self.owner_board().write({"project_id": self.project_2.id})
        self.assertFalse(self.board.task_id)
        self.owner_board().write({"task_id": self.todo.id})
        self.owner_board().write({"project_id": False})
        self.assertEqual(self.board.task_id, self.todo)

    # -- list column label ----------------------------------------------------

    def test_project_label(self):
        self.assertFalse(self.owner_board().project_label)
        self.link(self.project)
        self.board.invalidate_recordset()
        self.assertEqual(self.owner_board().project_label, "Proyecto Demo")

    def test_project_label_without_access(self):
        if not _share_installed(self.env):
            self.skipTest("odoo_whiteboard_share not installed")
        self.add_to_private_team(self.owner)
        self.assertTrue(self.link(self.private_project)["ok"])
        self.add_member(self.pedro, "viewer")
        self.board.invalidate_recordset()
        self.assertEqual(
            self.board.with_user(self.pedro).project_label,
            "Project not accessible",
        )
        self.board.invalidate_recordset()
        self.assertEqual(self.owner_board().project_label, "Proyecto Privado Demo")
        # Read through the ORM like the list view does.
        row = self.board.with_user(self.pedro).read(["project_label"])[0]
        self.assertEqual(row["project_label"], "Project not accessible")

    def test_manifest_depends_community_only(self):
        depends = set(get_manifest("odoo_whiteboard_project")["depends"])
        self.assertLessEqual(depends, {"odoo_whiteboard", "project"})

    # -- view ids for the panel dialogs ----------------------------------

    def test_link_view_ids(self):
        ids = self.Board(self.pedro).get_board_link_view_ids()
        self.assertEqual(
            ids["project_form"],
            self.env.ref("project.project_project_view_form_simplified").id,
        )
        self.assertEqual(
            ids["task_form"], self.env.ref("project.quick_create_task_form").id,
        )
        todo_view = self.env.ref(
            "project_todo.project_task_view_todo_quick_create_form",
            raise_if_not_found=False,
        )
        # project_todo is optional: its quick-create form, else the task one.
        self.assertEqual(
            ids["todo_form"], todo_view.id if todo_view else ids["task_form"],
        )
