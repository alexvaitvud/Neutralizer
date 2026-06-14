# ~/.hiero/Python/StartupUI/register_neutralizer.py
import hiero.ui

try:
    from PySide6 import QtWidgets
except ImportError:
    from PySide2 import QtWidgets

GIZMO_NAME = "Neutralizer"
ACTION_NAME = f"foundry.timeline.effect.{GIZMO_NAME}"

action = QtWidgets.QAction(GIZMO_NAME, None)
action.setObjectName(ACTION_NAME)
action.setToolTip(f"Apply {GIZMO_NAME} soft effect")
action.setData(GIZMO_NAME)

hiero.ui.registerAction(action)
print(f"[Neutralizer] Registered menu item: {GIZMO_NAME}")