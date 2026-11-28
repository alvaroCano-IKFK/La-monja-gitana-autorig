# -*- coding: utf-8 -*-
"""
debug_evaluation.py
===================

Para encontrar por que la escena se congela en Parallel al seleccionar un
control (Maya 2026) y en DG no.

Dos causas posibles, y una funcion para cada una:

  1. find_cycles()
     Un ciclo que DG tolera pero el Evaluation Manager no. Construye el grafo
     de Parallel y pregunta, nodo a nodo, si esta dentro de un "cycle
     cluster". No selecciona nada, asi que no deberia congelarse.

  2. disable_evaluator(name) / restore_evaluators()
     Un evaluador de Maya (GPU override, invisibilidad, caché...) que se
     atasca con algo del rig. Se apagan de uno en uno y se prueba a
     seleccionar un control.

GUARDA LA ESCENA ANTES. Si se congela, hay que cerrar Maya.

    import debug_evaluation as dbg
    dbg.find_cycles()
    dbg.list_evaluators()
    dbg.disable_evaluator("deformer")   # y prueba a seleccionar un control
    dbg.restore_evaluators()
"""

import maya.cmds as cmds

#: Por orden de sospecha con lo que tienen las bendies: skinCluster sobre
#: curvas (deformer = GPU override), curvas y grupos ocultos (invisibility),
#: joints con inheritsTransform a 0 (transformFlattening), cached playback.
SUSPECTS = ("deformer", "invisibility", "transformFlattening", "cache",
            "pruneRoots", "curveManager", "ikSystem")

_disabled = []


def find_cycles(mode="parallel"):
    """
    Lista los ciclos que ve el Evaluation Manager. Cada ciclo sale una vez,
    con todos sus nodos.
    """
    previous = cmds.evaluationManager(q=True, mode=True)[0]
    cmds.evaluationManager(mode=mode)
    cmds.evaluationManager(invalidate=True)
    cmds.currentTime(cmds.currentTime(q=True))   # fuerza a reconstruir el grafo

    seen = set()
    clusters = []
    for node in cmds.ls(dag=True) + (cmds.ls(type=("motionPath", "skinCluster",
                                                   "constraint", "multiplyDivide",
                                                   "floatMath", "remapValue")) or []):
        if node in seen:
            continue
        try:
            cluster = cmds.evaluationManager(cycleCluster=node) or []
        except RuntimeError:
            continue
        if len(cluster) > 1:
            seen.update(cluster)
            clusters.append(sorted(cluster))

    cmds.evaluationManager(mode=previous)

    if not clusters:
        print("[debug] Ningun ciclo en el grafo de Parallel.")
        return []

    print(f"[debug] {len(clusters)} ciclo(s):")
    for i, cluster in enumerate(clusters, 1):
        print(f"\n  Ciclo {i} ({len(cluster)} nodos):")
        for node in cluster:
            print(f"    {node}  [{cmds.nodeType(node)}]")
    return clusters


def list_evaluators():
    for name in cmds.evaluator(q=True) or []:
        state = cmds.evaluator(q=True, name=name, enable=True)
        mark = "  <- sospechoso" if name in SUSPECTS else ""
        print(f"  {name:<24} {'ON ' if state else 'off'}{mark}")


def disable_evaluator(name):
    """Apaga un evaluador. Despues prueba a seleccionar un control."""
    if not cmds.evaluator(q=True, name=name, enable=True):
        print(f"[debug] '{name}' ya estaba apagado.")
        return
    cmds.evaluator(name=name, enable=False)
    _disabled.append(name)
    cmds.evaluationManager(invalidate=True)
    print(f"[debug] '{name}' apagado. Selecciona un control y mira si se congela.")


def restore_evaluators():
    while _disabled:
        name = _disabled.pop()
        cmds.evaluator(name=name, enable=True)
        print(f"[debug] '{name}' encendido otra vez.")
    cmds.evaluationManager(invalidate=True)
