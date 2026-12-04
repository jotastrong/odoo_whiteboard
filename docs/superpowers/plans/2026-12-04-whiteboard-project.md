# Etapa 3 — Modo vista, Editar/Terminar y Proyecto — Plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Toda pizarra abre en modo vista con Editar/Terminar; un módulo nuevo vincula la pizarra a un proyecto de Odoo (y, opcionalmente, a una tarea de ese proyecto o a un "Por hacer") y muestra su panel.

**Architecture:** El núcleo `odoo_whiteboard` gana `state.editing`, los botones Editar/Terminar, un hook de servidor `_board_payload_extras` y una categoría de registro `odoo_whiteboard.board_panels` que renderiza paneles sobre el lienzo. `odoo_whiteboard_share` pasa a tomar el turno al apretar Editar y gana `release_board_lock`. El módulo nuevo `odoo_whiteboard_project` agrega `project_id`, los datos del panel vía extras y un panel OWL registrado en la categoría.

**Tech Stack:** Odoo 20 (Community, imagen `odoo:20.0`), OWL 3, Fabric.js 5.3.0, tests Python de Odoo, E2E en navegador con scripts de `whiteboard_dev/e2e/` ejecutados vía Chrome DevTools (`evaluate_script`).

**Spec:** `docs/superpowers/specs/2026-12-04-whiteboard-project-design.md`

## Global Constraints

- Rama `20.0-project` (sale de `20.0-zoom`). Nada se instala en producción (`crm_seguros20`), ni push/PR, sin autorización de JP.
- Solo base desechable: pod `wb-test` (`whiteboard_dev/wb-test.sh`), datos sintéticos (Juan Pérez, María Soto, Pedro Rojas, `@example.invalid`).
- Compatibilidad Community + Enterprise/Odoo.sh: `depends` solo de módulos Community (`odoo_whiteboard`, `project`); nada de `web_enterprise` ni clases/plantillas del tema Enterprise; sin dependencias externas.
- Licencia LGPL-3 en el módulo nuevo; autor "JP Rodríguez" como en `share`; conservar atribuciones de Gadero y Fabric.js.
- Textos de UI en inglés con traducción en `i18n/es.po`: "Edit"→"Editar", "Done"→"Terminar", "Project"→"Proyecto", "Responsible"→"Responsable", "Stage"→"Etapa", "Status"→"Estado", "Link project"→"Vincular proyecto", "Change"→"Cambiar", "Unlink"→"Quitar vínculo", "Project not accessible"→"Proyecto sin acceso", "Archived project"→"Proyecto archivado".
- Inactividad en edición: `EDIT_IDLE_MS = 5 * 60 * 1000`. Turno: `LOCK_TTL_SECONDS = 30` (se elimina `LOCK_GRACE_SECONDS`).
- Versiones: `odoo_whiteboard` y `odoo_whiteboard_share` → `20.0.1.1.0`; `odoo_whiteboard_project` → `20.0.1.0.0`.
- Ícono de menú: `web_icon="odoo_whiteboard,static/description/icon_odoo20.png"`; el `icon.png` de Gadero no se modifica.
- La carpeta `docs/superpowers/` se quita antes de cualquier PR a upstream.

## Review Focus

1. Cambiar de pizarra en el selector mientras se edita una compartida: debe guardar/soltar el turno de la anterior y abrir la nueva en modo vista (Task 4, `view_mode_shared_turn.js` caso "switch").
2. Atajos de teclado en modo vista (Supr/Retroceso, Ctrl+Z, Ctrl+Y, Ctrl+S) no deben cambiar ni guardar el lienzo (Task 2, `view_mode_personal.js` caso "keys").
3. "Terminar" con conflicto de revisión no sale de edición y conserva el dibujo en pantalla (Task 2, caso "conflict").
4. Proyecto visible para el dueño pero privado para un miembro: el miembro ve "Proyecto sin acceso", sin nombre (Task 5, `test_extras_member_without_project_access`).
5. Revocar acceso o bajar a lector mientras se edita: sale de edición sin perder el aviso de acceso (Task 4, caso "revoke").

