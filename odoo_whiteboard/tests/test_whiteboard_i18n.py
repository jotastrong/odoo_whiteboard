import re

from odoo.modules.module import get_module_path
from odoo.tests.common import TransactionCase, tagged

# Informal (tú) forms: the Spanish translations use usted throughout.
INFORMAL = re.compile(
    r"\b(tienes|puedes|quieres|estás|estuviste|tú|tu|tus)\b", re.IGNORECASE,
)


@tagged("post_install", "-at_install")
class TestWhiteboardSpanish(TransactionCase):
    """es.po of the whiteboard addons present in the addons path."""

    def test_spanish_uses_usted(self):
        checked = 0
        for module in ("odoo_whiteboard", "odoo_whiteboard_share", "odoo_whiteboard_project"):
            path = get_module_path(module, display_warning=False)
            if not path:
                continue
            with open(f"{path}/i18n/es.po", encoding="utf-8") as po:
                for number, line in enumerate(po, 1):
                    if line.startswith("msgstr") or line.startswith('"'):
                        with self.subTest(module=module, line=number):
                            self.assertIsNone(INFORMAL.search(line), line)
            checked += 1
        self.assertGreater(checked, 0)
