import maya.cmds as cmds
import math
import controlsLibrary 
import guides_module
from groups_module import ControlsGroups
import rigRoot_module
import nodeCreator_module
import hip_module
from nodeCreator_module import NodeCreator
import curvature_module
import twist_module
import chest_module


class LegModule(object):
    """Módulo para construir las piernas, con setup IK/FK y switch."""

    def __init__(self,
                 clavicule_start_guide="L_clavicule_start",
                 clavicule_guide="clavicule", 
                 thigh_guide="hip", 
                 knee_guide="knee", 
                 ankle_guide="ankle",
                 ball_guide ="ball", 
                 tip_guide = "toe_tip",
                 heel_guide = "heel",  
                 rig_name="Character",
                 side = "L",
                 hip_instance= None,
                 root_instance= None,
                 clavicule_parent="Character_chestFix_CTL",
                 hoof=False,
                 bank_in_guide=None,
                 bank_out_guide=None,
                 scapula=False,
                 pv_mult=1.0,
                 scapula_surface=None,
                 scapula_slide_channels="full",
                 scapula_rotation="surface",
                 scapula_aim_vector=(1, 0, 0),
                 scapula_up_vector=(0, 1, 0),
                 shoulder_joint=True,
                 auto_scapula_driver=None,
                 auto_scapula_driver_attr="translateY",
                 auto_scapula_axis="X",
                 shoulder_joint=True,
                 scapula_slide_channels="full",
                 scapula_rotation="surface",
                 scapula_aim_vector=(1, 0, 0),
                 scapula_up_vector=(0, 1, 0),
                 clavicle=True,
                 three_bone=False,
                 hock_guide=None,
                 pastern_joints=3,
                 pv_line=True):
        
        self.clavicule_start_guide = clavicule_start_guide
        self.clavicule_guide = clavicule_guide             
        self.thigh_guide = thigh_guide
        self.knee_guide = knee_guide
        self.ankle_guide = ankle_guide
        self.ball_guide = ball_guide
        self.tip_guide = tip_guide
        self.heel_guide = heel_guide
        
        self.side = side
        self.prefix = f"{self.side}_{rig_name}"         
        
        #PATA DE 3 SEGMENTS (pota del darrere del quadrupede). Amb three_bone=True:
        #  thigh = maluc, knee = babilla, hock = garro, ankle = menudillo
        #  IK amb ikSpringSolver de maluc a menudillo
        #SENSE CLAVICULA (clavicle=False): no hi ha controls de clavicula;
        #  el legRoot_CTRL penja directament de clavicule_parent (la pelvis)
        self.clavicle = clavicle
        self.three_bone = three_bone
        self.hock_guide = hock_guide
        if self.three_bone and not hock_guide:
            cmds.error(f"[{self.prefix}] three_bone=True necessita hock_guide")
        if scapula and not clavicle:
            cmds.error(f"[{self.prefix}] scapula=True necessita clavicle=True")

        #Noms de la cadena principal (sense heel, que no es joint de la cadena)
        if self.three_bone:
            self.names = ["thigh", "knee", "hock", "ankle", "ball", "toe_tip"]
        else:
            self.names = ["thigh", "knee", "ankle", "ball", "toe_tip"]
        self.i_ankle = self.names.index("ankle")
        self.i_ball = self.names.index("ball")
        self.i_tip = self.names.index("toe_tip")
        self.rig_name = rig_name
        self.styles = {"mainIk": "squareControl",
                              "mainFk": "circleControl",
                              "footBall": "footBallControl",
                              "footTip": "footTipControl",
                              "footHeel": "footHeelControl",
                              "footBankIn": "footBankInControl",
                              "footBankOut": "footBankOutControl",
                              "footRoot": "rootControl",
                              "switch": "switchControl",
                              "poleVector": "legPoleVectorControl",
                              "clavicule":  "claviculeControl"}
        
        self.group_maker = ControlsGroups()
        self.leg_grp = None
        
        self.root_instance = root_instance 
        self.hip_instance = hip_instance

        #Control al que es constreny la clavicula: el chest per a les cames de
        #davant, el hip per a les pates del darrere del quadrupede
        self.clavicule_parent = clavicule_parent

        #CASC (quadrupede). Amb hoof=True:
        #  ankle = menudillo, ball = corona, toe_tip = lumbre, heel = talons
        #  els pivots de bank van a les guies bank_in/bank_out (sense offsets fixos)
        #  s afegeix hoofCurl i els atributs FetlockBend, HoofCurl, Bank i HoofTwist
        self.hoof = hoof
        self.bank_in_guide = bank_in_guide
        self.bank_out_guide = bank_out_guide
        if self.hoof and not (bank_in_guide and bank_out_guide):
            cmds.error(f"[{self.prefix}] hoof=True necessita bank_in_guide i bank_out_guide")

        #ESCAPULA (pota de davant del quadrupede). Amb scapula=True:
        #  L_clavicule es l arrel; clavicule_start (escapula) i hip en pengen
        #  clavicule_CTRL (general)
        #   |- claviculeScapula_CTRL  pivot a la clavicula, orientat a clavicule_start
        #   |                         -> parentConstraint al bind de clavicule_start
        #   |- claviculeHip_CTRL      pivot a la clavicula, orientat al hip
        #                             -> legRoot_CTRL emparentat a sota + arrel del FK
        self.scapula = scapula
        #Distancia del pole vector: proporcional a la llargada de la cama.
        #Puja el valor per allunyar-lo mes del genoll.
        self.pv_mult = pv_mult
        #Superficie del torax sobre la qual LLISCA l escapula.
        #Si es None, l escapula nomes segueix el seu control.
        self.scapula_surface = scapula_surface

        #LLISCAMENT DE L ESCAPULA (veure build_scapula_slide).
        #
        #  scapula_slide_channels
        #     "full"       el locator escriu posicio I rotacio al grup del
        #                  control de l escapula
        #     "translate"  nomes la posicio; la rotacio la deixa com estigui
        #
        #  scapula_rotation
        #     "surface"    la rotacio surt de la propia superficie del torax
        #                  (la que treu el proximityPin). Es la de per
        #                  defecte: l escapula s inclina com les costelles.
        #     "aim"        la rotacio surt d un aimConstraint. Cal passar
        #                  aim_target i up_object a build_scapula_slide.
        #
        #Els dos vectors nomes s usen amb scapula_rotation="aim".
        self.scapula_slide_channels = scapula_slide_channels
        self.scapula_rotation = scapula_rotation
        self.scapula_aim_vector = tuple(scapula_aim_vector)
        self.scapula_up_vector = tuple(scapula_up_vector)

        #JOINT DE L ESPATLLA: un bind joint mes sota la clavicula, al pivot
        #del hip i orientat com ell. No entra a la cadena ik/fk; serveix per
        #pintar els pesos de l espatlla, que amb el joint del hip sol queda
        #massa dur. Veure la nota al build.
        self.shoulder_joint = shoulder_joint
        self.shoulder_bind_jnt = None

        #Els que crea el lliscament
        self.scapula_locator = None
        self.scapula_pin = None

        #AUTO ESCAPULA: control del pit (o el que sigui) que fa que la
        #clavicula vagi una mica endavant. Si es None, no es crea.
        #  driver_attr: el canal que ho dispara. Per defecte translateY: quan
        #               el pit PUJA, l escapula va endavant. El clamp es queda
        #               la part positiva, aixi que baixar no fa res.
        #  axis:        l eix de rotacio del SDK de la clavicula
        self.auto_scapula_driver = auto_scapula_driver
        self.auto_scapula_driver_attr = auto_scapula_driver_attr
        self.auto_scapula_axis = auto_scapula_axis.upper()

        #Eixos de l aimConstraint de l escapula. Amb maintainOffset la pose
        #de repos es respecta igual, pero aquests dos decideixen SOBRE QUIN
        #EIX gira quan el locator es mou. Si l escapula gira per on no toca,
        #es aqui: als joints del cavall la X no apunta a l os seguent.
        #JOINT DE LA PUNTA DE L ESPATLLA.
        #
        #Amb escapula hi ha DOS controls germans penjant del clavicule_CTRL,
        #pero nomes un te joint: el claviculeScapula_CTRL mou la paleta i el
        #claviculeHip_CTRL nomes fa de pare del legRoot, o sea que dirigeix la
        #pota i NO deforma res.
        #
        #Consequencia al pintar: la carn de la punta de l espatlla -- on la
        #paleta es troba amb l humer -- nomes es pot repartir entre
        #claviculeStart i thigh. I el thigh se n du la rotacio sencera de
        #l humer amb l IK, aixi que aquella zona o se'n va del tot amb la
        #pota o del tot amb la paleta. Es la mateixa trampa que a la gropa:
        #estas obligat a barrejar la parella equivocada.
        #
        #Aquest joint penja del clavicule_bind_JNT, germa del de la paleta, i
        #el mou el claviculeHip_CTRL. Com que el seu control viu a la capa de
        #la clavicula i no a la pota, NO s endu el balanceig de l humer: la
        #cadena de pesos passa a ser paleta -> espatlla -> humer, amb salts
        #petits entre veins.
        self.shoulder_joint = shoulder_joint

        #QUE CANALS DE L ESCAPULA MANA EL LOCATOR.
        #
        #  "position" nomes la posicio (pointConstraint). La rotacio segueix
        #             arribant per JERARQUIA des del clavicule_CTRL, que es
        #             el que fa que l AUTO ESCAPULA continui funcionant.
        #
        #  "full"     posicio i rotacio (parentConstraint). La rotacio surt
        #             de la superficie, pero MATA l auto escapula: un
        #             parentConstraint substitueix la jerarquia en lloc de
        #             sumar-s hi, aixi que la rotacio que la auto escapula
        #             posa al _SDK de la clavicula ja no arriba aqui. I
        #             tampoc la reprodueix el pin: l auto escapula es una
        #             rotacio PURA sobre el pivot de la clavicula, que no la
        #             desplaca, i el pin projecta una POSICIO.
        #
        #Amb "position" el gest que es veu al video surt igual: l auto
        #escapula ja fa girar la paleta quan el pit puja, i el locator hi
        #afegeix el lliscament per les costelles.
        self.scapula_slide_channels = scapula_slide_channels

        #D ON SURT LA ROTACIO DE L ESCAPULA.
        #
        #  "surface" El marc de la NURBS, tal qual el torna el proximityPin:
        #            tangent i normal del punt. Aixo JA es "seguir la
        #            curvatura", i es continu, aixi que no pot fer flip per
        #            ambiguitat. Es el de per defecte.
        #
        #  "aim"     Un aimConstraint, com deia el profe. Mes control sobre
        #            cap a on mira, pero si l aim i l up s acosten a
        #            paral.lels el roll es indefinit i pega un volantazo.
        self.scapula_rotation = scapula_rotation
        self.scapula_aim_vector = tuple(scapula_aim_vector)
        self.scapula_up_vector = tuple(scapula_up_vector)

        #CUARTILLA: joints intermedis entre el menudillo (ankle) i la corona
        #(ball). Cada un es constreny als dos extrems amb un pes diferent, de
        #manera que al rodar el casc la cuartilla baixa en ARC i no en bloc.
        #0 = no se n crea cap.
        self.pastern_joints = pastern_joints

        #LINIA DEL POLE VECTOR: la ratlla visual que va del control del pole
        #vector al genoll, per veure cap on apunta. Veure build_pv_line.
        self.pv_line = pv_line
        self.pv_line_curve = None

        self.bind_chain = []
        self.ik_chain = []
        self.fk_chain = []
        self.pastern_chain = []
        #Plug amb el doblec total del menudillo (roll + FetlockBend). El
        #guarda build_hoof_attrs i el fa servir la cuartilla per saber cap a
        #on va el moviment.
        self.fetlock_bend_plug = None
        self.leg_joints_grp = None

    def create_offset_group(self, ctrl, target_proc, orient=False, world_space=True):
        """Crea un grupo de offset para el control, alineado con el target_proc."""
        return self.group_maker.create_rig_hierarchy(
            ctrl, 
            target_proc, 
            match_rotation=orient, 
            world_space=world_space
    )
    
    def define_poleVector(self, start, mid, end, distance=None, mult=1.0):
        """
        Calcula la posicio del pole vector a partir dels joints.

        Si no es dona distancia, es proporcional a la llargada de la cadena
        (la suma dels segments de start fins a end), aixi que si les guies es
        fan mes grans el pole vector s allunya igual i no se t enganxa al
        genoll. mult el separa encara mes.
        """
        sh_p = cmds.xform(start, q=True, ws=True, t=True)
        el_p = cmds.xform(mid, q=True, ws=True, t=True)
        wr_p = cmds.xform(end, q=True, ws=True, t=True)

        # --- distancia proporcional a la cadena ---
        if distance is None:
            chain = self.ik_chain[:self.i_ankle + 1] if self.ik_chain else [start, mid, end]
            total = 0.0
            for a, b in zip(chain[:-1], chain[1:]):
                pa = cmds.xform(a, q=True, ws=True, t=True)
                pb = cmds.xform(b, q=True, ws=True, t=True)
                total += math.sqrt(sum((pb[i] - pa[i]) ** 2 for i in range(3)))
            distance = total * 0.5 * mult
        # ------------------------------------------

        sw = [wr_p[i] - sh_p[i] for i in range(3)]
        se = [el_p[i] - sh_p[i] for i in range(3)]

        dot = sum(se[i] * sw[i] for i in range(3))
        mag_sq = sum(sw[i] * sw[i] for i in range(3))
        
        if mag_sq < 0.0001: return el_p
        
        proj = [(dot / mag_sq) * sw[i] for i in range(3)]
        perp = [se[i] - proj[i] for i in range(3)]
        
        length = math.sqrt(sum(v * v for v in perp))
        if length < 0.0001:
            perp = [0, 0, 1] 
        else:
            perp = [v / length for v in perp]

        return [el_p[i] + perp[i] * distance for i in range(3)]
    

    def load_spring_plugin(self):
        """
        Assegura que el plugin ikSpringSolver esta carregat i que existeix el
        node solver a l escena.

        ikHandle(sol=...) no crea el solver: busca un node amb aquest nom.
        Els solvers de serie (ikRPsolver, ikSCsolver) ja hi son a cada escena,
        pero el spring s ha de crear a ma un cop carregat el plugin.
        """
        if not cmds.pluginInfo("ikSpringSolver", q=True, loaded=True):
            try:
                cmds.loadPlugin("ikSpringSolver", quiet=True)
            except RuntimeError:
                cmds.error("No s ha pogut carregar el plugin ikSpringSolver")

        if not cmds.ls(type="ikSpringSolver"):
            cmds.createNode("ikSpringSolver", n="ikSpringSolver")

        # Nom real del solver (per si Maya l ha renombrat)
        return cmds.ls(type="ikSpringSolver")[0]

    def build_spring_attrs(self, ik_ctrl, ik_h):
        """
        SpringBias al legIk_CTRL: reparteix la flexio entre babilla i garro.
        0 = doblega mes a dalt (babilla), 1 = doblega mes a baix (garro).
        Es connecta a la rampa springAngleBias del handle.
        """
        if not cmds.attributeQuery("springAngleBias", node=ik_h, exists=True):
            cmds.warning(f"[{self.prefix}] {ik_h} no te springAngleBias; SpringBias no connectat.")
            return

        cmds.addAttr(ik_ctrl, ln="springAttrSep", nn="SPRING", at="enum", en="------", k=False)
        cmds.setAttr(f"{ik_ctrl}.springAttrSep", cb=True)
        cmds.setAttr(f"{ik_ctrl}.springAttrSep", l=True)
        cmds.addAttr(ik_ctrl, ln="SpringBias", at="float", min=0, max=1, dv=0.5, k=True)

        bias_rev = cmds.createNode("reverse", n=f"{self.prefix}_springBias_REV")
        cmds.connectAttr(f"{ik_ctrl}.SpringBias", f"{bias_rev}.inputX")

        # La rampa ja ve amb dos punts (inici i final de la cadena) i les seves
        # posicions estan bloquejades: no es toquen, nomes es busca quin punt
        # es l inici i quin el final i se n connecta el valor.
        ramp = f"{ik_h}.springAngleBias"
        indices = cmds.getAttr(ramp, multiIndices=True) or []
        if len(indices) < 2:
            cmds.warning(f"[{self.prefix}] La rampa springAngleBias no te 2 punts; SpringBias no connectat.")
            return

        positions = {i: cmds.getAttr(f"{ramp}[{i}].springAngleBias_Position") for i in indices}
        start_idx = min(positions, key=positions.get)   # babilla (inici)
        end_idx = max(positions, key=positions.get)     # garro (final)

        try:
            cmds.connectAttr(f"{bias_rev}.outputX",
                             f"{ramp}[{start_idx}].springAngleBias_FloatValue", force=True)
            cmds.connectAttr(f"{ik_ctrl}.SpringBias",
                             f"{ramp}[{end_idx}].springAngleBias_FloatValue", force=True)
        except RuntimeError as err:
            cmds.warning(f"[{self.prefix}] No s ha pogut connectar SpringBias: {err}")

    def orient_towards(self, node, target):
        """
        Orienta node (grup d offset) amb la X apuntant a target i la Y al lateral
        del mon. Al costat R la X apunta enrere (mirror behavior), com els joints
        fets amb mirrorJoint.
        """
        aim = (1, 0, 0) if self.side == "L" else (-1, 0, 0)
        tmp = cmds.aimConstraint(target, node, mo=False,
                                 aimVector=aim, upVector=(0, 1, 0),
                                 worldUpType="vector", worldUpVector=(1, 0, 0))
        cmds.delete(tmp)

    def build_pv_line(self, pv_ctrl, joint, display=2):
        """
        La ratlla del pole vector: del seu control al genoll.

        Nomes es per veure cap on apunta el pole vector. No es pot
        seleccionar, no es pot tocar i no deforma res.

        COM ES MOU, SENSE CLUSTERS
            El que es fa normalment es un cluster per CV i constrenyir-los als
            dos extrems. Aqui no cal: els CVs d una corba son un atribut
            (controlPoints) i s hi pot connectar directament. Un
            decomposeMatrix per extrem, la seva worldMatrix a dins, i la
            translate de sortida al CV.

            Dos nodes DG i cap node al DAG: res que es pugui seleccionar per
            accident, res que surti a l outliner, i no hi ha cluster que
            s arrossegui si algu mou el grup.

        PER QUE inheritsTransform = 0
            Els CVs reben posicions de MON. Si la corba hereta la
            transformacio del seu pare, aquelles posicions se li tornarien a
            aplicar i la ratlla sortiria desplacada el doble. Amb la herencia
            apagada, el que escrius al CV es on es dibuixa.

        PER QUE PENJA DEL ik_GRP
            El pole vector nomes existeix en IK. Al ik_GRP, la ratlla s amaga
            sola quan l animador passa a FK, sense cap connexio extra.

        display: 2 = reference (es dibuixa normal pero no es selecciona),
                 1 = template (grisa i a ratlles). Totes dues son inseleccionables.
        """
        p = self.prefix
        if not (pv_ctrl and cmds.objExists(pv_ctrl)):
            return None
        if not (joint and cmds.objExists(joint)):
            cmds.warning(f"[{p}] No existeix {joint}: sense ratlla de pole vector.")
            return None

        curve = cmds.curve(d=1, p=[(0, 0, 0), (0, 0, 0)],
                           n=f"{p}_poleVectorLine_CRV")
        cmds.delete(curve, constructionHistory=True)
        shape = cmds.listRelatives(curve, shapes=True, fullPath=True)[0]

        cmds.setAttr(f"{curve}.inheritsTransform", 0)

        for index, node in enumerate((pv_ctrl, joint)):
            dcm = cmds.createNode(
                "decomposeMatrix",
                n=f"{p}_poleVectorLine{index:02d}_DCM")
            cmds.connectAttr(f"{node}.worldMatrix[0]", f"{dcm}.inputMatrix")
            for axis, value in (("X", "xValue"), ("Y", "yValue"), ("Z", "zValue")):
                cmds.connectAttr(f"{dcm}.outputTranslate{axis}",
                                 f"{shape}.controlPoints[{index}].{value}")

        # Inseleccionable. L override va a la SHAPE: a la transform tambe
        # funciona, pero aleshores es propaga a qualsevol cosa que hi pengi.
        cmds.setAttr(f"{shape}.overrideEnabled", 1)
        cmds.setAttr(f"{shape}.overrideDisplayType", display)

        # I que no es pugui tocar ni des del channel box
        for attr in ("tx", "ty", "tz", "rx", "ry", "rz", "sx", "sy", "sz", "v"):
            cmds.setAttr(f"{curve}.{attr}", lock=True, keyable=False,
                         channelBox=False)

        if self.ik_grp and cmds.objExists(self.ik_grp):
            curve = cmds.parent(curve, self.ik_grp)[0]

        self.pv_line_curve = curve
        print(f"[{p}] Ratlla de pole vector: {pv_ctrl} -> {joint}")
        return curve

    def build_auto_scapula(self, clavicule_ctrl, clavicule_gen):
        """
        Auto escapula: quan el pit PUJA, la clavicula va una mica endavant.

            pit.translateY * Factor * AutoScapula  ->  clamp(Min, Max)
                                                   ->  SDK del clavicule_GRP

        El disparador es el canal de auto_scapula_driver_attr (per defecte
        translateY). Endavant es rotacio NEGATIVA, aixi que el Factor ve
        negatiu: el pit puja (valor positiu) i el producte surt negatiu.

        El rang del clamp va de Min (-15) a Max (0). El Max a 0 es el que fa
        que nomes compti la pujada: quan el pit baixa, el producte surt
        positiu, el clamp el talla a 0 i l escapula no es mou.

        L animador pot corregir a sobre amb el control, perque l auto entra
        per l SDK i no pel canal del control.

        Atributs al clavicule_CTRL:
            AutoScapula        0-1, quant actua (1 per defecte)
            AutoScapulaFactor  graus de clavicula per unitat que puja el pit
                               (NEGATIU: endavant es rotacio negativa)
            AutoScapulaMin/Max limits en graus (Max 0 = nomes cap amunt)
        """
        p = self.prefix
        driver = self.auto_scapula_driver
        axis = self.auto_scapula_axis
        driver_attr = self.auto_scapula_driver_attr

        sdk = clavicule_gen.replace("_GRP", "_SDK")
        if not cmds.objExists(sdk):
            cmds.warning(f"[{p}] No existeix {sdk}: auto escapula no connectada.")
            return None

        if not cmds.attributeQuery(driver_attr, node=driver, exists=True):
            cmds.warning(f"[{p}] {driver} no te el canal {driver_attr}: "
                         f"auto escapula no connectada.")
            return None

        cmds.addAttr(clavicule_ctrl, ln="autoScapulaSep", nn="AUTO SCAPULA",
                     at="enum", en="------", k=False)
        cmds.setAttr(f"{clavicule_ctrl}.autoScapulaSep", cb=True)
        cmds.setAttr(f"{clavicule_ctrl}.autoScapulaSep", l=True)
        cmds.addAttr(clavicule_ctrl, ln="AutoScapula", at="float", min=0, max=1, dv=1, k=True)
        # Factor negatiu: endavant es rotacio negativa al SDK de la clavicula
        cmds.addAttr(clavicule_ctrl, ln="AutoScapulaFactor", at="float", dv=-0.5, k=True)
        # Rang [-15, 0]. El Max a 0 deixa fora la baixada del pit.
        cmds.addAttr(clavicule_ctrl, ln="AutoScapulaMin", at="float", dv=-15, k=True)
        cmds.addAttr(clavicule_ctrl, ln="AutoScapulaMax", at="float", dv=0, k=True)

        # quant ha pujat el pit * factor
        factor = cmds.createNode("multDoubleLinear", n=f"{p}_autoScapulaFactor_MDL")
        cmds.connectAttr(f"{driver}.{driver_attr}", f"{factor}.input1")
        cmds.connectAttr(f"{clavicule_ctrl}.AutoScapulaFactor", f"{factor}.input2")

        # ... * quant actua
        amount = cmds.createNode("multDoubleLinear", n=f"{p}_autoScapulaAmount_MDL")
        cmds.connectAttr(f"{factor}.output", f"{amount}.input1")
        cmds.connectAttr(f"{clavicule_ctrl}.AutoScapula", f"{amount}.input2")

        # ... limitat entre Min i Max
        clp = cmds.createNode("clamp", n=f"{p}_autoScapula_CLP")
        cmds.connectAttr(f"{amount}.output", f"{clp}.inputR")
        cmds.connectAttr(f"{clavicule_ctrl}.AutoScapulaMin", f"{clp}.minR")
        cmds.connectAttr(f"{clavicule_ctrl}.AutoScapulaMax", f"{clp}.maxR")

        cmds.connectAttr(f"{clp}.outputR", f"{sdk}.rotate{axis}")

        self.auto_scapula_clamp = clp
        print(f"[{p}] Auto escapula: {driver}.{driver_attr} -> {sdk}.rotate{axis}")
        return clp