---

### Task 1: Hook de extras e ícono en el núcleo (servidor)

**Files:**
- Modify: `odoo_whiteboard/models/models.py` (`_board_payload` ~l.557, junto a `acquire_board_lock` ~l.1417)
- Modify: `odoo_whiteboard/views/whiteboard_action.xml` (menuitem raíz)
- Create: `odoo_whiteboard/static/description/icon_odoo20.svg` (copiar `docs/superpowers/specs/2026-12-04-icon-draft.svg`), `odoo_whiteboard/static/description/icon_odoo20.png` (256×256, generado con `google-chrome --headless --screenshot` sobre el SVG, fondo transparente)
- Test: `odoo_whiteboard/tests/test_whiteboard_hooks.py`

**Interfaces:**
- Produces: `WhiteboardBoard._board_payload_extras(self, board) -> dict` (núcleo: `{}`); `_board_payload` incluye clave `"extras"`. `@api.model release_board_lock(self, board_id) -> dict` en el núcleo: `{"ok": True}` si hay acceso de escritura, si no `dict(self._access_denied_error(), ok=False)`.

- [ ] **Step 1: Tests que fallan**

```python
def test_payload_has_empty_extras(self):
    board = self.Board.create_board("Extras")
    payload = self.Board.get_board_data(board["id"])
    self.assertEqual(payload["extras"], {})

def test_release_lock_standalone_is_noop(self):
    board = self.Board.create_board("Release")
    self.assertEqual(self.Board.release_board_lock(board["id"]), {"ok": True})

def test_root_menu_has_odoo20_icon(self):
    menu = self.env.ref("odoo_whiteboard.menu_whiteboard_root")
    self.assertEqual(menu.web_icon, "odoo_whiteboard,static/description/icon_odoo20.png")
    with file_open("odoo_whiteboard/static/description/icon_odoo20.png", "rb") as f:
        self.assertEqual(f.read(8), b"\x89PNG\r\n\x1a\n")
```
(`self.Board` según el patrón del archivo; `from odoo.tools import file_open`.)

- [ ] **Step 2:** `whiteboard_dev/wb-test.sh test /odoo_whiteboard` → Expected: 3 fallos (KeyError `extras`, AttributeError `release_board_lock`, web_icon falso).
- [ ] **Step 3:** Implementar los dos métodos, `"extras": self._board_payload_extras(board)` en `_board_payload`, `web_icon` en el menuitem, archivos de ícono.
- [ ] **Step 4:** `whiteboard_dev/wb-test.sh test` → Expected: `0 failed, 0 error(s)` (138 tests: 136 + nuevos de este task, ajustar número real).
- [ ] **Step 5:** Commit `feat(core): payload extras hook, release_board_lock stub, Odoo 20 menu icon`.

### Task 2: Modo vista y Editar/Terminar en pizarras propias (cliente núcleo)

**Files:**
- Modify: `odoo_whiteboard/static/src/whiteboard_action/whiteboard_action.js`, `whiteboard_action.xml` (barra junto a `.o_whiteboard_zoom`), `whiteboard_action.scss`, `odoo_whiteboard/i18n/es.po`
- Test: `whiteboard_dev/e2e/view_mode_personal.js` (nuevo; usa `open_fresh_personal.js` como precondición)

**Interfaces:**
- Produces: `state.editing: boolean`; `get canEdit()` exige además `state.editing`; `async startEditing(): Promise<boolean>`; `async finishEditing(): Promise<boolean>` (true si salió de edición); `this._editIdleMs` (instancia, por defecto `EDIT_IDLE_MS`, ajustable desde E2E); botones `.o_wb_edit_start` y `.o_wb_edit_finish`.
- `_loadBoardFromServer` deja `state.editing = false` en toda carga.

