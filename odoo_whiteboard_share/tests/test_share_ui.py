from odoo.tests.common import tagged
from odoo.tools.safe_eval import safe_eval

from .common import ShareCase

FORM_SPEC = {
    "name": {},
    "user_id": {"fields": {"display_name": {}}},
    "member_ids": {"fields": {"user_id": {"fields": {"display_name": {}}}, "role": {}}},
}


@tagged("post_install", "-at_install")
class TestShareUi(ShareCase):

    def setUp(self):
        super().setUp()
        self.add_member(self.editor, "editor")
        self.add_member(self.viewer, "viewer")

    def _shared_action(self):
        return self.env.ref("odoo_whiteboard_share.action_whiteboard_shared_with_me")

    def _shared_search(self, user):
        domain = safe_eval(self._shared_action().domain, {"uid": user.id})
        return self.Board(user).search(domain)

    def test_shared_action_domain(self):
        # Shared with me: the editor sees the owner's board.
        self.assertIn(self.board, self._shared_search(self.editor))
        # Shared by me: the owner sees his own board that has members.
        self.assertIn(self.board, self._shared_search(self.owner))
        # Neither: a stranger sees nothing.
        self.assertFalse(self._shared_search(self.stranger))

    def test_shared_action_excludes_own_board_without_members(self):
        created = self.Board(self.owner).create_board("Owner private board")
        private = self.env["whiteboard.board"].browse(created["id"])
        self.assertNotIn(private, self._shared_search(self.owner))

    def test_shared_action_excludes_unshared_board_of_others(self):
        created = self.Board(self.stranger).create_board("Stranger private board")
        foreign = self.env["whiteboard.board"].browse(created["id"])
        for user in (self.owner, self.editor, self.viewer):
            with self.subTest(user=user.login):
                self.assertNotIn(foreign, self._shared_search(user))

    def test_shared_action_excludes_archived(self):
        self.board.sudo().active = False
        self.assertFalse(self._shared_search(self.owner))
        self.assertFalse(self._shared_search(self.editor))

    def test_shared_action_filters(self):
        view = self.env.ref("odoo_whiteboard_share.view_whiteboard_board_search_shared")
        self.assertEqual(self._shared_action().search_view_id, view)
        filters = {
            node.get("name"): node.get("domain")
            for node in view._get_combined_arch().iter("filter")
        }
        mine = self.Board(self.owner).search(
            safe_eval(filters["shared_by_me"], {"uid": self.owner.id}))
        self.assertIn(self.board, mine)
        self.assertNotIn(self.board, self.Board(self.owner).search(
            safe_eval(filters["shared_with_me"], {"uid": self.owner.id})))
        theirs = self.Board(self.editor).search(
            safe_eval(filters["shared_with_me"], {"uid": self.editor.id}))
        self.assertIn(self.board, theirs)
        self.assertNotIn(self.board, self.Board(self.editor).search(
            safe_eval(filters["shared_by_me"], {"uid": self.editor.id})))

    def test_shared_list_allows_create_not_delete(self):
        action = self._shared_action()
        context = safe_eval(action.context, {"uid": self.editor.id})
        self.assertNotEqual(context.get("create"), False)
        arch = self.env.ref(
            "odoo_whiteboard_share.view_whiteboard_board_list_shared"
        )._get_combined_arch()
        self.assertNotEqual(arch.get("create"), "0")
        self.assertEqual(arch.get("delete"), "0")

    def test_create_from_shared_is_owned_by_current_user(self):
        context = safe_eval(self._shared_action().context, {"uid": self.editor.id})
        self.assertEqual(context.get("default_user_id"), self.editor.id)
        board = self.Board(self.editor).with_context(**context).create(
            {"name": "Created from Shared"}
        )
        self.assertEqual(board.user_id, self.editor)
        # Even a forged default owner is ignored by the server.
        forged = self.Board(self.editor).with_context(
            default_user_id=self.owner.id
        ).create({"name": "Forged owner"})
        self.assertEqual(forged.user_id, self.editor)

    def test_shared_menu(self):
        menu = self.env.ref("odoo_whiteboard_share.menu_whiteboard_shared")
        self.assertEqual(menu.action, self._shared_action())
        self.assertEqual(menu.with_context(lang="en_US").name, "Shared")
        root = self.env.ref("odoo_whiteboard.menu_whiteboard_root")
        children = self.env["ir.ui.menu"].with_user(self.editor).search(
            [("parent_id", "=", root.id)])
        self.assertEqual(children[:1], self.env.ref("odoo_whiteboard.menu_whiteboard_saved"))
        self.assertIn(menu, children)

    def test_current_shared_board_in_list(self):
        result = self.Board(self.editor).get_user_boards(0, 50, self.board.id)
        self.assertEqual(result["current_board"]["id"], self.board.id)
        self.assertNotIn(self.board.id, [b["id"] for b in result["boards"]])

    def test_current_board_of_stranger_not_listed(self):
        result = self.Board(self.stranger).get_user_boards(0, 50, self.board.id)
        self.assertFalse(result["current_board"])

    def test_form_view_loads_for_owner_and_member(self):
        for user in (self.owner, self.editor, self.viewer):
            with self.subTest(user=user.login):
                views = self.Board(user).get_views([(False, "form")])
                self.assertIn("form", views["views"])

    def test_member_can_open_form_record(self):
        for user in (self.editor, self.viewer):
            with self.subTest(user=user.login):
                data = self.board.with_user(user).web_read(FORM_SPEC)
                self.assertEqual(data[0]["name"], "Shared board")

    def test_owner_sees_all_members_in_form(self):
        data = self.board.with_user(self.owner).web_read(FORM_SPEC)
        self.assertEqual(len(data[0]["member_ids"]), 2)