<<<<<<< HEAD
    def build_scapula_slide(self, driver, scapula_off,
                            aim_target=None, up_object=None):
        """
        L ESCAPULA LLISCA SOBRE EL TORAX.

        QUE HI HAVIA ABANS I PER QUE VA FORA
            Hi havia un joint duplicat (claviculeStartProjected_JNT) enganxat
            a la NURBS amb un proximityPin, i aquell joint es pintava al skin.
            O sigui que la geometria de l escapula la movia un joint que
            l animador no veia ni podia tocar, i el control de l escapula
            anava per un altre cantó. El profe ho va aclarir: aixo fora.

        QUE HI HA ARA
            Un LOCATOR projectat sobre la superficie del torax, i el GRUP del
            control de l escapula seguint aquest locator.

                clavicule_CTRL  (l arrel, el que mou l animador)
                      |
                      |  worldMatrix
                      v
                proximityPin  sobre el torax_NRB
                      |
                      |  outputMatrix -> offsetParentMatrix
                      v
                scapulaSlide_LOC   el punt del torax mes proper
                      |
                      |  constraint
                      v
                claviculeScapula_GRP
                  claviculeScapula_CTRL  -> l animador encara pot corregir
                    -> parentConstraint -> claviculeStart_bind_JNT

            LA DIRECCIO IMPORTA: el locator mana sobre el control, no al
            reves. L escapula no empeny la superficie, es la superficie la que
            diu on pot estar l escapula. I com que el control penja del grup
            que mou el locator, l animador segueix podent corregir a sobre
            sense lluitar contra res.

        PER QUE NO CICLA
            El driver del pin es el clavicule_CTRL, que esta PER SOBRE del
            grup que el locator mou. Si el driver fos el mateix control de
            l escapula, el pin llegiria una posicio que ell mateix escriu i
            Maya entraria en cicle.

            Per aixo tampoc es pot fer l aim contra un node que pengi del
            grup que movem. El primer muntatge apuntava a un germa de la
            mateixa branca i feia un flip enorme en comptes de girar: no era
            un bug de l aim, era que el target depenia del resultat.

        LA ROTACIO
            Amb scapula_rotation="surface" (per defecte) la rotacio surt del
            propi proximityPin, que ja torna el marc de la superficie: la
            escapula s inclina com les costelles alla on esta. Es el que te
            mes sentit anatomicament i es el que no pot fallar, perque no
            depen de cap target extern.

            Amb "aim" es fa amb un aimConstraint contra aim_target, amb
            worldUpType="objectrotation" i up_object com a referencia. L up ha
            de ser el CONTROL DE LA CLAVICULA: es l unic node d aquella zona
            que no depen del locator i que gira amb l espatlla.

        AVIS
            Aquest metode es una RECONSTRUCCIO. L arquitectura es la que es va
            acordar, pero els vectors de l aim s han de tornar a comprovar a
            escena: si l escapula surt girada 90 graus, es scapula_aim_vector
            i scapula_up_vector el que s ha de tocar, no la resta.
        """
        p = self.prefix

        if not (self.scapula_surface and cmds.objExists(self.scapula_surface)):
            cmds.warning(f"[{p}] Sense superficie de torax: l escapula no "
                         f"llisca, nomes segueix el seu control.")
            return None
        if not (driver and cmds.objExists(driver)):
            cmds.warning(f"[{p}] Sense driver: no es monta el lliscament.")
            return None
        if not (scapula_off and cmds.objExists(scapula_off)):
            cmds.warning(f"[{p}] No existeix {scapula_off}: no es monta el "
                         f"lliscament.")
            return None

        # Comprovacio de cicle: el driver no pot penjar del grup que movem.
        pare = driver
        while pare:
            if pare == scapula_off:
                cmds.error(f"[{p}] El driver ({driver}) penja de "
                           f"{scapula_off}. El pin llegiria una posicio que "
                           f"ell mateix escriu: cicle garantit. Passa com a "
                           f"driver un control de MES AMUNT.")
            pares = cmds.listRelatives(pare, parent=True, fullPath=False)
            pare = pares[0] if pares else None

        shape = cmds.listRelatives(self.scapula_surface, s=True, ni=True, f=True)
        shape = shape[0] if shape else self.scapula_surface

        # --- grup contenidor, en identitat ---------------------------------
        # El proximityPin treu una matriu de MON i la posem a
        # l offsetParentMatrix. Si el locator pengés d un grup transformat,
        # aquella transformacio se li sumaria a sobre. Amb inheritsTransform
        # a 0 el grup no li passa res.
        grp = f"{p}_scapulaSlide_GRP"
        if not cmds.objExists(grp):
            grp = cmds.group(empty=True, n=grp)
            cmds.setAttr(f"{grp}.inheritsTransform", 0)
            cmds.setAttr(f"{grp}.visibility", 0)

        loc = cmds.spaceLocator(n=f"{p}_scapulaSlide_LOC")[0]
        loc = cmds.parent(loc, grp)[0]
        for attr in ("translate", "rotate"):
            cmds.setAttr(f"{loc}.{attr}", 0, 0, 0)
        cmds.setAttr(f"{loc}.scale", 1, 1, 1)

        # --- el pin --------------------------------------------------------
        pin = cmds.createNode("proximityPin", n=f"{p}_scapulaSlide_PXP")
        cmds.connectAttr(f"{shape}.worldSpace[0]", f"{pin}.deformedGeometry")
        cmds.connectAttr(f"{driver}.worldMatrix[0]", f"{pin}.inputMatrix[0]")
        cmds.connectAttr(f"{pin}.outputMatrix[0]", f"{loc}.offsetParentMatrix")

        # offsetTranslation / offsetOrientation a 0: volem el punt de la
        # superficie tal qual, no el driver desplacat respecte d ell.
        # coordMode 1 = parametres normalitzats (0-1), que no depenen de com
        # estigui parametritzada la NURBS.
        for attr, value in (("offsetTranslation", 0),
                            ("offsetOrientation", 0),
                            ("coordMode", 1)):
            if cmds.attributeQuery(attr, node=pin, exists=True):
                cmds.setAttr(f"{pin}.{attr}", value)

        # --- el grup del control segueix el locator ------------------------
        canales = (self.scapula_slide_channels or "full").lower()
        rotacio = (self.scapula_rotation or "surface").lower()

        if rotacio == "surface" and canales == "full":
            # Posicio I orientacio del torax, d una tacada.
            cmds.parentConstraint(loc, scapula_off, mo=True,
                                  n=f"{p}_scapulaSlide_PAC")
            modo = "posicio i rotacio de la superficie"
        else:
            cmds.pointConstraint(loc, scapula_off, mo=True,
                                 n=f"{p}_scapulaSlide_PTC")
            modo = "nomes posicio"

            if rotacio == "aim":
                if not (aim_target and cmds.objExists(aim_target)):
                    cmds.warning(f"[{p}] scapula_rotation='aim' sense "
                                 f"aim_target: l escapula no gira.")
                elif not (up_object and cmds.objExists(up_object)):
                    cmds.warning(f"[{p}] scapula_rotation='aim' sense "
                                 f"up_object: l escapula no gira.")
                else:
                    cmds.aimConstraint(
                        aim_target, scapula_off, mo=True,
                        aimVector=self.scapula_aim_vector,
                        upVector=self.scapula_up_vector,
                        # objectrotation i no object: es fa servir l EIX up
                        # de l objecte, no la seva posicio. Amb "object", un
                        # up que cau a prop de la linia de l aim degenera i
                        # el node fa la campana.
                        worldUpType="objectrotation",
                        worldUpVector=self.scapula_up_vector,
                        worldUpObject=up_object,
                        n=f"{p}_scapulaSlide_AIC")
                    modo += f" + aim a {aim_target} (up: {up_object})"

        self.scapula_locator = loc
        self.scapula_pin = pin

        print(f"[{p}] Escapula lliscant: {driver} -> {loc} -> {scapula_off} "
              f"({modo}).")
        return loc

    def build_scapula_pin(self, bind_joint):
        """
        OBSOLET: ja NO es crida. El substitueix build_scapula_slide.

        Es deixa nomes com a referencia. El problema que tenia: crea un joint
        duplicat (projected) enganxat a la NURBS, i aquell joint es el que
        acabava al skin. El profe va dir que aixo havia de sortir, perque la
        geometria de l escapula l ha de moure el control de l escapula i no un
        joint que l animador no veu.

        Escapula projectada sobre el torax amb UN sol node: proximityPin.
=======
    def build_scapula_slide(self, driver, scapula_off, aim_target=None,
                            up_object=None):
        """
        L escapula LLISCA sobre el torax i el seu control va darrere.