- [ ] **Step 1: E2E que falla** — `view_mode_personal.js` devuelve `{pass, ...}` con estos casos:
  - "open": tras abrir, `wb.state.editing === false`, existe `.o_wb_edit_start`, `canvas.isDrawingMode === false`, pan con Espacio+arrastre y `zoomIn()` cambian `viewportTransform`.
  - "keys": con un rectángulo seleccionable en modo vista, `Delete`, `Ctrl+Z`, `Ctrl+S` no cambian `canvas.getObjects().length` ni `state.boardRevision`.
  - "edit": clic en `.o_wb_edit_start` → `editing === true`, se puede agregar un objeto; clic en `.o_wb_edit_finish` → guardado (`state.dirty === false`, revisión +1) y `editing === false`.
  - "conflict": en edición, otra llamada RPC `save_my_board` sube la revisión; `finishEditing()` resuelve `false`, `editing` sigue `true` y `state.saveConflict === true`.
  - "idle": `wb._editIdleMs = 300`; tras entrar a editar y esperar 800 ms, `editing === false`.
  - "viewer": lector (María en "Pizarra compartida demo") no ve `.o_wb_edit_start`.
- [ ] **Step 2:** Ejecutar con `evaluate_script` en la pestaña admin → Expected: `pass: false` (no existe `.o_wb_edit_start`).
- [ ] **Step 3:** Implementar. Notas: `finishEditing` usa `_saveBoard({manual: true})` si `state.dirty`; no sale si queda `dirty`/`saveConflict`. El temporizador de inactividad se reinicia con cada cambio del lienzo (donde hoy se marca `dirty`) y al expirar llama `finishEditing()` y avisa "You were inactive, editing was closed." → "Estuviste inactivo; se cerró la edición.". Atajos de edición se ignoran si `!canEdit` (ya existe en parte; completar).
- [ ] **Step 4:** E2E → `pass: true`; repetir `zoom_pan.js`, `zoom_review_fixes.js`, `two_tabs_same_user.js`, `conflict_*.js` (entrando a editar primero donde haga falta: ajustar esos scripts para llamar `wb.startEditing()`) → todos `pass: true`. Consola sin errores.
- [ ] **Step 5:** Commit `feat(core): open boards in view mode with Edit/Done`.

### Task 3: Turno al entrar y al salir (servidor share)

**Files:**
- Modify: `odoo_whiteboard_share/models/whiteboard_board.py` (`save_my_board` ~l.183, nuevo `release_board_lock`, borrar `LOCK_GRACE_SECONDS`)
- Test: `odoo_whiteboard_share/tests/test_share_lock.py`

**Interfaces:**
- Produces: `release_board_lock(board_id) -> {"ok": True, "lock": <_board_lock_info>}`; solo limpia `lock_user_id`/`lock_expires_at` si el turno es del usuario actual; sin acceso → `dict(self._access_denied_error(), ok=False)`.

- [ ] **Step 1: Tests que fallan** — reemplazar `test_save_releases_after_grace` por:

```python
def test_save_keeps_turn_for_ttl(self):
    self._acquire(self.editor)
    self.assertTrue(self._save(self.editor).get("ok"))
    remaining = (self.board.lock_expires_at - fields.Datetime.now()).total_seconds()
    self.assertGreater(remaining, 25)
    self.assertEqual(self.board.lock_user_id, self.editor)

def test_release_frees_own_turn(self):
    self._acquire(self.editor)
    self.assertTrue(self.Board(self.editor).release_board_lock(self.board.id)["ok"])
    self.assertFalse(self.board.lock_user_id)
    self.assertTrue(self._acquire(self.owner)["ok"])

def test_release_does_not_free_others_turn(self):
    self._acquire(self.editor)
    self.Board(self.owner).release_board_lock(self.board.id)
    self.assertEqual(self.board.lock_user_id, self.editor)

def test_release_without_access(self):
    self.assertFalse(self.Board(self.outsider).release_board_lock(self.board.id)["ok"])

def test_same_user_two_tabs_share_turn(self):
    self.assertTrue(self._acquire(self.editor)["ok"])
    self.assertTrue(self._acquire(self.editor)["ok"])  # per-user turn, documented
```
(usar los helpers/usuarios de `tests/common.py`; si no hay `outsider`, crear un usuario interno sin membresía. Invalidar caché antes de leer `lock_*`.)
- [ ] **Step 2:** `wb-test.sh test /odoo_whiteboard_share` → Expected: fallan los 4 primeros.
- [ ] **Step 3:** Implementar; `save_my_board` usa `LOCK_TTL_SECONDS`.
- [ ] **Step 4:** `wb-test.sh test` → `0 failed, 0 error(s)`; `wb-test.sh concurrency` → `CONCURRENCY: PASS`.
- [ ] **Step 5:** Commit `feat(share): keep turn after save, add release_board_lock`.

