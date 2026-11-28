"""
Que partes del jaw siguen a la cabeza y cuales no.

    import diagnostico_jaw_head
    diagnostico_jaw_head.run()

Mueve el head_CTRL una cantidad conocida, apunta cuanto se ha movido cada
nodo del jaw, y lo deja como estaba. No modifica el rig: solo lee.

POR QUE HACE FALTA MEDIRLO

En el jaw conviven dos caminos que ya reciben la cabeza por su cuenta:

  - los CONTROLES cuelgan de C_<rig>_faceControls_GRP, que tiene un
    parentConstraint al head_CTRL;
  - los labios salen de las curvas de la boca, que siguen a la cabeza por el
    sistema de la boca.

Y un tercero que NO la recibe: los *Local_TRN leen una matriz LOCAL del
control (antes ctrl.matrix, ahora el delta GRP->CTRL; las dos son locales a
proposito, para aislar el movimiento del control). Los joints del jaw van
parentConstraint a esos TRN, y un parentConstraint IGNORA al padre.

Asi que antes de colgar nada de la cabeza hay que saber quien se mueve ya,
o se acaba aplicando la cabeza dos veces.
"""

import maya.cmds as cmds


RIG_NAME = "Character"

#: Cuanto se mueve el head para medir. En Y, que es inconfundible.
DESPLAZAMIENTO = 10.0

SUFIJOS_CONTROL = ("_CTRL", "_CTL")


def _existe(nombre):
    return bool(nombre) and cmds.objExists(nombre)


def _control(rig_name, base):
    for sufijo in SUFIJOS_CONTROL:
        nombre = f"C_{rig_name}_{base}{sufijo}"
        if cmds.objExists(nombre):
            return nombre
    return None


def _nodos_a_medir(rig_name):
    """[(grupo, nombre_legible, nodo)] de todo lo que interesa."""
    centro = f"C_{rig_name}"
    lista = []

    def anadir(grupo, nodo, etiqueta=None):
        if _existe(nodo):
            lista.append((grupo, etiqueta or nodo, nodo))

    # Lo que SI deberia seguir a la cabeza
    anadir("referencia", f"{rig_name}_head_JNT")
    anadir("referencia", f"{centro}_faceControls_GRP")

    # Controles del jaw
    for base in ("jawUpper", "jawLower"):
        anadir("controles", _control(rig_name, base))

    # El setup local
    for base in ("jawUpper", "jawLower"):
        anadir("setup local", f"{centro}_{base}Local_OFF")
        anadir("setup local", f"{centro}_{base}Local_TRN")

    # Los joints del jaw
    anadir("joints jaw", f"{centro}_jawUpper_JNT")
    anadir("joints jaw", f"{centro}_jawLower_JNT")
    for lado in ("L", "R"):
        anadir("joints jaw", f"{lado}_{rig_name}_jawCorner_JNT")

    # Las curvas y los joints que deforman
    for etiqueta in ("Upper", "Lower"):
        anadir("curvas", f"{centro}_lip{etiqueta}JawPinchLine_CRV")

    for etiqueta in ("Upper", "Lower"):
        for indice in (0, 3, 6):
            lado = "L" if indice < 3 else ("C" if indice == 3 else "R")
            anadir("joints de bind",
                   f"{lado}_{rig_name}_lip{etiqueta}Bind{indice:02d}_JNT")

    # Lo que publica la boca
    anadir("boca", f"{centro}_lipProjected_LOC")

    return lista


def _posicion(nodo):
    return cmds.xform(nodo, q=True, ws=True, t=True)


def run(rig_name=RIG_NAME, desplazamiento=DESPLAZAMIENTO):
    head = f"{rig_name}_head_CTRL"

    if not _existe(head):
        cmds.warning(f"[Diag] No existe {head}.")
        return None

    plug = f"{head}.translateY"
    if cmds.getAttr(plug, lock=True) or cmds.connectionInfo(plug,
                                                            isDestination=True):
        cmds.warning(f"[Diag] {plug} esta bloqueado o conectado.")
        return None

    lista = _nodos_a_medir(rig_name)
    if not lista:
        cmds.warning("[Diag] No encuentro ningun nodo del jaw.")
        return None

    original = cmds.getAttr(plug)

    try:
        antes = {nodo: _posicion(nodo) for _g, _e, nodo in lista}

        cmds.setAttr(plug, original + desplazamiento)
        cmds.dgdirty(allPlugs=True)
        cmds.refresh(force=True)

        despues = {nodo: _posicion(nodo) for _g, _e, nodo in lista}
    finally:
        cmds.setAttr(plug, original)
        cmds.dgdirty(allPlugs=True)
        cmds.refresh(force=True)

    # ------------------------------------------------------------------
    print("=" * 72)
    print(f"{head}.translateY  +{desplazamiento}")
    print("=" * 72)
    print(f"{'':44s}  recorrido   sigue?")

    resultado = {}
    grupo_actual = None

    for grupo, etiqueta, nodo in lista:
        if grupo != grupo_actual:
            print(f"\n--- {grupo} ---")
            grupo_actual = grupo

        delta = [b - a for a, b in zip(antes[nodo], despues[nodo])]
        recorrido = max(abs(valor) for valor in delta)

        if recorrido > desplazamiento * 1.5:
            veredicto = "DOBLE"
        elif recorrido > desplazamiento * 0.5:
            veredicto = "si"
        elif recorrido > 0.001:
            veredicto = "parcial"
        else:
            veredicto = "NO"

        resultado[nodo] = (recorrido, veredicto)
        print(f"  {etiqueta:42s}  {recorrido:8.3f}   {veredicto}")

    # ------------------------------------------------------------------
    print("\n" + "=" * 72)
    print("COMO LEERLO")
    print("=" * 72)
    print(f"  si      -> se mueve con la cabeza (cerca de {desplazamiento})")
    print(f"  DOBLE   -> se mueve de mas: la cabeza le llega por dos caminos")
    print( "  NO      -> se queda quieto")
    print()
    print("  Lo que importa es la COHERENCIA entre grupos. Si los joints del")
    print("  jaw dicen NO y los de bind dicen si, la malla se parte: unos")
    print("  deforman siguiendo la cabeza y otros no.")

    quietos = [etiqueta for grupo, etiqueta, nodo in lista
               if resultado[nodo][1] == "NO"]
    dobles = [etiqueta for grupo, etiqueta, nodo in lista
              if resultado[nodo][1] == "DOBLE"]

    if dobles:
        print(f"\n  OJO, se mueven el doble: {', '.join(dobles)}")
    if quietos:
        print(f"\n  Quietos: {', '.join(quietos)}")

    return resultado


if __name__ == "__main__":
    run()
