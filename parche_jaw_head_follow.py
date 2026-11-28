"""
Hace que los joints del jaw sigan a la cabeza. Sin rebuild.

    import parche_jaw_head_follow
    parche_jaw_head_follow.run(aplicar=False)   # mira, no toca nada
    parche_jaw_head_follow.run()                # aplica

EL PROBLEMA

Los *Local_TRN leen una matriz LOCAL del control: solo el delta, para aislar
lo que hace el control de lo que hace el resto del rig. Esta bien que sea asi,
pero entonces nadie les da la cabeza. Y los joints del jaw van
parentConstraint a esos TRN, y un parentConstraint IGNORA al padre, asi que da
igual de que grupo cuelguen.

Resultado medido con diagnostico_jaw_head:

    controles     10.000   si
    *Local_OFF     0.000   NO
    *Local_TRN     0.000   NO
    joints jaw     0.000   NO

EL ARREGLO

Un parentConstraint de cada *Local_OFF al head_CTRL. El OFF pone la base (la
cabeza) y el TRN el delta encima, que es como funciona un setup local bien
montado. Al head_CTRL y no al head_JNT: es lo mismo que sigue
C_<rig>_faceControls_GRP, asi que el control y la base del joint usan la misma
referencia y no se separan nunca.

CUANDO NO APLICARLO TAL CUAL

Si existen los jawCorner_JNT, esas comisuras skinean las JawPinchLine, que
sacan su forma de las curvas de la boca, y esas YA llevan la cabeza. Haciendo
que los joints del jaw la sigan, las comisuras la aplicarian dos veces. El
script lo detecta y te avisa antes de tocar nada.
"""

import maya.cmds as cmds


RIG_NAME = "Character"


def _existe(nombre):
    return bool(nombre) and cmds.objExists(nombre)


def nodos(rig_name=RIG_NAME):
    centro = f"C_{rig_name}"

    return {
        "head": f"{rig_name}_head_CTRL",
        "offs": [f"{centro}_jawUpperLocal_OFF", f"{centro}_jawLowerLocal_OFF"],
        "trns": [f"{centro}_jawUpperLocal_TRN", f"{centro}_jawLowerLocal_TRN"],
        "joints": [f"{centro}_jawUpper_JNT", f"{centro}_jawLower_JNT"],
        "comisuras": [f"L_{rig_name}_jawCorner_JNT",
                      f"R_{rig_name}_jawCorner_JNT"],
    }


def run(rig_name=RIG_NAME, aplicar=True):
    datos = nodos(rig_name)
    head = datos["head"]

    print("=" * 66)
    if not _existe(head):
        cmds.warning(f"[Parche] No existe {head}.")
        return False
    print(f"  cabeza: {head}")

    # Aviso del camino de la boca
    comisuras = [nodo for nodo in datos["comisuras"] if _existe(nodo)]
    if comisuras:
        print()
        cmds.warning(
            f"[Parche] Existen {', '.join(comisuras)}. Esas comisuras skinean "
            f"las JawPinchLine, que sacan su forma de las curvas de la boca y "
            f"esas YA llevan la cabeza. Con este parche la aplicarian DOS "
            f"veces. Revisa la boca despues, o dime y lo montamos de otra "
            f"forma.")

    # Estado
    pendiente = []
    print("\n  OFF                                 constraint")
    for off in datos["offs"]:
        if not _existe(off):
            print(f"  {off:35s} NO EXISTE")
            continue

        existentes = cmds.listRelatives(off, children=True,
                                        type="parentConstraint") or []
        if existentes:
            targets = cmds.parentConstraint(existentes[0], q=True,
                                            targetList=True) or []
            print(f"  {off:35s} {existentes[0]} -> {', '.join(targets)}")
        else:
            print(f"  {off:35s} (ninguno)   <-- por enganchar")
            pendiente.append(off)

    print("=" * 66)

    if not pendiente:
        print("[Parche] Los dos OFF ya tienen constraint. Nada que hacer.")
        return False

    if not aplicar:
        print(f"[Parche] aplicar=False. Quedan {len(pendiente)} por enganchar.")
        return False

    print("\n=== CAMBIOS ===")
    for off in pendiente:
        # mo=True: el OFF esta en la posicion del _GRP del control, no en la
        # de la cabeza. Sin offset se iria al pivote del craneo.
        constraint = cmds.parentConstraint(head, off, mo=True)[0]
        print(f"  {off} -> {head}   ({constraint})")

    print(f"\n[Parche] {len(pendiente)} constraints.")
    print("[Parche] Comprueba con diagnostico_jaw_head.run(): los joints del "
          "jaw tienen que pasar de NO a si, y ningun grupo debe decir DOBLE.")

    return True


def deshacer(rig_name=RIG_NAME):
    """Quita los constraints que pone este script."""
    datos = nodos(rig_name)
    borrados = 0

    for off in datos["offs"]:
        if not _existe(off):
            continue
        for constraint in (cmds.listRelatives(off, children=True,
                                              type="parentConstraint") or []):
            targets = cmds.parentConstraint(constraint, q=True,
                                            targetList=True) or []
            if datos["head"] in targets:
                cmds.delete(constraint)
                print(f"  borrado {constraint}")
                borrados += 1

    print(f"[Parche] {borrados} constraints borrados.")

    return borrados


if __name__ == "__main__":
    run(aplicar=False)