### Task 4: Turno ligado a Editar/Terminar (cliente núcleo)

**Files:**
- Modify: `whiteboard_action.js` (`startEditing`, `finishEditing`, `_ensureTurn`, intervalo de `TURN_POLL_MS`, `onSelectBoard`, `_setAccessLost`, `_applyTurnStatus`)
- Test: `whiteboard_dev/e2e/view_mode_shared_turn.js` (nuevo); actualizar `share_turn_*.js`, `share_revoke_open_tab.js`, `share_viewer_readonly.js`

**Interfaces:**
- Consumes: `acquire_board_lock`, `release_board_lock` (Task 1/3), `startEditing`/`finishEditing` (Task 2).
- Comportamiento: `startEditing` con `uses_lock` llama `acquire_board_lock`; si `ok` → `editing = true`; si no → queda en vista, `turnOther = true`, aviso existente. Mientras `editing && uses_lock`, el intervalo renueva el turno cuando `Date.now() >= _turnRenewAfter`, **aunque la pestaña esté oculta**. `finishEditing` llama `release_board_lock` tras guardar. `onSelectBoard` y la navegación desde paneles llaman `finishEditing()` antes de cambiar; si devuelve false, no cambian. `_setAccessLost` y la pérdida de `can_write` ponen `editing = false`.

- [ ] **Step 1: E2E que falla** — dos pestañas (admin dueño, Juan editor) sobre "Pizarra compartida demo", casos:
  - "editBlocks": admin `startEditing()` → true; Juan `startEditing()` → false, `turnOther === true`, borde ámbar.
  - "finishHandsOver": admin dibuja y `finishEditing()`; Juan `startEditing()` → true en < 4 s.
  - "hiddenKeepsTurn": admin edita, se simula `visibilityState` oculto por 35 s (override de `document.visibilityState` en la pestaña), Juan `startEditing()` → false.
  - "lostTurn": admin edita con cambio sin guardar, se fuerza vencimiento (`_expire` vía RPC de prueba no existe: usar `release_board_lock` desde la pestaña de admin por RPC directo + Juan toma el turno); al siguiente guardado de admin aparece `saveConflict === true` y el objeto sigue en el lienzo.
  - "switch": admin edita, cambia de pizarra en el selector → el turno de la compartida queda libre (Juan `startEditing()` → true) y la nueva abre con `editing === false`.
  - "revoke": admin baja a Juan a lector mientras Juan edita → tras el poll, Juan `editing === false` y sin `.o_wb_edit_start`.
- [ ] **Step 2:** Ejecutar → Expected `pass: false` (hoy el turno se toma con el primer trazo).
- [ ] **Step 3:** Implementar.
- [ ] **Step 4:** E2E nuevo `pass: true`; scripts `share_*.js` ajustados (entrar con `startEditing()`) `pass: true`; `view_mode_personal.js` sigue `pass: true`.
- [ ] **Step 5:** Commit `feat(core): take the edit turn on Edit and release it on Done`.

### Task 5: Módulo `odoo_whiteboard_project` (servidor)

**Files:**
- Create: `odoo_whiteboard_project/__init__.py`, `__manifest__.py`, `models/__init__.py`, `models/whiteboard_board.py`, `views/whiteboard_board_views.xml`, `security/` (no hace falta ACL nueva), `static/description/icon.png` (copia del `icon.png` del núcleo), `i18n/es.po`, `README.md`, `tests/__init__.py`, `tests/test_board_project.py`
- Modify: `whiteboard_dev/wb-test.sh` (agregar `odoo_whiteboard_project` a `MODULES`/`TAGS` si existe el directorio), `whiteboard_dev/seed_synthetic.py` (proyecto "Proyecto Demo" con responsable Juan Pérez y uno privado "Proyecto Privado Demo" con `privacy_visibility="followers"`; tarea "Tarea Demo" en "Proyecto Demo" asignada a María Soto; dar a Juan y María grupo Proyecto usuario)