>>>>>>> 973deb1313e699ea892e53f531bd8bcea9bcfdd1

        QUE HA CANVIAT respecte del muntatge antic
            Hi havia un joint projectat (claviculeStartProjected_JNT) enganxat
            a la NURBS amb un proximityPin, i era ell el que es skinejava.
            Fora. Ara el que s enganxa a la superficie es un LOCATOR, i el que
            es mou es el CONTROL. El joint de bind segueix el control com
            qualsevol altre.

            El sentit tambe s inverteix: abans el control manava sobre el que
            anava enganxat a la NURBS, ara es la NURBS qui mana sobre el
            control.

        LA CADENA

            clavicule_CTRL.worldMatrix
                -> proximityPin -> _LOC   (llisca per la superficie)
                -> _AIM                   (al lloc del LOC, apuntant a la
                                           clavicula)
                -> parentConstraint -> _OFF del claviculeScapula_CTRL

        QUI APUNTA A QUI, que es on estava el flip
            La primera versio apuntava el _OFF de l escapula cap al
            claviculeHip_CTRL, amb el clavicule_CTRL d up object. Els tres
            pengen de la mateixa branca: el aim i l up acaben gairebe
            paral.lels i el constraint no pot resoldre el roll. D aqui el
            volantazo.

            Aixi no: apunta el LOCATOR cap a la clavicula. Es una direccio
            que va d un punt de la superficie a un control que es mou a part,
            canvia a poc a poc i no es torna ambigua mai.

            I l up object segueix sent la clavicula, pero per ROTACIO
            (worldUpType objectrotation) en lloc de per posicio: aixi mana el
            roll sense ser alhora el vector contra el qual es compara.

        EL DRIVER DEL PIN
            El pin llegeix el CONTROL de la clavicula, no el joint de
            l escapula. Llegint el joint hi hauria cicle: joint -> control ->
            locator -> pin -> joint.

        Args:
            driver: node que es projecta sobre la superficie (la clavicula).
            scapula_off: grup _OFF del control de l escapula.
            aim_target: cap a on apunta el locator. Per defecte, el driver.
            up_object: up object de l aim. Per defecte, el driver.
        """
        p = self.prefix
        aim_target = aim_target or driver
        up_object = up_object or driver

        if not (self.scapula_surface and cmds.objExists(self.scapula_surface)):
            cmds.warning(f"[{p}] Sense superficie de torax: l escapula nomes "
                         f"seguira el seu control.")
            return None

        for node, label in ((driver, "driver"), (scapula_off, "_OFF"),
                            (aim_target, "aim"), (up_object, "up object")):
            if not (node and cmds.objExists(node)):
                cmds.warning(f"[{p}] Falta el {label} ('{node}') de "
                             f"l escapula: no es monta el lliscament.")
                return None

        shape = cmds.listRelatives(self.scapula_surface, s=True, f=True)
        shape = shape[0] if shape else self.scapula_surface

        # DE QUE DEPEN LA SUPERFICIE, que es on es pot tancar el graf.
        #
        # El pin llegeix la NURBS, el locator surt del pin i el control surt
        # del locator. Si la NURBS depen al seu torn del control (o del joint
        # que el control mou) -- per exemple perque esta skinejada a
        # l esquelet -- el lazo es tanca i el rig sencer evalua brossa: no es
        # descoloca l escapula, es descoloquen TOTS els controls.
        #
        # En el muntatge antic no passava perque el pin nomes movia un joint
        # projectat que no tornava res a ningu.
        try:
            amunt = set(cmds.listHistory(shape, allConnections=True,
                                         pruneDagObjects=False) or [])
            amunt = {n.split("|")[-1] for n in amunt}
            sospitosos = [n for n in (scapula_off, aim_target)
                          if n and n.split("|")[-1] in amunt]
            if sospitosos:
                cmds.warning(
                    f"[{p}] '{self.scapula_surface}' DEPEN de {sospitosos}. "
                    f"Aixo tanca un cicle: la superficie mou el pin, el pin "
                    f"el locator i el locator el control, que torna a moure "
                    f"la superficie. Treu l escapula de les influencies "
                    f"d aquesta NURBS (ha de seguir nomes el pit) o fes "
                    f"servir una copia sense skin per al pin.")
        except Exception:
            pass

        # EL LOCATOR no pot penjar de res que es mogui: la seva transformacio
        # entra per offsetParentMatrix, que ja es en mon, i qualsevol pare amb
        # transformacio se sumaria dos cops. Arrel i amagat.
        locator = cmds.spaceLocator(n=f"{p}_scapulaSlide_LOC")[0]
        cmds.setAttr(f"{locator}.visibility", 0)

        pin = cmds.createNode("proximityPin", n=f"{p}_scapula_PXP")
        cmds.connectAttr(f"{shape}.worldSpace[0]", f"{pin}.deformedGeometry")
        cmds.connectAttr(f"{driver}.worldMatrix[0]", f"{pin}.inputMatrix[0]")
        cmds.connectAttr(f"{pin}.outputMatrix[0]", f"{locator}.offsetParentMatrix")
        cmds.setAttr(f"{pin}.offsetTranslation", 0)
        cmds.setAttr(f"{pin}.offsetOrientation", 0)
        cmds.setAttr(f"{pin}.coordMode", 1)

        aim_trn = aim = None

        if self.scapula_rotation == "aim":
            # EL NODE QUE APUNTA. Va a part del locator perque el locator ja
            # rep l orientacio de la superficie per offsetParentMatrix:
            # posar-li a sobre un aimConstraint seria barrejar dues
            # orientacions. Aquest es queda al lloc del locator i nomes mira.
            #
            # L aim_target NO pot ser el control de l escapula ni res que en
            # depengui: el control segueix el locator, aixi que apuntar-hi
            # tancaria el graf (control -> locator -> control).
            aim_trn = cmds.group(em=True, n=f"{p}_scapulaSlide_AIM_TRN")
            cmds.matchTransform(aim_trn, scapula_off)
            cmds.pointConstraint(locator, aim_trn, mo=False,
                                 n=f"{p}_scapulaSlideAim_PNC")
            aim = cmds.aimConstraint(
                aim_target, aim_trn, mo=False,
                aimVector=self.scapula_aim_vector,
                upVector=self.scapula_up_vector,
                worldUpType="objectrotation", worldUpObject=up_object,
                n=f"{p}_scapulaSlide_AIM")[0]
            cmds.setAttr(f"{aim_trn}.visibility", 0)
            motor = aim_trn
        else:
            # El marc de la superficie, directe del pin. La curvatura de la
            # NURBS ja hi es: no cal cap aim per "seguir-la".
            motor = locator

        # I el control darrere.
        #
        # maintainOffset a True a proposito: el pin torna el punt de la
        # superficie, que no te per que coincidir amb on esta el control.
        # Sense offset, el control saltaria a les costelles en construir. Amb
        # ell es queda on esta i nomes es mou el que es mou el locator.
        if self.scapula_slide_channels == "full":
            pac = cmds.parentConstraint(motor, scapula_off, mo=True,
                                        n=f"{p}_scapulaSlide_PAC")[0]
        else:
            # Nomes la posicio: la rotacio segueix baixant per jerarquia des
            # del clavicule_CTRL i l auto escapula continua arribant.
            pac = cmds.pointConstraint(motor, scapula_off, mo=True,
                                       n=f"{p}_scapulaSlide_PNC")[0]

        self.scapula_pin = pin
        self.scapula_locator = locator
        self.scapula_slide = {"locator": locator, "pin": pin,
                              "aim_trn": aim_trn, "aim": aim, "parent": pac}

        print(f"[{p}] Escapula lliscant ({self.scapula_slide_channels} / "
              f"{self.scapula_rotation}): "
              f"{driver} -> {pin} -> {locator} -> {scapula_off}")
        if aim_trn:
            print(f"[{p}]   {aim_trn} apunta a {aim_target}, up per rotacio "
                  f"de {up_object}, aimVector {self.scapula_aim_vector}, "
                  f"upVector {self.scapula_up_vector}")

        # Que ho digui Maya, no jo.
        try:
            cicles = cmds.cycleCheck([locator, aim_trn, scapula_off],
                                     list=True) or []
            if cicles:
                cmds.warning(f"[{p}] CICLE a l escapula: {cicles}")
        except Exception:
            pass

        return locator

    def build_pastern_limit(self, ik_ctrl, driver_plug):
        """
        Limit de l arc cap ENDAVANT.

        Enrere l arc queda be tal qual, pero endavant surt massa corbat: a la
        pota de debo la cuartilla s endreca quan el casc trenca. Aixi que
        endavant es rebaixa quant segueixen els joints a la corona.

            doblec -> clamp(0, inf)      nomes la part positiva (endavant)
                   -> remap(0..Angle)    0 a 1, quant de limit toca
                   -> blend(1, Forward)  factor: 1 enrere, Forward endavant

        Aquest factor multiplica el pes de CADA joint cap a la corona. Amb
        Forward a 0.4, el que anava 0.75 amb la corona hi va 0.30 i la resta
        se la queda el menudillo: el tram es queda mes recte. Enrere el
        factor es 1 i no canvia res del que ja funciona.

        Torna el plug del factor, o None si no hi ha doblec que llegir.
        """
        p = self.prefix
        if not (ik_ctrl and driver_plug):
            return None

        cmds.addAttr(ik_ctrl, ln="PasternForward", at="float",
                     min=0, max=1, dv=0.4, k=True)
        cmds.addAttr(ik_ctrl, ln="PasternForwardAngle", at="float",
                     min=0.1, dv=30, k=True)

        # Nomes la part positiva del doblec: enrere no ha de limitar res
        clp = cmds.createNode("clamp", n=f"{p}_pasternForward_CLP")
        cmds.setAttr(f"{clp}.minR", 0)
        cmds.setAttr(f"{clp}.maxR", 10000)
        cmds.connectAttr(driver_plug, f"{clp}.inputR")

        # Quants graus endavant fan falta per arribar al limit sencer
        rmv = cmds.createNode("remapValue", n=f"{p}_pasternForward_RMV")
        cmds.connectAttr(f"{clp}.outputR", f"{rmv}.inputValue")
        cmds.connectAttr(f"{ik_ctrl}.PasternForwardAngle", f"{rmv}.inputMax")
        cmds.setAttr(f"{rmv}.inputMin", 0)
        cmds.setAttr(f"{rmv}.outputMin", 0)
        cmds.setAttr(f"{rmv}.outputMax", 1)

        # 1 quan no hi ha doblec endavant, PasternForward quan n hi ha tot
        bta = cmds.createNode("blendTwoAttr", n=f"{p}_pasternForward_BTA")
        cmds.setAttr(f"{bta}.input[0]", 1.0)
        cmds.connectAttr(f"{ik_ctrl}.PasternForward", f"{bta}.input[1]")
        cmds.connectAttr(f"{rmv}.outValue", f"{bta}.attributesBlender")

        self.pastern_limit = bta
        return f"{bta}.output"

    def build_pastern_joints(self, ankle_jnt, ball_jnt, ik_ctrl=None,
                             driver_plug=None):
        """
        Joints de la CUARTILLA, entre el menudillo i la corona.

        El problema: amb un sol os de menudillo a corona, quan entra el Roll o
        el FetlockBend tot aquest tram gira de cop i baixa EN BLOC, amb una
        cantonada al menudillo. A la pota de debo la cuartilla fa una corba.

        La solucio son joints intermedis que no van ni amb l un ni amb l
        altre, sino una mica amb cada un:

            pastern_01   menudillo 0.75   corona 0.25
            pastern_02   menudillo 0.50   corona 0.50
            pastern_03   menudillo 0.25   corona 0.75

        Un parentConstraint amb dos targets fa la mitjana ponderada de les
        dues matrius, aixi que cada joint es queda a la seva part del cami: el
        de a dalt gairebe no es mou i el de a baix gairebe acompanya el casc.
        Entremig, l ARC.

        JERARQUIA: pengen del menudillo, pero qui els mou es NOMES el
        constraint. No hi ha doble transformacio perque un parentConstraint
        calcula en mon i ja compensa el pare (constraintParentInverseMatrix):
        el pare nomes serveix per tenir-los recollits amb la resta de
        l esquelet i que viatgin amb ell al leg_GRP.

        Els pesos no son fixos: amb ik_ctrl i driver_plug, el de la corona
        passa per build_pastern_limit, que el rebaixa quan el doblec va
        ENDAVANT. Enrere l arc queda igual; endavant el tram s endreca.

        S han de crear AL FINAL del build: si existissin abans, el
        duplicate_chain de les cadenes ik i fk se ls enduria tambe.
        """
        p = self.prefix
        count = self.pastern_joints
        if not count:
            return []

        pos_a = cmds.xform(ankle_jnt, q=True, ws=True, t=True)
        pos_b = cmds.xform(ball_jnt, q=True, ws=True, t=True)

        # Factor que rebaixa l arc quan el doblec va endavant
        limit_plug = self.build_pastern_limit(ik_ctrl, driver_plug)

        self.pastern_chain = []
        for i in range(count):
            # 3 joints -> 0.25, 0.5, 0.75: repartits sense trepitjar els extrems
            t = (i + 1) / float(count + 1)
            pos = [pos_a[j] + (pos_b[j] - pos_a[j]) * t for j in range(3)]

            cmds.select(clear=True)
            jnt = cmds.joint(n=f"{p}_pastern_{i + 1:02d}_bind_JNT", p=pos)
            # Mateixa orientacio que el menudillo, perque l eix de flexio
            # sigui el mateix a tot el tram
            cmds.matchTransform(jnt, ankle_jnt, pos=False, rot=True)
            cmds.makeIdentity(jnt, apply=True, t=0, r=1, s=0, n=0)
            jnt = cmds.parent(jnt, ankle_jnt)[0]
            cmds.select(clear=True)

            pac = cmds.parentConstraint(ankle_jnt, ball_jnt, jnt, mo=True,
                                        n=f"{jnt}_PAC")[0]
            # Shortest: amb dos targets girant, evita que la interpolacio
            # agafi el cami llarg i el joint faci una volta de campana.
            cmds.setAttr(f"{pac}.interpType", 2)

            aliases = cmds.parentConstraint(pac, q=True, weightAliasList=True)
            for alias, weight in zip(aliases, (1.0 - t, t)):
                cmds.setAttr(f"{pac}.{alias}", weight)

            if limit_plug:
                # Pes cap a la corona = t * factor. Endavant el factor baixa,
                # el joint segueix menys el casc i el tram s endreca.
                ball_w = cmds.createNode(
                    "multDoubleLinear", n=f"{p}_pastern{i + 1:02d}BallW_MDL")
                cmds.setAttr(f"{ball_w}.input1", t)
                cmds.connectAttr(limit_plug, f"{ball_w}.input2")

                # El menudillo es queda la resta, perque sumin 1
                ankle_w = cmds.createNode(
                    "plusMinusAverage", n=f"{p}_pastern{i + 1:02d}AnkleW_PMA")
                cmds.setAttr(f"{ankle_w}.operation", 2)       # resta
                cmds.setAttr(f"{ankle_w}.input1D[0]", 1.0)
                cmds.connectAttr(f"{ball_w}.output", f"{ankle_w}.input1D[1]")

                cmds.connectAttr(f"{ankle_w}.output1D", f"{pac}.{aliases[0]}",
                                 force=True)
                cmds.connectAttr(f"{ball_w}.output", f"{pac}.{aliases[1]}",
                                 force=True)

            self.pastern_chain.append(jnt)
            print(f"[{p}] Cuartilla {jnt}: {ankle_jnt} {1.0 - t:.2f} / "
                  f"{ball_jnt} {t:.2f}")

        return self.pastern_chain

    def build_hoof_attrs(self, ik_ctrl, roll_ball_plug, ball_sdk, tip_sdk,
                         bank_in_sdk, bank_out_sdk, curl_sdk):
        """
        Atributs del casc al legIk_CTRL.

        FetlockBend : negatiu enfonsa el menudillo, positiu el flexiona
                      (se suma al roll automatic del ball)
        HoofCurl    : positiu plega el casc cap enrere (pota enlaire)
        Bank        : positiu recolza a la vora interna, negatiu a l externa
        HoofTwist   : gira el casc sobre la lumbre
        """
        # El roll del caball trenca abans que el d un peu huma
        cmds.setAttr(f"{ik_ctrl}.RollLiftAngle", 30)
        cmds.setAttr(f"{ik_ctrl}.RollStraightAngle", 60)

        cmds.addAttr(ik_ctrl, ln="hoofAttrSep", nn="HOOF", at="enum", en="------", k=False)
        cmds.setAttr(f"{ik_ctrl}.hoofAttrSep", cb=True)
        cmds.setAttr(f"{ik_ctrl}.hoofAttrSep", l=True)
        for attr in ("FetlockBend", "HoofCurl", "Bank", "HoofTwist"):
            cmds.addAttr(ik_ctrl, ln=attr, at="float", dv=0, k=True)

        # FetlockBend + roll automatic -> ball SDK
        fet_pma = cmds.createNode("plusMinusAverage", n=f"{self.prefix}_fetlockBend_PMA")
        cmds.connectAttr(roll_ball_plug, f"{fet_pma}.input1D[0]")
        cmds.connectAttr(f"{ik_ctrl}.FetlockBend", f"{fet_pma}.input1D[1]")
        cmds.connectAttr(f"{fet_pma}.output1D", f"{ball_sdk}.rotateX", force=True)
        # La cuartilla llegeix d aqui per saber si el doblec va endavant o
        # enrere: es el total, roll automatic inclos.
        self.fetlock_bend_plug = f"{fet_pma}.output1D"

        # HoofCurl -> pivot de la corona
        cmds.connectAttr(f"{ik_ctrl}.HoofCurl", f"{curl_sdk}.rotateX")

        # Bank: positiu -> bankIn, negatiu -> bankOut
        bank_clp = cmds.createNode("clamp", n=f"{self.prefix}_bank_CLP")
        cmds.setAttr(f"{bank_clp}.maxR", 180)
        cmds.setAttr(f"{bank_clp}.minG", -180)
        cmds.connectAttr(f"{ik_ctrl}.Bank", f"{bank_clp}.inputR")
        cmds.connectAttr(f"{ik_ctrl}.Bank", f"{bank_clp}.inputG")
        cmds.connectAttr(f"{bank_clp}.outputR", f"{bank_in_sdk}.rotateZ")
        cmds.connectAttr(f"{bank_clp}.outputG", f"{bank_out_sdk}.rotateZ")

        # HoofTwist -> pivot de la lumbre
        cmds.connectAttr(f"{ik_ctrl}.HoofTwist", f"{tip_sdk}.rotateY")

    def build(self):
        # 1. POSICIONES REALES (Para que los joints bind/ik/fk nazcan en el esqueleto real R)
        pos_cl_start = cmds.xform(self.clavicule_start_guide, q=True, ws=True, t=True) if self.clavicle else None
        pos_cl = cmds.xform(self.clavicule_guide, q=True, ws=True, t=True) if self.clavicle else None
        pos_th = cmds.xform(self.thigh_guide, q=True, ws=True, t=True)
        pos_kn = cmds.xform(self.knee_guide, q=True, ws=True, t=True)
        pos_an = cmds.xform(self.ankle_guide, q=True, ws=True, t=True)
        pos_ball = cmds.xform(self.ball_guide, q=True, ws=True, t=True)
        pos_tip = cmds.xform(self.tip_guide, q=True, ws=True, t=True)
        pos_heel = cmds.xform(self.heel_guide, q=True, ws=True, t=True)

        # 1b. OBJETIVOS PARA ALINEAR CONTROLES (Si es R, usamos L para que el grupo espejo haga el cálculo)
        if self.side == "R":
            clavicule_start_ctrl_target = self.clavicule_start_guide
            clavicule_ctrl_target = self.clavicule_guide
            th_ctrl_target = self.thigh_guide.replace("R_", "L_")
            kn_ctrl_target = self.knee_guide.replace("R_", "L_")
            hock_ctrl_target = self.hock_guide.replace("R_", "L_") if self.three_bone else None
            an_ctrl_target = self.ankle_guide.replace("R_", "L_")
            ball_ctrl_target = self.ball_guide.replace("R_", "L_")
            tip_ctrl_target = self.tip_guide.replace("R_", "L_")
            heel_ctrl_target = self.heel_guide.replace("R_", "L_")
            switch_ctrl_target = self.thigh_guide.replace("R_", "L_")
            bank_in_ctrl_target = self.bank_in_guide.replace("R_", "L_") if self.hoof else None
            bank_out_ctrl_target = self.bank_out_guide.replace("R_", "L_") if self.hoof else None
            
        else:
            clavicule_start_ctrl_target = self.clavicule_start_guide
            clavicule_ctrl_target = self.clavicule_guide
            th_ctrl_target = self.thigh_guide
            kn_ctrl_target = self.knee_guide
            hock_ctrl_target = self.hock_guide
            an_ctrl_target = self.ankle_guide
            ball_ctrl_target = self.ball_guide
            tip_ctrl_target = self.tip_guide
            heel_ctrl_target = self.heel_guide
            switch_ctrl_target = self.thigh_guide
            bank_in_ctrl_target = self.bank_in_guide
            bank_out_ctrl_target = self.bank_out_guide

        # 2. BIND CHAIN (Usa posiciones reales)
        b_cl_start = None
        c_cl = None
        b_cl_hip = None
        if self.clavicle:
            cmds.select(clear=True)
            b_cl_start = cmds.joint(n=f"{self.prefix}_claviculeStart_bind_JNT", p=pos_cl_start)
            cmds.matchTransform(b_cl_start, self.clavicule_start_guide, rot=True, pos=True)

            cmds.select(clear=True)
            c_cl = cmds.joint(n=f"{self.prefix}_clavicule_bind_JNT", p=pos_cl)
            cmds.matchTransform(c_cl, self.clavicule_guide, rot=True, pos=True)

            # LA PUNTA DE L ESPATLLA. Va al mateix lloc que l humer, pero NO
            # es ell: el mou el claviculeHip_CTRL, que es de la capa de la
            # clavicula, aixi que es queda quiet quan la pota balanceja. Veure
            # shoulder_joint a __init__.
            if self.scapula and self.shoulder_joint:
                cmds.select(clear=True)
                b_cl_hip = cmds.joint(
                    n=f"{self.prefix}_claviculeHip_bind_JNT", p=pos_th)
                cmds.matchTransform(b_cl_hip, self.thigh_guide,
                                    rot=True, pos=True)

        # Cadena principal: (thigh, knee, [hock], ankle, ball, toe_tip)
        chain_guides = {
            "thigh": self.thigh_guide,
            "knee": self.knee_guide,
            "hock": self.hock_guide,
            "ankle": self.ankle_guide,
            "ball": self.ball_guide,
            "toe_tip": self.tip_guide,
        }
        self.bind_chain = []
        for name in self.names:
            guide = chain_guides[name]
            cmds.select(clear=True)
            jnt = cmds.joint(n=f"{self.prefix}_{name}_bind_JNT",
                             p=cmds.xform(guide, q=True, ws=True, t=True))
            # l ankle copia tambe la posicio, com abans
            cmds.matchTransform(jnt, guide, rot=True, pos=(name == "ankle"))
            if self.bind_chain:
                cmds.parent(jnt, self.bind_chain[-1])
            self.bind_chain.append(jnt)
        cmds.select(clear=True)

        b_th = self.bind_chain[0]
        if self.clavicle and self.scapula:
            # clavicule arrel: escapula, espatlla i hip en pengen
            cmds.parent(b_th, c_cl)
            cmds.parent(b_cl_start, c_cl)
            if b_cl_hip:
                # Germa del thigh, no pare: aixi la cadena ik/fk que es
                # duplica a partir del thigh no se l endu.
                cmds.parent(b_cl_hip, c_cl)
        elif self.clavicle:
            cmds.parent(b_th, c_cl)
            cmds.parent(c_cl, b_cl_start)

        cmds.makeIdentity(b_th, apply=True, t=0, r=1, s=0, n=0, pn=1)

        # Arrel de l esquelet de la cama (el que va al leg_GRP)
        if self.clavicle:
            bind_root = c_cl if self.scapula else b_cl_start
        else:
            bind_root = b_th

        # ---- JOINT DE L ESPATLLA ----
        # Un bind joint mes sota la clavicula, al pivot del hip i orientat com
        # ell. El mou el claviculeHip_CTRL.
        #
        # PER A QUE: pintar els pesos de l espatlla. Amb el joint del hip sol,
        # la zona entre l escapula i la cama queda dura; aquest fa de
        # transicio.
        #
        # ES GERMA DEL THIGH, NO FILL, i aixo no es un detall: duplicate_chain
        # fa duplicate(bind_chain[0], rc=True), que s emporta tota la
        # descendencia. Si pengés del thigh acabaria duplicat a les cadenes ik
        # i fk, i els pairBlend el mourien sense que ningu ho hagi demanat.
        b_cl_hip = None
        if self.clavicle and self.scapula and self.shoulder_joint:
            cmds.select(clear=True)
            b_cl_hip = cmds.joint(n=f"{self.prefix}_claviculeHip_bind_JNT",
                                  p=pos_th)
            cmds.matchTransform(b_cl_hip, self.thigh_guide, rot=True, pos=True)
            b_cl_hip = cmds.parent(b_cl_hip, c_cl)[0]
            cmds.select(clear=True)
            self.shoulder_bind_jnt = b_cl_hip
            print(f"[{self.prefix}] Joint d espatlla: {b_cl_hip} "
                  f"(germa del thigh, fora de les cadenes ik/fk)")

        # Duplicate chains
        def duplicate_chain(suffix):
            new_jnts = cmds.duplicate(self.bind_chain[0], rc=True)
            root = cmds.rename(new_jnts[0], f"{self.prefix}_{self.names[0]}_{suffix}_JNT")
            children = cmds.listRelatives(root, ad=True, type="joint")
            children.reverse()
            chain = [root]
            for child, name in zip(children, self.names[1:]):
                chain.append(cmds.rename(child, f"{self.prefix}_{name}_{suffix}_JNT"))
            return chain
            
        self.fk_chain = duplicate_chain("fk")
        self.ik_chain = duplicate_chain("ik")
        
        cmds.setAttr(f"{self.ik_chain[0]}.visibility",0)
        cmds.setAttr(f"{self.fk_chain[0]}.visibility",0)
        
        # 3. GRUPOS DE RIG
        self.main_rig_grp = cmds.group(em=True, n=f"{self.prefix}_legControls_GRP")
        self.main_grp = self.main_rig_grp
        self.ik_grp = cmds.group(em=True, n=f"{self.prefix}_ik_GRP", p=self.main_rig_grp)
        self.fk_grp = cmds.group(em=True, n=f"{self.prefix}_fk_GRP", p=self.main_rig_grp)
        self.controls_grp = cmds.group(em=True, n=f"{self.prefix}_CONTROLS_GRP", p=self.main_rig_grp)
        self.leg_grp = cmds.group(em=True, n=f"{self.prefix}_leg_GRP")
        
        # 4. IK SETUP
        pref_rot = 0.1 if self.side == "L" else -0.1
        cmds.setAttr(f"{self.ik_chain[1]}.rotateX", pref_rot) 
        cmds.joint(self.ik_chain[0], edit=True, ch=True, spa=True) 
        cmds.setAttr(f"{self.ik_chain[1]}.rotateX", 0) 

        # ---- 4. IK HANDLES ----
        if self.three_bone:
            # Maluc -> babilla -> garro -> menudillo amb spring solver
            spring_solver = self.load_spring_plugin()
            ik_h, _ = cmds.ikHandle(sj=self.ik_chain[0], ee=self.ik_chain[self.i_ankle],
                                    sol=spring_solver, n=f"{self.prefix}_IKH")
        else:
            ik_h, _ = cmds.ikHandle(sj=self.ik_chain[0], ee=self.ik_chain[self.i_ankle],
                                    sol="ikRPsolver", n=f"{self.prefix}_IKH")
        ik_footBall, _ = cmds.ikHandle(sj=self.ik_chain[self.i_ankle], ee=self.ik_chain[self.i_ball],
                                        sol="ikSCsolver", n=f"{self.prefix}_footBall_HDL")
        ik_footTip, _  = cmds.ikHandle(sj=self.ik_chain[self.i_ball], ee=self.ik_chain[self.i_tip],
                                        sol="ikSCsolver", n=f"{self.prefix}_footTip_HDL")
        cmds.select(clear=True)
        
        # IK Controls (Alineados con los targets corregidos)
        
        clav_ctls = []
        clavicule_start_ctrl = clavicule_start_gen = None
        clavicule_ctrl = clavicule_gen = None
        clav_hip_ctrl = clav_hip_gen = None
        if self.clavicle and self.scapula:
            # Control general a la clavicula (arrel)
            clavicule_ctrl = controlsLibrary.create_control_from_lib(
                lib_name=self.styles["mainIk"],
                final_name=f"{self.prefix}_clavicule_CTRL"
            )
            clavicule_gen = self.create_offset_group(clavicule_ctrl, clavicule_ctrl_target, 
                                                     orient=False, world_space=True)

            # Dos controls amb el pivot a la clavicula, orientats a cada fill
            clavicule_start_ctrl = controlsLibrary.create_control_from_lib(
                lib_name=self.styles["clavicule"],
                final_name=f"{self.prefix}_claviculeScapula_CTRL"
            )
            clavicule_start_gen = self.create_offset_group(clavicule_start_ctrl, clavicule_ctrl_target)
            self.orient_towards(clavicule_start_gen, self.clavicule_start_guide)

            clav_hip_ctrl = controlsLibrary.create_control_from_lib(
                lib_name=self.styles["clavicule"],
                final_name=f"{self.prefix}_claviculeHip_CTRL"
            )
            clav_hip_gen = self.create_offset_group(clav_hip_ctrl, clavicule_ctrl_target)
            self.orient_towards(clav_hip_gen, self.thigh_guide)

            clav_ctls += [clavicule_ctrl, clavicule_start_ctrl, clav_hip_ctrl]

        elif self.clavicle:
            clavicule_start_ctrl = controlsLibrary.create_control_from_lib(
                lib_name=self.styles["clavicule"], 
                final_name=f"{self.prefix}_claviculeStart_CTRL"
            )
            clavicule_start_gen = self.create_offset_group(clavicule_start_ctrl, clavicule_start_ctrl_target, orient=True)
        
            clavicule_ctrl = controlsLibrary.create_control_from_lib(
                lib_name=self.styles["clavicule"], 
                final_name=f"{self.prefix}_clavicule_CTRL"
            )
            clavicule_gen = self.create_offset_group(clavicule_ctrl, clavicule_ctrl_target, orient=True)
        
            clav_ctls.append(clavicule_start_ctrl)
            clav_ctls.append(clavicule_ctrl)
        
        ik_root_ctrl = controlsLibrary.create_control_from_lib(
            lib_name=self.styles["footRoot"], 
            final_name=f"{self.prefix}_legRoot_CTRL"
        )
        # Amb escapula el legRoot penja del claviculeHip_CTRL (posicions reals),
        # aixi que no passa pel grup de mirror
        ik_root_target = self.thigh_guide if self.scapula else th_ctrl_target
        ik_root_gen = self.create_offset_group(ik_root_ctrl, ik_root_target, orient=True)
                
        ik_ctrl = controlsLibrary.create_control_from_lib(
            lib_name=self.styles["mainIk"], 
            final_name=f"{self.prefix}_legIk_CTRL"
        )
        ik_gen = self.create_offset_group(ik_ctrl, an_ctrl_target, world_space=True)
        
        foot_heel_ctrl = controlsLibrary.create_control_from_lib(
            lib_name=self.styles["footHeel"], 
            final_name=f"{self.prefix}_footHeel_CTRL"
        )
        foot_heel_gen = self.create_offset_group(foot_heel_ctrl, heel_ctrl_target, world_space=True)        
        if not self.hoof:
            cmds.xform(foot_heel_gen, r=True, t=(0, -0.3, -2))
        
        foot_ball_ctrl = controlsLibrary.create_control_from_lib(
            lib_name=self.styles["footBall"], 
            final_name=f"{self.prefix}_footBall_CTRL"
        )
        foot_ball_gen = self.create_offset_group(foot_ball_ctrl, ball_ctrl_target, world_space=True)
        
        foot_tip_ctrl = controlsLibrary.create_control_from_lib(
            lib_name=self.styles["footTip"], 
            final_name=f"{self.prefix}_footTip_CTRL"
        )
        foot_tip_gen = self.create_offset_group(foot_tip_ctrl, tip_ctrl_target, world_space=True)
        if not self.hoof:
            cmds.xform(foot_tip_gen, r=True, t=(0, -0.3, 2))
        
        foot_bankIn_ctrl = controlsLibrary.create_control_from_lib(
            lib_name=self.styles["footBankIn"], 
            final_name=f"{self.prefix}_footBankIn_CTRL"
        )
        if self.hoof:
            foot_bankIn_gen = self.create_offset_group(foot_bankIn_ctrl, bank_in_ctrl_target, world_space=True)
        else:
            foot_bankIn_gen = self.create_offset_group(foot_bankIn_ctrl, ball_ctrl_target, world_space=True)
            cmds.xform(foot_bankIn_gen, r=True, t=(-3, -0.3, 0))
                
        foot_bankOut_ctrl = controlsLibrary.create_control_from_lib(
            lib_name=self.styles["footBankOut"], 
            final_name=f"{self.prefix}_footBankOut_CTRL"
        )
        if self.hoof:
            foot_bankOut_gen = self.create_offset_group(foot_bankOut_ctrl, bank_out_ctrl_target, world_space=True)
        else:
            foot_bankOut_gen = self.create_offset_group(foot_bankOut_ctrl, ball_ctrl_target, world_space=True)
            cmds.xform(foot_bankOut_gen, r=True, t=(3, -0.3, 0))

        # Hoof curl: pivot a la corona, germa del footBall. Plega el casc cap
        # enrere sense moure el menudillo (pota enlaire).
        hoof_curl_ctrl = None
        hoof_curl_gen = None
        if self.hoof:
            hoof_curl_ctrl = controlsLibrary.create_control_from_lib(
                lib_name=self.styles["footBall"],
                final_name=f"{self.prefix}_hoofCurl_CTRL"
            )
            hoof_curl_gen = self.create_offset_group(hoof_curl_ctrl, ball_ctrl_target, world_space=True)
        
        # Switch Control (Alineado con el target relativo)
        switch_ctrl = controlsLibrary.create_control_from_lib(
            lib_name=self.styles["switch"],
            final_name=f"{self.prefix}_switch_CTRL")
        switch_gen = self.group_maker.create_rig_hierarchy(switch_ctrl, switch_ctrl_target)
        switch_offset_x = 14 if self.side == "L" else -14
        cmds.xform(switch_gen, r=True, t=(switch_offset_x, 0, 0))     
        #cmds.xform(switch_gen, r = True,t=(14,0,0) )
        
           
        pv_pos = self.define_poleVector(self.ik_chain[0], self.ik_chain[1],
                                        self.ik_chain[self.i_ankle], mult=self.pv_mult)
        pv_ctrl = controlsLibrary.create_control_from_lib(
            lib_name=self.styles["poleVector"],
            final_name=f"{self.prefix}_poleVector_CTRL")
        
        pv_gen = self.group_maker.create_rig_hierarchy(pv_ctrl, self.ik_chain[1], world_space=False)
        cmds.xform(pv_gen, ws=True, t=pv_pos)
        
        # Si es el lado R, invertimos su TX local en el grupo para compensar el espejo negativo
        if self.side == "R":
            cur_tx = cmds.getAttr(f"{pv_gen}.translateX")
            cmds.setAttr(f"{pv_gen}.translateX", -cur_tx)

        # La ratlla del pole vector. Va al joint del BIND i no al de la cadena
        # ik: la cadena ik esta amagada, pero el bind es el que l animador veu,
        # i la ratlla ha d acabar on ell veu el genoll.
        if self.pv_line:
            self.build_pv_line(pv_ctrl, self.bind_chain[1])

        # Sense clavicula el legRoot es l unic control de dalt: va al CONTROLS_GRP
        # perque es vegi tambe en mode FK (en fa de raiz)
        if self.scapula:
            # legRoot emparentat sota el control de clavicula que apunta al hip
            cmds.parent(ik_root_gen, clav_hip_ctrl)
        else:
            cmds.parent(ik_root_gen, self.ik_grp if self.clavicle else self.controls_grp)
        cmds.parent(
            ik_gen,
            foot_heel_gen, foot_ball_gen, foot_tip_gen,
            foot_bankIn_gen, foot_bankOut_gen, pv_gen,
            self.ik_grp
        )
        if hoof_curl_gen:
            # abans del mirror, igual que la resta de pivots
            cmds.parent(hoof_curl_gen, self.ik_grp)
        # FK Setup (Alineado con targets corregidos y solucionado el desfase del toe_tip)
        fk_ctrls = []
        fk_gens = []
        if self.three_bone:
            fk_targets = [th_ctrl_target, kn_ctrl_target, hock_ctrl_target, an_ctrl_target, ball_ctrl_target]
        else:
            fk_targets = [th_ctrl_target, kn_ctrl_target, an_ctrl_target, ball_ctrl_target]
        n_fk = len(fk_targets)   # tots menys el toe_tip
        for i in range(n_fk):
            ctrl_name = f"{self.prefix}_{self.names[i]}_fk_CTRL" # names[i] soluciona el descolocado del control final
            ctrl = controlsLibrary.create_control_from_lib(
                lib_name=self.styles["mainFk"], 
                final_name=ctrl_name
            )
            gen = self.group_maker.create_rig_hierarchy(ctrl, fk_targets[i])
            fk_ctrls.append(ctrl)
            fk_gens.append(gen)
            
        for i in range(n_fk):
            if i == 0:
                cmds.parent(fk_gens[i], self.fk_grp)
            else:
                cmds.parent(fk_gens[i], fk_ctrls[i - 1])
        if fk_ctrls[-1]:
            pivot = cmds.xform(fk_ctrls[-1], q=True, ws=True, rp = True)
            shapes = cmds.listRelatives(fk_ctrls[-1], s=True)
            for shape in shapes:
                num_cvs = cmds.getAttr(f"{shape}.spans") + cmds.getAttr(f"{shape}.degree")
                cvs = [f"{shape}.cv[{j}]" for j in range(num_cvs)]
                cmds.rotate(0, 90, 0, cvs, r=True, p=pivot, ws=True)    
                            
        # ---- ESTRUCTURA DEL MIRROR (LADO R) ----
        if self.side == "R":
            mirror_behavior_grp = f"{self.root_instance.rig_name}_mirrorBehaviour_GRP"
            if cmds.objExists(mirror_behavior_grp):
                cmds.parent(self.main_rig_grp, mirror_behavior_grp)
                cmds.setAttr(f"{self.main_rig_grp}.scaleX", 1)
                cmds.setAttr(f"{self.main_rig_grp}.scaleY", 1)
                cmds.setAttr(f"{self.main_rig_grp}.scaleZ", 1)
                cmds.setAttr(f"{self.main_rig_grp}.rotateX", 0)
                cmds.setAttr(f"{self.main_rig_grp}.rotateY", 0)
                cmds.setAttr(f"{self.main_rig_grp}.rotateZ", 0)


        #if self.side == "L":
            #for ctrl in clav_ctls:
                # Volvemos a pedir el pivote en World Space para tener la posición real absoluta
                #pivot = cmds.xform(ctrl, q=True, ws=True, rp=True)
                #shapes = cmds.listRelatives(ctrl, s=True)
                
                #if shapes:
                    #for shape in shapes:
                        #num_cvs = cmds.getAttr(f"{shape}.spans") + cmds.getAttr(f"{shape}.degree")
                        #cvs = [f"{shape}.cv[{j}]" for j in range(num_cvs)]
                        
                        # REGLA DE ORO: Usamos el pivote del mundo (ws=True) para la posición, 
                        # pero forzamos a que la orientación de la rotación use el Objeto (os=True)
                        #cmds.rotate(0, 110, 0, cvs, r=True, p=pivot, os=True)
        # ---- JERARQUIA DEL PIE ----
        
        if self.clavicle and self.scapula:
            cmds.parent(clavicule_start_gen, clav_hip_gen, clavicule_ctrl)
        elif self.clavicle:
            cmds.parent(clavicule_gen, clavicule_start_ctrl)
        cmds.parent(foot_heel_gen,    ik_ctrl)
        cmds.parent(foot_bankIn_gen,  foot_heel_ctrl)
        cmds.parent(foot_bankOut_gen, foot_bankIn_ctrl)
        cmds.parent(foot_tip_gen,     foot_bankOut_ctrl)
        cmds.parent(foot_ball_gen,    foot_tip_ctrl)
        if hoof_curl_gen:
            cmds.parent(hoof_curl_gen, foot_tip_ctrl)

        # ---- DRIVER DE L ARREL DEL FK ----
        #   escapula:        claviculeHip_CTRL
        #   clavicula biped: clavicule_CTRL
        #   sense clavicula: legRoot_CTRL
        if self.scapula:
            upper_driver = clav_hip_ctrl
        elif self.clavicle:
            upper_driver = clavicule_ctrl
        else:
            upper_driver = ik_root_ctrl

        # ---- FK CONSTRAINTS ----
        for i in range(n_fk):
            cmds.parentConstraint(fk_ctrls[i], self.fk_chain[i])
        # El OFF del thigh FK recibe el constraint de la clavicula.
        # GRP/SPC son para posicionamiento, OFF es el nivel de constraint, SDK/ANIM para animacion.
        thigh_fk_off = fk_gens[0].replace("_GRP", "_OFF")
        cmds.parentConstraint(upper_driver, thigh_fk_off, mo=True)

        # ---- CONSTRAINTS IK ----
        # ---- CONSTRAINTS CLAVICULE ----
        if self.clavicle and self.scapula:
            cmds.parentConstraint(clavicule_ctrl, c_cl, mo=True)   # arrel
            cmds.parentConstraint(clavicule_start_ctrl, b_cl_start, mo=True)   # escapula
            if b_cl_hip:
                cmds.parentConstraint(clav_hip_ctrl, b_cl_hip, mo=True)
                print(f"[{self.prefix}] Joint de l espatlla: {b_cl_hip} "
                      f"<- {clav_hip_ctrl}")

            # El joint d espatlla el mou el control que apunta al hip
            if b_cl_hip:
                cmds.parentConstraint(clav_hip_ctrl, b_cl_hip, mo=True,
                                      n=f"{b_cl_hip}_PAC")

            # Auto escapula: la clavicula acompanya la rotacio del pit
            if self.auto_scapula_driver and cmds.objExists(self.auto_scapula_driver):
                self.build_auto_scapula(clavicule_ctrl, clavicule_gen)
            elif self.auto_scapula_driver:
                cmds.warning(f"[{self.prefix}] No existeix {self.auto_scapula_driver}: "
                             f"auto escapula no creada.")
            if self.scapula_surface and cmds.objExists(self.scapula_surface):
<<<<<<< HEAD
                # driver = clavicule_CTRL, que esta PER SOBRE del grup que
                # mou el locator. Amb el control de l escapula com a driver,
                # el pin llegiria el que ell mateix escriu: cicle.
                #
                # aim_target i up_object nomes s usen amb
                # scapula_rotation="aim". Es passen igualment perque canviar
                # de mode sigui nomes canviar el parametre.
                self.build_scapula_slide(
                    driver=clavicule_ctrl,
                    scapula_off=clavicule_start_gen,
                    aim_target=clav_hip_ctrl,
=======
                # El _OFF, no el _GRP: el _GRP es per posicionar i l _OFF es
                # el nivell on el modul posa els constraints (igual que el
                # thigh_fk_off de mes avall).
                scapula_off = clavicule_start_gen.replace("_GRP", "_OFF")
                if not cmds.objExists(scapula_off):
                    scapula_off = clavicule_start_gen

                # El driver del pin es el CONTROL DE LA CLAVICULA, que esta
                # per sobre de tota la cadena. Llegint el joint de l escapula
                # hi hauria cicle: veure build_scapula_slide.
                # El locator apunta a la CLAVICULA, no al hip: un punt de
                # la superficie cap a un control que es mou a part. Es una
                # direccio que canvia a poc a poc. Apuntant al hip, que penja
                # de la mateixa branca, l aim i l up acaben paral.lels i
                # l escapula fa un volantazo.
                self.build_scapula_slide(
                    driver=clavicule_ctrl,
                    scapula_off=scapula_off,
                    aim_target=clavicule_ctrl,
>>>>>>> 973deb1313e699ea892e53f531bd8bcea9bcfdd1
                    up_object=clavicule_ctrl,
                )
        elif self.clavicle:
            cmds.parentConstraint(clavicule_start_ctrl, b_cl_start, mo=True)
            cmds.parentConstraint(clavicule_ctrl,       c_cl,       mo=True)
        cmds.pointConstraint(ik_root_ctrl,   self.ik_chain[0], mo=True)
        if self.hoof:
            # Reverse hoof:
            #   menudillo (ikH)      -> corona (footBall): FetlockBend / roll l aixeca
            #   cuartilla (footBall) -> lumbre (footTip): queda amb el casc
            #   casc (footTip)       -> hoofCurl: plega el casc sobre la corona
            cmds.parentConstraint(foot_ball_ctrl, ik_h,        mo=True)
            cmds.parentConstraint(foot_tip_ctrl,  ik_footBall, mo=True)
            cmds.parentConstraint(hoof_curl_ctrl, ik_footTip,  mo=True)
        else:
            cmds.parentConstraint(ik_ctrl,       ik_h,             mo=True)  # ✅ ankle IK
            cmds.parentConstraint(foot_ball_ctrl, ik_footBall,     mo=True)  # ball IK
            cmds.parentConstraint(foot_tip_ctrl,  ik_footTip,      mo=True)  # tip IK
        cmds.poleVectorConstraint(pv_ctrl, ik_h)
        #cmds.parentConstraint(clavicule_start_gen, clavicule_ctrl, mo=True)
        if self.clavicle and not self.scapula:
            cmds.parentConstraint(clavicule_ctrl, ik_root_gen, mo=True)
        # (amb escapula el legRoot ja penja del claviculeHip_CTRL)
        # (sense clavicula l ik_root_gen es constreny a la pelvis al final)

        if self.three_bone:
            self.build_spring_attrs(ik_ctrl, ik_h)

        # ---- SWITCH atributo + visibilidad ----
        cmds.addAttr(switch_ctrl, ln="IK_FK", at="double", min=0, max=1, k=True)
        cmds.addAttr(switch_ctrl, ln = "Curvature", at="float",min = 0, max=1, dv=0, k =True)

        cmds.parentConstraint(ik_root_ctrl,switch_gen, mo = True )
        vis_rev = cmds.createNode("reverse", n=f"{self.prefix}_VIS_REV")
        cmds.connectAttr(f"{switch_ctrl}.IK_FK", f"{vis_rev}.inputX")
        cmds.connectAttr(f"{switch_ctrl}.IK_FK", f"{self.fk_grp}.visibility")
        cmds.connectAttr(f"{vis_rev}.outputX",   f"{self.ik_grp}.visibility")


        # ---- PAIR BLENDS ----
        for i in range(len(self.names)):
            pbl_creator = NodeCreator(
                side=self.side,
                node_type="pairBlend",
                base_name=self.prefix,
                name=self.names[i],
                tag="blend",
                parent=None,
                custom_suffix=None
            )
            pbl = pbl_creator.create()
            cmds.setAttr(f"{pbl}.rotInterpolation", 1)
            cmds.connectAttr(f"{self.ik_chain[i]}.translate", f"{pbl}.inTranslate1")
            cmds.connectAttr(f"{self.ik_chain[i]}.rotate",    f"{pbl}.inRotate1")
            cmds.connectAttr(f"{self.fk_chain[i]}.translate", f"{pbl}.inTranslate2")
            cmds.connectAttr(f"{self.fk_chain[i]}.rotate",    f"{pbl}.inRotate2")
            cmds.connectAttr(f"{pbl}.outTranslate",           f"{self.bind_chain[i]}.translate")
            cmds.connectAttr(f"{pbl}.outRotate",              f"{self.bind_chain[i]}.rotate")
            cmds.connectAttr(f"{switch_ctrl}.IK_FK",          f"{pbl}.weight")
            
        
        # ---- FOOT REVERSE ----
        #Separator
        cmds.addAttr(ik_ctrl, ln = "extraAttrSep",nn = "EXTRA_ATTR",at = "enum",en = "------" ,k=False)
        cmds.setAttr(f"{ik_ctrl}.extraAttrSep", cb=True)  
        cmds.setAttr(f"{ik_ctrl}.extraAttrSep", l=True)

        #Roll
        cmds.addAttr(ik_ctrl, ln = "Roll", at="float",k =True)

        #Roll Lift Angle
        cmds.addAttr(ik_ctrl, ln ="RollLiftAngle",k=True, at="float",min = 0, dv =45 )  

        #Roll Straight Angle
        cmds.addAttr(ik_ctrl, ln ="RollStraightAngle", k=True, at="float", min = 0, dv =90 ) 

        cmds.addAttr(ik_ctrl, ln = "Soft", at = "double", min = 0, max = 1, dv = 0, k =True)
        
        
        def quick_node(node_type, name, tag, side="L", base_name="leg", parent=None):
            """Simplifica la instanciación de NodeCreator para evitar código repetitivo."""
            creator = NodeCreator(
                side=side,
                node_type=node_type,
                base_name=base_name,
                name=name,
                tag=tag,
                parent=parent,
                custom_suffix=None
            )
            return creator.create()

        #Creacion de nodos y sus atributos
        heel_clp = quick_node("clamp", "Roll", "Positive")
        cmds.setAttr(f"{heel_clp}.minR",-1080)
        cmds.connectAttr(f"{ik_ctrl}.Roll", f"{heel_clp}.inputR")
        heel_sdk = foot_heel_gen.replace("_GRP", "_SDK")
        cmds.connectAttr(f"{heel_clp}.outputR", f"{heel_sdk}.rotateX")


        legLiftAngle_rmv  = quick_node("remapValue", "RollLift", "Angle")
        cmds.connectAttr(f"{ik_ctrl}.Roll",f"{legLiftAngle_rmv}.inputValue")
        cmds.connectAttr(f"{ik_ctrl}.RollLiftAngle",f"{legLiftAngle_rmv}.inputMax")

        legRollStraightAngle_rmv  = quick_node("remapValue", "straightRoll", "Angle")
        cmds.connectAttr(f"{ik_ctrl}.RollLiftAngle",f"{legRollStraightAngle_rmv}.inputMin")
        cmds.connectAttr(f"{ik_ctrl}.Roll",f"{legRollStraightAngle_rmv}.inputValue")
        cmds.connectAttr(f"{ik_ctrl}.RollStraightAngle",f"{legRollStraightAngle_rmv}.inputMax")

        legRollStraightAngle_rev = quick_node("reverse", "legRollStraight", "Angle")
        cmds.connectAttr(f"{legRollStraightAngle_rmv}.outValue",f"{legRollStraightAngle_rev}.inputX")

        legLiftAngle_mdn = quick_node("multiplyDivide", "legLift", "Angle")
        cmds.connectAttr(f"{legRollStraightAngle_rmv}.outValue",f"{legLiftAngle_mdn}.input1X")
        cmds.connectAttr(f"{ik_ctrl}.Roll",f"{legLiftAngle_mdn}.input2X")

        tip_sdk = foot_tip_gen.replace("_GRP", "_SDK")
        cmds.connectAttr(f"{legLiftAngle_mdn}.outputX",f"{tip_sdk}.rotateX")
   
        legRollStraightAngleBallRange_mdn = quick_node("multiplyDivide", "legRollStraightAngle", "BallRange")
        cmds.connectAttr(f"{legRollStraightAngle_rev}.outputX",f"{legRollStraightAngleBallRange_mdn}.input1X")
        cmds.connectAttr(f"{legLiftAngle_rmv}.outValue",f"{legRollStraightAngleBallRange_mdn}.input2X")

        legRollStraightAngleBall_mdn = quick_node("multiplyDivide", "legRollStraightAngle", "Ball")
        cmds.connectAttr(f"{legRollStraightAngleBallRange_mdn}.outputX",f"{legRollStraightAngleBall_mdn}.input1X")
        cmds.connectAttr(f"{ik_ctrl}.Roll", f"{legRollStraightAngleBall_mdn}.input2X")
        ball_sdk = foot_ball_gen.replace("_GRP", "_SDK")
        cmds.connectAttr(f"{legRollStraightAngleBall_mdn}.outputX", f"{ball_sdk}.rotateX")

        # ---- CASC ----
        if self.hoof:
            self.build_hoof_attrs(
                ik_ctrl=ik_ctrl,
                roll_ball_plug=f"{legRollStraightAngleBall_mdn}.outputX",
                ball_sdk=ball_sdk,
                tip_sdk=tip_sdk,
                bank_in_sdk=foot_bankIn_gen.replace("_GRP", "_SDK"),
                bank_out_sdk=foot_bankOut_gen.replace("_GRP", "_SDK"),
                curl_sdk=hoof_curl_gen.replace("_GRP", "_SDK"),
            )


        # 8. ORGANIZACIÓN FINAL
        rig_grp = f"{self.root_instance.rig_name}_rig_GRP" if self.root_instance else None
        if rig_grp and cmds.objExists(rig_grp):
            cmds.parent(self.leg_grp, rig_grp)
            cmds.parent(ik_h, ik_footBall, ik_footTip, self.leg_grp)
            if self.clavicle:
                cmds.parent(bind_root, self.leg_grp)
            else:
                # sense clavicula les tres cadenes eren al mon: totes al leg_GRP
                cmds.parent(bind_root, self.ik_chain[0], self.fk_chain[0], self.leg_grp)
        cmds.parent(switch_gen, self.main_rig_grp)    
            
        local_ctl = self.root_instance.localCtl if self.root_instance else None

        if local_ctl and cmds.objExists(local_ctl):
            if self.side == "L":
                cmds.parent(self.main_rig_grp, local_ctl)

        # Buscar en la instancia del Hip y NO en el root_instance
        #hipControl = None
        #if hasattr(self, 'hip_instance') and self.hip_instance:
            #if hasattr(self.hip_instance, 'hip_control_name'):
                #hipControl = self.hip_instance.hip_control_name

        # APLICAR EL POINT CONSTRAINT AL HIP CONTROL
        #if hipControl and cmds.objExists(hipControl):
            # Restringimos el grupo principal de controles de la pierna (main_rig_grp) a la cadera
            #cmds.parentConstraint(hipControl, ik_root_gen, mo=True)
            #cmds.parentConstraint(hipControl,fk_gens[0], mo= True )
            #print(f"[{self.prefix}] Vinculado exitosamente mediante pointConstraint a: {hipControl}")
        #else:
            #cmds.warning(f"[{self.prefix}] No se pudo conectar al Hip porque 'hip_control_name' no está disponible.")
        
        

        chestControl = self.clavicule_parent
        
        if cmds.objExists(chestControl):
            # Es mejor restringir el grupo de la clavícula manteniendo el offset
            #cmds.parentConstraint(chestControl, ik_root_gen, mo=True)
            if self.clavicle and self.scapula:
                top_gen = clavicule_gen          # control general
            elif self.clavicle:
                top_gen = clavicule_start_gen
            else:
                top_gen = ik_root_gen
            cmds.parentConstraint(chestControl, top_gen, mo=True)
            print(f"Conectat {top_gen} a {chestControl}.")
        else:
            # Si entra aquí, es porque el pecho no se ha creado todavía en la escena
            print(f"ADVERTENCIA: No se pudo encontrar {chestControl}. Asegúrate de construir el ChestModule ANTES que los Limbs.")

        print(f"Build {self.prefix} completo.")        
        # =========================================================
        # CURVATURA + TWIST
        # =========================================================
        # Quins tres joints porten curvature i twist:
        #   2 segments (biped i pota de davant): thigh -> knee -> ankle
        #   3 segments (pota del darrere): un tram mes avall, knee (babilla) ->
        #     hock (garro) -> ankle (menudillo). Aixi el non roll queda a la
        #     babilla i el twist a la canya, no al maluc.
        # Els dos moduls han de fer servir ELS MATEIXOS joints: el twist detacha
        # la corba del curvature, i si van desplacats els joints de twist surten
        # per una linia que no segueix la pota.
        if self.three_bone:
            segment_joints = (self.bind_chain[1],
                              self.bind_chain[2],
                              self.bind_chain[self.i_ankle])
        else:
            segment_joints = (self.bind_chain[0],
                              self.bind_chain[1],
                              self.bind_chain[2])

        leg_curvature = curvature_module.CurvatureModule(
            name=f"{self.prefix}_Leg_Curvature",
            side=self.side,
            guide_data=None,
            root_instance=self.root_instance
        )
        leg_curvature.create_basic_curve(
            start_joint    = segment_joints[0],
            mid_joint      = segment_joints[1],
            end_joint      = segment_joints[2],
            switch_control = f"{self.prefix}_switch_CTRL"
        )

        # =========================================================
        # TWIST  ← recibe las curvas ya detacheadas del Curvature
        # =========================================================
        # "leg" per a la cama de davant (noms de sempre); la resta fa servir el
        # rig_name perque el twist de la pota del darrere no xoqui amb el davanter
        twist_name = "leg" if self.rig_name == "Leg" else self.rig_name[0].lower() + self.rig_name[1:]
        leg_twist = twist_module.TwistModule(
            name=twist_name,
            side=self.side,
            parent=self,
            root_instance=self.root_instance
        )
        # EIXOS DEL TWIST AL CAVALL.
        #
        # Al biped l os va en X i tot aixo val per defecte. Aqui NO: els
        # joints copien l orientacio de les guies i l os va en Y. Dues
        # consequencies, i les dues s han de dir aqui, no al twist_module,
        # que el comparteix amb el biped:
        #
        #   front_axis_idx = 1   el motionPath ha d apuntar la Y al llarg de
        #                        la corba, no la X.
        #   twist_axis = "y"     el twist es el gir SOBRE l os. Llegint
        #                        rotateX es llegeix un balanceig lateral:
        #                        mesurat, amb la pota a 45 el rotateY feia
        #                        44.97 i la X 0.61.
        #
        # inverse_front: l eix frontal apunta al reves del sentit en que
        # creix la corba. Comprovat a l escena.
        leg_twist.create_basic_curve(
            segment_joints[0],
            segment_joints[1],
            segment_joints[2],
            aim_axis      = "y",
            up_axis       = "zneg",
            front_axis_idx= 1,
            up_axis_idx   = 2,
            twist_axis    = "y",
            inverse_front = True,
            source_curve = leg_curvature.degree2_curve
)


        # =========================================================
        # CUARTILLA
        # =========================================================
        # Va l ULTIM de tot: abans d aqui s han duplicat les cadenes ik i fk
        # a partir de la bind, i aquests joints no hi han de sortir.
        self.build_pastern_joints(self.bind_chain[self.i_ankle],
                                  self.bind_chain[self.i_ball],
                                  ik_ctrl=ik_ctrl,
                                  driver_plug=self.fetlock_bend_plug)

        print(f"Build {self.prefix} leg completo.")
        print(f"Leg Module {self.side} construido con éxito.")