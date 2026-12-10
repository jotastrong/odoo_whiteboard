from odoo.fields import Command
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestWhiteboardMenus(TransactionCase):
    """The app opens "My Boards"; there is no "Open Whiteboard" menu."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Whiteboard Menu User",
            "login": "whiteboard_menu_user",
            "email": "whiteboard-menu@example.invalid",
            "company_id": cls.env.company.id,
            "company_ids": [Command.set([cls.env.company.id])],
            "group_ids": [Command.set([cls.env.ref("base.group_user").id])],
        })
        cls.root = cls.env.ref("odoo_whiteboard.menu_whiteboard_root")
        cls.my_boards = cls.env.ref("odoo_whiteboard.action_whiteboard_board")

    def test_open_whiteboard_menu_removed(self):
        self.assertFalse(
            self.env.ref("odoo_whiteboard.menu_whiteboard_open", raise_if_not_found=False)
        )
        children = self.env["ir.ui.menu"].search([("parent_id", "=", self.root.id)])
        client = self.env.ref("odoo_whiteboard.action_whiteboard_client")
        self.assertNotIn(client, children.mapped("action"))

    def test_client_action_kept(self):
        # The buttons that open a board still use the client action.
        client = self.env.ref("odoo_whiteboard.action_whiteboard_client")
        self.assertEqual(client.tag, "odoo_whiteboard.whiteboard_action")

    def test_my_boards_is_first_submenu(self):
        children = self.env["ir.ui.menu"].with_user(self.user).search(
            [("parent_id", "=", self.root.id)]
        )
        self.assertEqual(
            children[:1], self.env.ref("odoo_whiteboard.menu_whiteboard_saved")
        )

    def test_app_opens_my_boards(self):
        menus = self.env["ir.ui.menu"].with_user(self.user).load_web_menus(False)
        self.assertEqual(menus[self.root.id]["actionID"], self.my_boards.id)
        self.assertEqual(menus[self.root.id]["actionModel"], "ir.actions.act_window")

    def test_root_menu_has_icon(self):
        self.assertEqual(self.root.web_icon, "odoo_whiteboard,static/description/icon.png")