**Interfaces:**
- Manifest: `"depends": ["odoo_whiteboard", "project"]`, `license: LGPL-3`, `version: 20.0.1.0.0`, assets en `web.assets_backend` (Task 6).
- `project_id = fields.Many2one("project.project", ondelete="set null", index=True)`.
- `task_id = fields.Many2one("project.task", ondelete="set null", index=True)`; `set_board_project` con proyecto distinto o `False` limpia `task_id` solo si la tarea tiene proyecto (un "Por hacer" se conserva).
- `@api.model set_board_task(self, board_id, task_id) -> dict`: requiere `can_manage` (`"forbidden"`); acepta una tarea con `task.project_id == board.project_id` (requiere proyecto vinculado) **o** un "Por hacer" (`not task.project_id`, sin exigir proyecto); cualquier otra → `{"ok": False, "error": "task_project"}`; tarea ilegible → `"task_access"`; `False` desvincula. Éxito → `{"ok": True, "task": _board_task_info(board)}`.
- `_board_task_info(self, board) -> dict | False`: `False` sin tarea; `{"no_access": True}`; si no `{"id", "name", "assignee_names", "stage_name", "date_deadline", "other_project", "is_todo"}` (`date_deadline` como string Odoo o `False`; `assignee_names` lista de nombres; `is_todo` = `not task.project_id`; `other_project` = `bool(task.project_id) and task.project_id != board.project_id`; `stage_name` de `stage_id` o, para "Por hacer", de `personal_stage_id`).
- `@api.model set_board_project(self, board_id, project_id) -> dict`: `project_id` int o `False`. Requiere `_board_permissions(board)["can_manage"]`; si no → `{"ok": False, "error": "forbidden"}`. Si `project_id` y el usuario no puede leer el proyecto → `{"ok": False, "error": "project_access"}`. Éxito → `{"ok": True, "project": _board_project_info(board)}`. No toca `revision` ni el turno.
- `_board_project_info(self, board) -> dict | False`: `False` sin proyecto; `{"no_access": True}` si no lo puede leer; `{"id", "name", "archived": True}` si archivado; si no `{"id", "name", "user_name", "stage_name", "status", "status_label", "archived": False}`; `stage_name` es `False` si el usuario no está en `project.group_project_stages`.
- `_board_payload_extras` → `{**super(), "project": self._board_project_info(board), "task": self._board_task_info(board)}`.
- `_check_board_write_fields`: un no-dueño no puede escribir `project_id` (AccessError).
- Vista lista/búsqueda de pizarras: columna `project_id`, filtro y agrupar por proyecto.

- [ ] **Step 1: Tests que fallan** (`test_board_project.py`, con usuarios sintéticos creados en `setUpClass`):
  - `test_owner_links_project`: `set_board_project` → `ok`, `extras["project"]["name"] == "Proyecto Demo"`, `user_name == "Juan Pérez"`, `status == "to_define"`.
  - `test_unlink_project`: `set_board_project(id, False)` → `extras["project"] is False`.
  - `test_non_owner_cannot_link`: editor/lector → `error == "forbidden"` (con share instalado se salta si no existe el modelo de miembros: `skipUnless`).
  - `test_cannot_link_unreadable_project`: dueño sin acceso al privado → `error == "project_access"`.
  - `test_extras_member_without_project_access`: dueño vincula el privado (dueño es seguidor), miembro sin acceso → `{"no_access": True}` y no aparece `"name"`.
  - `test_stage_hidden_without_group` / `test_stage_shown_with_group`.
  - `test_archived_project`: `archived is True`.
  - `test_deleted_project_unlinks`: `project.unlink()` → `extras["project"] is False`.
  - `test_link_does_not_bump_revision`.
  - `test_link_task_of_project`: `extras["task"]["name"]`, `assignee_names == ["María Soto"]`, `other_project is False`.
  - `test_task_from_other_project_rejected`: `error == "task_project"`.
  - `test_task_requires_project`: tarea con proyecto y pizarra sin proyecto → `error == "task_project"`.
  - `test_link_todo_without_project`: "Por hacer" de la dueña sin proyecto vinculado → `ok`, `is_todo is True`.
  - `test_unlinking_project_keeps_todo`.
  - `test_todo_of_other_user_not_readable`: miembro ve `{"no_access": True}`.
  - `test_changing_project_clears_task` y `test_unlinking_project_clears_task`.
  - `test_task_moved_to_other_project_flagged`: `other_project is True`.
  - `test_task_without_access`: `{"no_access": True}`.
  - `test_deleted_task_unlinks`.
  - `test_manifest_depends_community_only`: `depends ⊆ {"odoo_whiteboard", "project"}`.
