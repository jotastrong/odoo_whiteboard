# Etapa 3 — Pizarra ↔ Proyecto de Odoo (diseño)

Fecha: 04-12-2026 · Rama: `20.0-project` (sale de `20.0-zoom`, lo que corre en producción)

## 1. Intención

En Del Pacífico la pizarra se usa para dibujar cómo va un trabajo. Hoy, al abrir una pizarra, se
entra directo a dibujar: no hay forma de solo mirarla sin riesgo de modificarla, y el dibujo no
está conectado con nada del resto de Odoo.

JP quiere que:

1. Toda pizarra se abra primero **para mirar**: ver el dibujo, moverse y hacer zoom. Editar es
   un paso deliberado ("a todas, que siempre se comporten igual").
2. Mientras se mira, se vea un **pequeño panel del proyecto** asociado: nombre, responsable,
   etapa y estado.
3. Al apretar el panel se llegue al **proyecto en la app Proyectos**.
4. Desde la pizarra se pueda **vincular un proyecto existente o crear uno nuevo** con la ventana
   de creación de Proyectos.

JP eligió esta opción para la etapa 3 por sobre la edición simultánea en tiempo real, que queda
fuera.

## 2. Objetivos, no-objetivos y anti-objetivos

**Objetivos**
- Modo vista por defecto en todas las pizarras (propias, compartidas, de lectura).
- Botones "Editar" / "Terminar" para entrar y salir de la edición.
- Vínculo opcional pizarra → proyecto, con panel de resumen y salto al proyecto.
- Crear el proyecto desde la pizarra y dejarlo vinculado.

