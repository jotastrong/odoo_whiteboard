""""Shared with me" is renamed "Shared".

Odoo does not overwrite existing translations on update, so the old
"Compartidas conmigo" would stay as the menu and action name. Keep only the
English source on those two records; the translations of i18n/*.po are
loaded right after this script and fill the other languages.
"""

RECORDS = (
    ("ir_ui_menu", "ir.ui.menu", "menu_whiteboard_shared"),
    ("ir_act_window", "ir.actions.act_window", "action_whiteboard_shared_with_me"),
)


def migrate(cr, version):
    if not version:
        return
    for table, model, xmlid in RECORDS:
        cr.execute(
            f"""
            UPDATE {table} t
               SET name = jsonb_build_object('en_US', t.name->>'en_US')
              FROM ir_model_data d
             WHERE d.module = 'odoo_whiteboard_share'
               AND d.model = %s AND d.name = %s AND d.res_id = t.id
            """,
            (model, xmlid),
        )