- [ ] **Step 2:** `wb-test.sh test /odoo_whiteboard_project` → Expected: fallan (módulo sin modelos).
- [ ] **Step 3:** Implementar.
- [ ] **Step 4:** `wb-test.sh test` (tres módulos) → `0 failed, 0 error(s)`.
- [ ] **Step 5:** Commit `feat(project): link boards to projects (server)`.

### Task 6: Zona de paneles en el núcleo y panel de proyecto (cliente)

**Files:**
- Modify: `whiteboard_action.js` / `.xml` / `.scss` (zona `.o_whiteboard_panels` superpuesta al lienzo, esquina superior derecha, sin tapar `.o_whiteboard_zoom`)
- Create: `odoo_whiteboard_project/static/src/board_project_panel.js`, `.xml`, `.scss`; agregar a `assets` del manifest
- Test: `whiteboard_dev/e2e/project_panel.js`, `whiteboard_dev/e2e/project_link_create.js`, `whiteboard_dev/e2e/project_no_access.js`

**Interfaces:**
- Núcleo: `registry.category("odoo_whiteboard.board_panels")`, entradas `{ Component, sequence }`, ordenadas por `sequence`. Props a cada panel: `board: {id, name, revision, permissions, extras}`, `editing: boolean`, `reload: () => Promise`, `finishEditing: () => Promise<boolean>`. `state.boardExtras` se llena desde `payload.extras` en cada carga. Sin entradas → la zona no se renderiza.
- Panel: `registry.category("odoo_whiteboard.board_panels").add("project", { Component: BoardProjectPanel, sequence: 10 })`.
  - Clic en el nombre: `await props.finishEditing()`; si true → `orm.call("project.project", "action_view_tasks", [[id]])` y `action.doAction(result)` (misma pestaña; "Atrás" vuelve a la pizarra por `params.board_id`).
  - Vincular/Cambiar (solo `permissions.can_manage`): `SelectCreateDialog` de `@web/views/view_dialogs/select_create_dialog` sobre `project.project`; "Nuevo" abre `FormViewDialog` con `viewId` de `project.project_project_view_form_simplified` (buscar id con `orm.call("ir.model.data", "check_object_reference", ["project", "project_project_view_form_simplified"])` o equivalente Odoo 20 verificado), y al guardar vincula el id creado. "Nuevo" solo si el usuario tiene permiso de crear proyectos (`user.checkAccessRight`/`has_access` Odoo 20). Tras vincular/quitar: `props.reload()`.
  - Sección tarea (si hay proyecto): nombre, asignados, etapa, fecha límite (DD-MM-AAAA en es); clic → `finishEditing()` y luego `doAction({type: "ir.actions.act_window", res_model: "project.task", res_id, views: [[false, "form"]]})`. "Link task"→"Vincular tarea" / "Remove task"→"Quitar tarea" (solo `can_manage`): `SelectCreateDialog` sobre `project.task` con dominio `[["project_id", "=", project.id]]`; "New" abre `FormViewDialog` con `project.quick_create_task_form` y contexto `default_project_id`. Al elegir o crear un "Por hacer", antes de `set_board_task` se muestra `ConfirmationDialog` con "This to-do is personal. If you share this board, you may be sharing personal information. Link it anyway?"→"Este Por hacer es personal. Si compartes esta pizarra, podrías compartir información personal. ¿Vincularlo igual?"; cancelar no vincula (un "Por hacer" recién creado queda creado, sin vincular). `is_todo` → rótulo "To-do"→"Por hacer" y botón "Link to-do"→"Vincular por hacer" (selector dominio `[["project_id", "=", false], ["user_ids", "in", [uid]]]`; "New" con `project_todo.project_task_view_todo_quick_create_form` si existe, si no `project.quick_create_task_form` sin `default_project_id`); `other_project` → aviso "The task is in another project"→"La tarea está en otro proyecto".
  - Estado como punto de color por `status` (on_track verde, at_risk ámbar, off_track rojo, on_hold gris, to_define sin color, done azul) + `status_label`.

