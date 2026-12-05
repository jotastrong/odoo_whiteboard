{
    "name": "Whiteboard Projects",
    "summary": "Link a whiteboard to a project and to one of its tasks or a to-do",
    # Plain text on purpose: without it Odoo renders README.md as reStructuredText.
    "description": (
        "Link a whiteboard to a project, and optionally to a task of that "
        "project or to a to-do. Only the board owner changes the link; "
        "everyone sees it with their own access rights. See README.md for "
        "details."
    ),
    "version": "20.0.1.0.0",
    "category": "Productivity",
    "author": "JP Rodríguez",
    "license": "LGPL-3",
    "depends": ["odoo_whiteboard", "project"],
    "data": [
        "views/whiteboard_board_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "odoo_whiteboard_project/static/src/board_project_panel.scss",
            "odoo_whiteboard_project/static/src/board_project_panel.xml",
            "odoo_whiteboard_project/static/src/board_project_panel.js",
        ],
    },
    "installable": True,
    "application": False,
}