**No-objetivos**
- Edición en tiempo real o simultánea.
- Mostrar tareas, horas, hitos ni otros datos del proyecto más allá de los cuatro campos.
- Vincular a otros modelos (oportunidades del CRM, etc.).
- Ver o programar **actividades** de Odoo desde la pizarra (JP: "si queda fuera en esta etapa no
  hay problema"). Candidato para una etapa siguiente: lista de actividades pendientes del
  proyecto/tarea vinculado y botón "Programar actividad" con el diálogo estándar. El punto de extensión lo permitiría
  más adelante, pero no se construye ahora.
- Ver las pizarras desde la ficha del proyecto (pestaña o botón inteligente en Proyectos).
- Activar etapas de proyecto en producción. Es configuración de producción y decide JP.

**Anti-objetivos (sería un fracaso aunque funcione)**
- Que la pizarra base pase a depender de Proyectos: quien no tenga Proyectos instalado debe
  poder seguir usándola igual.
- Que el panel muestre datos de un proyecto que el usuario no puede ver en Proyectos.
- Que el cambio de flujo rompa el turno de edición que ya está en producción (etapa 2): perder
  trabajo, dos editores a la vez o un turno tomado para siempre.
- Que sea frágil ante cambios de Gadero en la pantalla de la pizarra.

## 3. Restricciones

- Odoo 20, OWL 3, Fabric.js 5.3.0. Producción: `crm_seguros20` en `crm-odoo`.
- Trabajo en rama dedicada. Nada se instala en producción, ni se reinicia el CRM, sin
  autorización explícita de JP.
- Pruebas solo en el entorno desechable `whiteboard_dev` (pod `wb-test`) con datos sintéticos.
- TDD, revisión de código y pruebas reales en navegador. Que el módulo instale no es éxito.
- Reutilizar lo existente: el modo solo lectura (`canEdit` / `_applyEditability`), el turno
  (`_ensureTurn`, `acquire_board_lock`), el formulario simplificado de Proyectos.
- Licencias: `odoo_whiteboard` y `odoo_whiteboard_share` son LGPL-3; el módulo nuevo también.
  Conservar atribuciones.
- Nada se publica (push, PR, comentarios) sin autorización de JP. El punto de extensión y el modo
  vista son candidatos a ofrecerse a Gadero aparte, como el resto de la migración.
- **Compatibilidad Community y Enterprise (incluido Odoo.sh)** — pedido de JP para todos los
  módulos: depender solo de módulos Community (`base`, `web`, `project`); nada que exista solo en
  Enterprise; sin dependencias de sistema ni librerías Python externas (Odoo.sh las instala solo
  vía `requirements.txt`); estructura de addons estándar, instalable desde la raíz del repo.
  El código del cliente web no debe asumir clases o plantillas del tema Enterprise (menú de
  inicio, barra de control). Pruebas automáticas y de navegador en Community (imagen
  `odoo:20.0`); en Enterprise no tenemos licencia local, así que se revisa por código y se pide
  a JP una prueba de humo en una base Enterprise/Odoo.sh si tiene acceso.
- Producción hoy: Proyectos instalado, 0 proyectos, etapas de proyecto **desactivadas**
  (`project.group_project_stages` sin usuarios).

## 4. Enfoques considerados

- **A. El núcleo ofrece un punto de extensión para paneles (elegido por JP).** La pantalla de la
  pizarra renderiza los componentes que otros módulos registren en una categoría de registro de
  Odoo. El módulo de proyectos registra su panel ahí. Es el tipo de extensión que Gadero dice
  querer en su núcleo y sirve para futuros paneles (CRM) sin volver a tocar la pizarra.
- **B. El módulo nuevo parcha la pantalla desde afuera.** No toca el núcleo para el panel, pero
  depende de la estructura interna de la plantilla; cualquier cambio de Gadero lo rompe sin
  aviso. Y como el modo vista ya obliga a tocar el núcleo, no ahorra casi nada. Descartado.
- **C. El panel dentro del núcleo.** Obliga a instalar Proyectos con la pizarra. Descartado.

## 5. Diseño

Tres partes, cada una en su módulo.

### 5.1 Núcleo `odoo_whiteboard`: modo vista y Editar/Terminar

**Estado nuevo:** `state.editing` (falso al abrir). Toda pizarra, al cargarse o al cambiar de
pizarra en el selector, queda con `editing = false`.

**`canEdit`** pasa a exigir además `state.editing`. Así se reutiliza todo lo que ya hace el modo
solo lectura: lienzo sin selección ni dibujo, `fieldset` de herramientas deshabilitados,
autoguardado cancelado. El desplazamiento y el zoom ya funcionan sin permiso de edición y deben
seguir funcionando en modo vista (incluido Espacio + arrastrar y la rueda).

**Botón "Editar"** (visible solo si el usuario tiene `can_write` y no hay acceso perdido):
- Pizarra no compartida (`uses_lock = false`): pasa a `editing = true` y activa el lápiz, como hoy.
- Pizarra compartida (`uses_lock = true`): pide el turno (`acquire_board_lock`) **antes** de
  entrar. Si se concede, `editing = true`. Si otro lo tiene, se queda en modo vista y se avisa
  "X está editando esta pizarra" (el aviso ámbar que ya existe). Esto cambia el comportamiento
  actual, donde el turno se toma con el primer trazo.

**Mientras se edita (compartida):** el turno se mantiene renovado mientras la pestaña esté en
modo edición y visible, aunque no se dibuje (hoy se pierde a los 30 s sin cambios). Para que
nadie bloquee la pizarra olvidando una pestaña abierta, tras **5 minutos sin cambios** la pestaña
guarda, sale a modo vista y suelta el turno, con un aviso. *(Decisión mía; ver §7.)*

La renovación sigue mientras se edita aunque la pestaña quede en segundo plano (el límite de
5 minutos protege igual). Si aun así el turno se pierde (red caída, equipo suspendido) y otro lo
toma, al volver se usa el camino de conflicto que ya existe: los cambios sin guardar quedan en
pantalla con las opciones "guardar como mi pizarra", exportar o descartar. No se pierde trabajo
en silencio.

**Botón "Terminar"** (visible en modo edición): guarda si hay cambios pendientes (mismo camino que
Ctrl+S), suelta el turno si es compartida y vuelve a modo vista. Si el guardado falla o hay
conflicto, **no** sale de la edición: se queda mostrando el error y las opciones de conflicto que
ya existen. Cambiar de pizarra o cerrar la pestaña con cambios sigue usando las protecciones
actuales.

**Lectores** (`can_write = false`): no ven "Editar". Conservan "Duplicar como mi pizarra".

**Ubicación de los botones:** en una barra pequeña sobre el lienzo, junto a los controles de
zoom, siempre visible. La barra lateral de herramientas hoy parte cerrada, así que no sirve para
lo que se debe ver al abrir.

**Punto de extensión (enfoque A):** categoría de registro `odoo_whiteboard.board_panels`. Cada
entrada es `{ Component, sequence }`. El núcleo renderiza, en una zona superpuesta al lienzo
(esquina superior, sin tapar los controles de zoom), cada componente registrado con estas props:
- `board`: `{ id, name, revision, permissions, extras }` de la pizarra abierta.
- `editing`: booleano.
- `reload()`: pide al núcleo releer la pizarra (por ejemplo, tras vincular un proyecto).

`extras` es un diccionario que el servidor arma en `_board_payload` mediante un nuevo método
`_board_payload_extras(board)` que en el núcleo devuelve `{}` y los módulos acompañantes extienden.
Sin módulos registrados la zona no se renderiza y la pizarra se ve como hoy.

### 5.2 `odoo_whiteboard_share`: turno al entrar y al salir

- Nuevo `release_board_lock(board_id)`: suelta el turno solo si lo tiene el usuario actual. Lo
  usa "Terminar" y la salida automática por inactividad. Hoy el turno se suelta solo por
  vencimiento (2 s tras guardar o 30 s sin renovar); eso se mantiene como red de seguridad si la
  pestaña se cierra o se cae la red.
- `acquire_board_lock` no cambia de contrato; cambia cuándo lo llama el núcleo.
- `save_my_board` deja de bajar el turno a 2 s tras cada guardado: con el nuevo flujo eso abriría
  una ventana para que otro entre mientras el primero sigue editando. Tras guardar, el turno queda
  con el plazo normal (30 s) y solo se suelta con `release_board_lock` o por vencimiento.
  `LOCK_GRACE_SECONDS` desaparece y se ajustan sus pruebas.
- El turno sigue siendo **por usuario**, como en la etapa 2: el mismo usuario con dos pestañas
  puede editar en ambas; la revisión del lienzo evita que una pise a la otra (muestra conflicto).
  Se documenta con una prueba; no se agrega un token por pestaña.
- Las pruebas de la etapa 2 (borde verde/ámbar, carrera por el turno, revocación con pestaña
  abierta) se rehacen sobre el nuevo flujo: el turno se pide al apretar "Editar".

### 5.3 Módulo nuevo `odoo_whiteboard_project`

**Dependencias:** `odoo_whiteboard`, `project`. No depende de `odoo_whiteboard_share`; funciona
con o sin él.

**Modelo:** `whiteboard.board.project_id` (Many2one a `project.project`, `ondelete="set null"`,
indexado). Una pizarra tiene como máximo un proyecto; un proyecto puede tener varias pizarras.
Si el proyecto se borra o archiva, el vínculo se borra o el panel muestra "Proyecto archivado"
respectivamente.

**Quién vincula, cambia o quita el proyecto:** quien puede gestionar la pizarra (`can_manage`,
es decir, el dueño). Mismo criterio que compartir. *(Decisión mía; ver §7.)* Se valida en el
servidor, no solo ocultando el botón.

**Datos del panel** (`_board_payload_extras` agrega `project`), leídos con los permisos del
usuario que mira, no con sudo:
- Sin proyecto: `project = false`.
- Con proyecto que el usuario puede leer:
  `{ id, name, user_name, stage_name | false, status, status_label }`.
  - `user_name`: Responsable del proyecto (`user_id`) o vacío.
  - `stage_name`: solo si el usuario está en `project.group_project_stages`; si no, `false` y el
    panel no muestra la fila de etapa.
  - `status`: `last_update_status` (on_track, at_risk, off_track, on_hold, to_define, done),
    mostrado como semáforo con la etiqueta de Odoo traducida.
- Con proyecto que el usuario no puede leer: `{ id: false, no_access: true }`. El panel dice
  "Proyecto sin acceso", sin nombre ni datos, y no navega.

**Panel** (registrado en `odoo_whiteboard.board_panels`): tarjeta compacta, visible en modo vista
y en modo edición.

```
┌─────────────────────────────┐
│ ◉ Proyecto                  │
│ Renovación flota 2027       │   ← clic: abre el proyecto
│ Responsable: Juan Pérez     │
│ Etapa: En curso             │   ← solo con etapas activadas
│ Estado: ● En riesgo         │
│                 [Cambiar ▾] │   ← solo para el dueño
└─────────────────────────────┘
```

Sin proyecto vinculado, el dueño ve un botón compacto "Vincular proyecto"; los demás no ven nada.

**Clic en el panel:** abre el proyecto en la app Proyectos (la acción estándar de Odoo para ese
proyecto, la misma que abrir el proyecto desde el kanban de Proyectos), dentro del mismo cliente
web, de modo que "Atrás" en las migas vuelve a la pizarra. *(Si se abre en la misma pestaña o en
una nueva: ver §7.)*

**Vincular / crear:** "Vincular proyecto" o "Cambiar" abre un selector (diálogo de búsqueda de
registros de Odoo sobre `project.project`, solo proyectos que el usuario puede ver) con:
- elegir un proyecto existente → se vincula;
- "Nuevo" → abre el formulario simplificado de Proyectos (`project.project_project_view_form_simplified`,
  el de la ventana "Crear proyecto", **sin** su pie, porque el botón de ese pie salta a las
  tareas). Al guardar, se vincula el proyecto creado y se vuelve a la pizarra. Solo aparece si el
  usuario tiene permiso de crear proyectos;
- "Quitar vínculo" si ya hay uno.

**Clic en el panel mientras se edita:** primero hace lo mismo que "Terminar" (guardar, soltar
el turno, volver a modo vista) y recién entonces navega. Si el guardado falla, no navega.
"Atrás" vuelve a la misma pizarra (la acción ya acepta `board_id`), en modo vista.

Tras vincular o quitar, el panel se refresca con `reload()`. Vincular no cuenta como edición del
dibujo: no pide el turno ni cambia la revisión del lienzo. Debe funcionar en modo vista.

**Tarea opcional (pedido de JP, 04-12-2026: "es ampliar un botón más"):** además del proyecto,
la pizarra puede vincularse a **una tarea de ese proyecto**.
- `whiteboard.board.task_id` (Many2one a `project.task`, `ondelete="set null"`, indexado). Solo se
  puede vincular una tarea cuya `project_id` sea el proyecto vinculado; cambiar o quitar el
  proyecto quita la tarea. Mismos permisos que el proyecto (solo el dueño).
- Datos (`extras["task"]`), con los permisos de quien mira: `false` sin tarea;
  `{ no_access: true }` si no la puede leer; si no
  `{ id, name, assignee_names, stage_name, date_deadline, other_project }`, donde
  `other_project` es verdadero si la tarea fue movida a otro proyecto (el panel lo avisa:
  "La tarea está en otro proyecto").
- El panel muestra la tarea bajo el proyecto (nombre, asignados, etapa = columna del tablero,
  fecha límite). Clic → abre la tarea (formulario estándar), con el mismo "Terminar antes de
  navegar".
- "Vincular tarea" (dueño, solo con proyecto vinculado): selector de tareas del proyecto, con
  "Nuevo" que abre la ventana rápida de tareas de Odoo (`project.quick_create_task_form`) con
  el proyecto ya puesto; al guardar queda vinculada. "Quitar tarea" la desvincula.
- **"Por hacer" también (pedido de JP, mismo día: "y to do también"):** en Odoo un "Por hacer"
  es una `project.task` **sin proyecto**, privada de sus asignados. Por eso `task_id` acepta
  también una tarea sin proyecto, y en ese caso **no exige** proyecto vinculado (la pizarra puede
  tener solo un "Por hacer", solo un proyecto, o proyecto + tarea de ese proyecto). Cambiar o
  quitar el proyecto solo limpia la tarea si esta pertenece a un proyecto.
- El panel muestra el "Por hacer" con el rótulo "Por hacer" en vez de "Tarea". Como los "Por
  hacer" son privados, los demás miembros de la pizarra normalmente verán "Sin acceso"; es lo
  esperado.
- "Vincular por hacer" (dueño): selector de sus "Por hacer" (`project_id = False`, asignados al
  usuario) con "Nuevo". Si `project_todo` está instalado se usa su ventana rápida
  (`project_todo.project_task_view_todo_quick_create_form`); si no, la de tareas sin proyecto.
  El módulo **no depende** de `project_todo` (sigue dependiendo solo de `project`, Community).
- **Aviso al vincular un "Por hacer"** (pedido de JP): antes de vincularlo se muestra una
  confirmación: "Este Por hacer es personal. Si compartes esta pizarra, podrías compartir
  información personal. ¿Vincularlo igual?" (en inglés con traducción). Los permisos de Odoo se
  mantienen: quien no puede leer el "Por hacer" sigue viendo "Sin acceso".
- Una pizarra, como máximo una tarea o "Por hacer".

**Lista de pizarras en el backend:** columna y filtro "Proyecto" en la vista de lista de
pizarras, y agrupar por proyecto.

### 5.4 Ícono de la app al estilo Odoo 20

Odoo 20 dibuja sus íconos como SVG planos de 50×50, sin fondo, con figuras geométricas en su
paleta (por ejemplo `#985184`, `#1AD3BB`, `#005E7A`, `#FBB945`, `#FC868B`). Hoy el menú raíz
"Whiteboard" no tiene `web_icon`, así que el menú de inicio muestra el ícono genérico.

- Nuevo `static/description/icon_odoo20.svg` (pizarra morada sobre atril, trazo coral, plumón
  turquesa con punta amarilla; dibujo original, solo sigue el estilo) y su PNG
  `icon_odoo20.png` (256×256) generado del SVG.
- El menú raíz usa `web_icon="odoo_whiteboard,static/description/icon_odoo20.png"`. Funciona
  igual en el menú de inicio de Community y de Enterprise.
- El `icon.png` original de Gadero (el que muestra la lista de Apps) **no se toca**: es su marca.
  El ícono nuevo se le ofrece aparte. *(Decisión mía; ver §7.)*
- Los módulos `share` y `project` no tienen menú propio; heredan el ícono en Apps del núcleo
  (se les agrega el mismo `icon.png` para que no aparezcan sin ícono en la lista de Apps).

## 6. Pruebas (resumen; el detalle va en el plan)

- **Python:** permisos del vínculo (dueño sí, editor y lector no); `extras` sin proyecto, con
  proyecto visible, sin acceso, archivado, con y sin etapas activadas; `release_board_lock` solo
  suelta el turno propio; el núcleo sin el módulo de proyectos devuelve `extras = {}`.
- **Tests existentes:** los 136 de la etapa 2 siguen verdes (ajustando los que asumían edición
  al abrir).
- **Navegador (base desechable, usuarios sintéticos):** abrir = modo vista con zoom y
  desplazamiento; Editar/Terminar en pizarra propia; en compartida, dos usuarios: el segundo no
  puede entrar a editar mientras el primero edita, y sí cuando el primero aprieta Terminar;
  salida por inactividad; panel con los cuatro campos; clic → proyecto y Atrás → pizarra; crear
  proyecto desde la pizarra; usuario sin acceso ve "Proyecto sin acceso".

## 7. Decisiones que tomé yo (JP puede cambiarlas)

1. Solo el dueño vincula o cambia el proyecto.
2. Salida automática del modo edición tras 5 minutos sin cambios, para no bloquear el turno.
3. El panel va superpuesto al lienzo, no en la barra lateral, porque la barra parte cerrada.
4. Sin pestaña de pizarras en la ficha del proyecto (no-objetivo).
5. El ícono nuevo va solo en el menú de inicio; el `icon.png` de Gadero se mantiene.
6. Clic en el panel durante la edición = Terminar y luego navegar.
7. El turno ya no baja a 2 s al guardar; sigue siendo por usuario, no por pestaña.
8. La especificación queda en esta rama; se quita antes de cualquier PR a Gadero.

## 8. Lo que queda al constructor

- Nombres internos, estilos y textos exactos (en inglés con traducción es_419 como el resto).
- La forma concreta del selector de proyectos (componente estándar de Odoo 20 que corresponda).
- Cómo se versionan los módulos (subir `version` del núcleo y de `share`).
- Si conviene un hook de "antes de salir de edición" en el núcleo para que otros módulos lo usen.