- [ ] **Step 1: E2E que fallan:**
  - `project_panel.js`: pizarra vinculada a "Proyecto Demo" → `.o_wb_project_panel` muestra nombre, "Juan Pérez", estado; sin fila de etapa (grupo no activado); visible en modo vista; clic → URL/acción del proyecto, `history.back()` → pizarra en modo vista con el mismo `boardId`.
  - `project_link_create.js`: dueño, pizarra sin proyecto → "Link project" → "New" → nombre "Proyecto E2E <ts>" → guardar → panel lo muestra; editor (Juan) no ve el botón.
  - `project_todo.js`: dueño sin proyecto → "Link to-do" → elegir "Por hacer" existente → aparece el aviso; "Cancelar" no vincula; repetir y confirmar → panel con rótulo "To-do"/"Por hacer"; clic → formulario; Atrás → pizarra.
  - `project_task.js`: dueño con proyecto → "Link task" → "New" → "Tarea E2E <ts>" → panel la muestra; clic → formulario de la tarea, `history.back()` → pizarra; "Remove task" la quita.
  - `project_no_access.js`: pizarra compartida vinculada al privado → Pedro (lector, sin acceso al proyecto) ve "Project not accessible"/"Proyecto sin acceso" y el clic no navega.
- [ ] **Step 2:** Ejecutar → `pass: false`.
- [ ] **Step 3:** Implementar.
- [ ] **Step 4:** Los tres E2E `pass: true`; repetir `view_mode_personal.js` y `view_mode_shared_turn.js` → `pass: true`; con el módulo de proyectos **desinstalado** (`init` sin él) la pizarra no muestra zona de paneles y `view_mode_personal.js` pasa.
- [ ] **Step 5:** Commit `feat: board panel slot and project panel`.

### Task 7: Cierre — documentación, traducciones, versiones y regresión completa

**Files:**
- Modify: `CHANGELOG.md` (raíz y `odoo_whiteboard/CHANGELOG.md`), `README.md`, `odoo_whiteboard_share/README.md`, manifests (versiones), `i18n/es.po` de los tres módulos, `whiteboard_dev/README.md` (nuevos E2E y número de tests)

- [ ] **Step 1:** Copiar `odoo_whiteboard/static/description/icon.png` a `odoo_whiteboard_share/static/description/icon.png`. Subir versiones según Global Constraints; documentar modo vista, Editar/Terminar, turno, punto de extensión y el módulo de proyectos (incluida la nota de compatibilidad Community/Enterprise y que Enterprise se revisó por código).
- [ ] **Step 2:** `wb-test.sh test` en BD nueva → `0 failed, 0 error(s)`; `wb-test.sh concurrency` → `PASS`; `wb-test.sh init` + `update` sin errores en log.
- [ ] **Step 3:** Revisión de compatibilidad: `command grep -rn "web_enterprise\|o_home_menu\|enterprise" odoo_whiteboard* ` → sin coincidencias en código.
- [ ] **Step 4:** Todos los E2E de `whiteboard_dev/e2e/` → `pass: true`; consola sin errores; capturas en modo vista, edición, panel y menú de inicio con el ícono.
- [ ] **Step 5:** Commit `docs: stage 3 changelog, README and translations`.
