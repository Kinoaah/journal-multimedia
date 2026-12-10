# -*- coding: utf-8 -*-
"""
LIBERTE - scene de depart (Blender 3.x / 4.x / 5.x)

Mode d'emploi :
  1. Ouvre Blender (nouveau fichier General)
  2. Onglet "Scripting" en haut -> bouton "Open" -> choisis ce fichier
  3. Clique sur le triangle "Run Script"
  4. Passe la vue 3D en mode "Material Preview" (ou Rendered), puis Espace pour lancer

Ce que le script construit :
  - Plans 1 a 3 (0:00 a 0:45) : vue de cote, camera orthographique, 4 couches
    de decor en parallaxe, voiture qui roule, couleurs qui s'eclaircissent
  - Plan 4 (0:45 a la fin) : vue de derriere, la voiture file vers l'horizon
  - Vent : arbres qui oscillent par rafales (de plus en plus fort) et traits de vent
    qui traversent l'ecran (de plus en plus nombreux et rapides)
  - Rendu 1920x1080, 24 images/s, 1680 images, export MP4
  - Scenario : pluie legere et panneaux de limitation (30, 50, 90, puis FIN), nuages
    qui s'ecartent, soleil qui se leve, conducteur avec une echarpe au vent,
    oiseaux a la fin, titre LIBERTE a 1:00
Reste a faire a la main : voix off, sons, generique de fin.
"""
import bpy
import bmesh
import math
import random
from mathutils import Matrix

random.seed(7)

# ---------------- REGLAGES (modifie ici si tu veux) ----------------
FPS = 24
SEC_COTE = 45                      # secondes en vue de cote
SEC_FILM = 70                      # duree totale du film
F_COTE = 1 + SEC_COTE * FPS        # image ou on passe a la vue de derriere
F_FIN = SEC_FILM * FPS             # derniere image
R = 0.45                           # rayon des roues
X4 = 600.0                         # emplacement de la scene du plan 4


# ---------------- VITESSE ET DISTANCE ----------------
def lisse(a, b, x):
    if x <= a:
        return 0.0
    if x >= b:
        return 1.0
    t = (x - a) / (b - a)
    return t * t * (3 - 2 * t)


def vitesse(t):
    # lent au debut (2 u/s), puis accelere entre 8 s et 40 s jusqu'a 12 u/s
    return 2.0 + 10.0 * lisse(8, 40, t)


TAB = [0.0]                        # TAB[s] = distance parcourue apres s secondes
_d = 0.0
for _s in range(SEC_COTE):
    for _k in range(20):
        _d += vitesse(_s + (_k + 0.5) / 20) / 20
    TAB.append(_d)
D_TOT = TAB[-1]


# ---------------- OUTILS ----------------
_cache = {}


def mesh(nom, fn):
    me = bpy.data.meshes.new(nom)
    bm = bmesh.new()
    fn(bm)
    bm.to_mesh(me)
    bm.free()
    return me


def cube(m):
    k = "cube_" + m.name
    if k not in _cache:
        me = mesh(k, lambda bm: bmesh.ops.create_cube(bm, size=1.0))
        me.materials.append(m)
        _cache[k] = me
    return _cache[k]


def ico(m):
    k = "ico_" + m.name
    if k not in _cache:
        me = mesh(k, lambda bm: bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0))
        me.materials.append(m)
        _cache[k] = me
    return _cache[k]


def _cone(r1, r2, seg):
    def f(bm):
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg,
                              radius1=r1, radius2=r2, depth=1.0)
        bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, 0.5))
    return f


def tronc(m):
    k = "tronc_" + m.name
    if k not in _cache:
        me = mesh(k, _cone(0.5, 0.5, 8))
        me.materials.append(m)
        _cache[k] = me
    return _cache[k]


def cime(m):
    k = "cime_" + m.name
    if k not in _cache:
        me = mesh(k, _cone(0.5, 0.0, 8))
        me.materials.append(m)
        _cache[k] = me
    return _cache[k]


def roue_mesh(m):
    k = "roue_" + m.name
    if k not in _cache:
        def f(bm):
            bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=20,
                                  radius1=R, radius2=R, depth=0.3)
            bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0),
                             matrix=Matrix.Rotation(math.pi / 2, 3, "X"))
        me = mesh(k, f)
        me.materials.append(m)
        _cache[k] = me
    return _cache[k]


def matiere(nom, c0, c1=None, f0=361, f1=721):
    """Couleur plate (Emission). Si c1 est donnee, la couleur passe de c0 a c1
    entre 0:15 (image 361) et 0:30 (image 721)."""
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    em = nt.nodes.new("ShaderNodeEmission")
    sortie = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(em.outputs["Emission"], sortie.inputs["Surface"])
    m.diffuse_color = c0
    prise = em.inputs["Color"]
    prise.default_value = c0
    if c1:
        prise.keyframe_insert("default_value", frame=1)
        prise.keyframe_insert("default_value", frame=f0)
        prise.default_value = c1
        prise.keyframe_insert("default_value", frame=f1)
    return m


def creer(nom, me, loc=(0, 0, 0), scale=(1, 1, 1), parent=None):
    o = bpy.data.objects.new(nom, me)
    COL.objects.link(o)
    o.location = loc
    o.scale = scale
    if parent:
        o.parent = parent
    return o


def vide(nom, loc=(0, 0, 0), parent=None, rot=(0, 0, 0)):
    o = bpy.data.objects.new(nom, None)
    COL.objects.link(o)
    o.location = loc
    o.rotation_euler = rot
    if parent:
        o.parent = parent
    return o


def cle_defilement(e, s):
    """La couche e defile a la fraction s de la vitesse de la route."""
    for sec in range(SEC_COTE + 1):
        e.location.x = -s * TAB[sec]
        e.keyframe_insert("location", index=0, frame=1 + sec * FPS)


def vent(piv, amp, ph):
    """Le vent fait osciller l'arbre (pivot a sa base) : plus fort avec le temps,
    par rafales d'environ 12 s, et il penche toujours un peu vers la gauche."""
    expr = ("%.4f*(0.3+0.7*frame/%d)*(0.6+0.4*sin(frame*0.021))"
            "*(sin(frame*0.09+%.2f)+0.5*sin(frame*0.23+%.2f))-0.05*frame/%d"
            % (amp, F_FIN, ph, ph * 1.7, F_FIN))
    fc = piv.driver_add("rotation_euler", 1)
    fc.driver.type = "SCRIPTED"
    fc.driver.expression = expr


def arbre(nom, parent, x, y, H, w, mt, mc, amp):
    piv = vide(nom, (x, y, 0), parent)
    creer(nom + "_tronc", tronc(mt), (0, 0, 0), (w * 0.3, w * 0.3, H * 0.35), piv)
    creer(nom + "_cime", cime(mc), (0, 0, H * 0.25), (w, w, H * 0.8), piv)
    vent(piv, amp, random.uniform(0, 6.28))


def traits_de_vent(m):
    """Fins traits clairs qui traversent l'ecran de droite a gauche."""
    n = 60
    me = cube(m)
    for i in range(n):
        u = (i + random.random()) / n
        t = 3 + 42 * (u ** 0.65)             # de plus en plus nombreux
        f0 = 1 + int(t * FPS)
        dur = 2.6 - 1.6 * (t / 45.0)         # de plus en plus rapides
        f1 = f0 + int(dur * FPS)
        L = random.uniform(1.5, 4.0)
        z = random.uniform(0.6, 7.0)
        o = creer("trait_vent%d" % i, me, (11, 1, z), (L, 0.02, 0.035))
        o.location.x = 11
        o.keyframe_insert("location", index=0, frame=f0)
        o.location.x = -11
        o.keyframe_insert("location", index=0, frame=f1)


def foret(nom, parent, y, s, sp0, sp1, hmin, hmax, mt, mc, amp):
    """Arbres serres au debut, de plus en plus espaces ensuite."""
    xa, xb = s * TAB[8], s * TAB[38]
    x, x_max, i = -10.0, s * D_TOT + 12, 0
    while x < x_max:
        k = lisse(xa, xb, x)
        sp = (sp0 + (sp1 - sp0) * k) * random.uniform(0.7, 1.3)
        H = random.uniform(hmin, hmax)
        w = H * random.uniform(0.40, 0.55)
        arbre("%s_arbre%d" % (nom, i), parent, x, 0, H, w, mt, mc, amp)
        x += sp
        i += 1


def collines(nom, parent, y, m):
    x = -14.0
    i = 0
    while x < parent["xmax"]:
        rx = random.uniform(6.5, 9.0)
        ry = random.uniform(1.8, 3.2)
        creer("%s%d" % (nom, i), ico(m), (x, y, -0.2), (rx, 1.2, ry), parent)
        x += random.uniform(6.0, 9.0)
        i += 1


def disque(m, r, ep=0.06):
    """Disque plat dont l'axe est dans la direction de la camera (axe Y)."""
    k = "disque_%s_%.2f" % (m.name, r)
    if k not in _cache:
        def f(bm):
            bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=32,
                                  radius1=r, radius2=r, depth=ep)
            bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0),
                             matrix=Matrix.Rotation(math.pi / 2, 3, "X"))
        me = mesh(k, f)
        me.materials.append(m)
        _cache[k] = me
    return _cache[k]


def texte(nom, corps, loc, taille, m, parent=None):
    cu = bpy.data.curves.new(nom, "FONT")
    cu.body = corps
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.size = taille
    cu.materials.append(m)
    o = bpy.data.objects.new(nom, cu)
    COL.objects.link(o)
    o.location = loc
    o.rotation_euler = (math.pi / 2, 0, 0)     # le texte fait face a la camera
    if parent:
        o.parent = parent
    return o


def panneau(nom, parent, x, corps, P):
    """Panneau de limitation de vitesse (corps = '30', '50'...) ou 'fin de limitation' (corps vide)."""
    creer(nom + "_poteau", cube(P["poteau"]), (x, 0.65, 1.1), (0.08, 0.06, 2.2), parent)
    if corps:
        creer(nom + "_bord", disque(P["rouge"], 0.62), (x, 0.60, 2.55), parent=parent)
        creer(nom + "_fond", disque(P["blanc"], 0.46), (x, 0.57, 2.55), parent=parent)
        texte(nom + "_txt", corps, (x, 0.52, 2.55), 0.55, P["noir"], parent)
    else:
        creer(nom + "_bord", disque(P["noir"], 0.62), (x, 0.60, 2.55), parent=parent)
        creer(nom + "_fond", disque(P["blanc"], 0.56), (x, 0.57, 2.55), parent=parent)
        barre = creer(nom + "_barre", cube(P["gris"]), (x, 0.53, 2.55), (0.95, 0.03, 0.08), parent)
        barre.rotation_euler = (0, -0.785, 0)


def echarpe(nom, parent, loc, M):
    """Echarpe en 5 morceaux articules : elle apparait a 0:20 et flotte de plus en plus."""
    racine = vide(nom, loc, parent)
    for f, v in ((1, 0.001), (481, 0.001), (541, 1.0)):
        racine.scale = (v, v, v)
        racine.keyframe_insert("scale", frame=f)
    prec = racine
    for i in range(5):
        seg = vide("%s_seg%d" % (nom, i), (0 if i == 0 else -0.42, 0, 0), prec)
        creer("%s_tissu%d" % (nom, i), cube(M["echarpe"]), (-0.21, 0, 0), (0.42, 0.05, 0.14), seg)
        fc = seg.driver_add("rotation_euler", 1)
        fc.driver.type = "SCRIPTED"
        fc.driver.expression = ("0.03+0.09*frame/%d+0.13*(0.4+0.6*frame/%d)*sin(frame*0.5+%.1f)"
                                % (F_FIN, F_FIN, i * 0.9))
        prec = seg
    return racine


def pluie(m):
    """Pluie legere pendant les ~19 premieres secondes, de plus en plus rare."""
    me = cube(m)
    n = 300
    for i in range(n):
        u = (i + random.random()) / n
        t = 19 * (u ** 1.5)
        f0 = 1 + int(t * FPS)
        x0 = random.uniform(-7.0, 11.0)
        o = creer("goutte%d" % i, me, (x0 + 2.5, -3, 9.5), (0.015, 0.01, 0.55))
        o.rotation_euler[1] = 0.2
        o.keyframe_insert("location", frame=f0)
        o.location = (x0, -3, -3.0)
        o.keyframe_insert("location", frame=f0 + 18)


def oiseau(nom, loc, m, delai, f_depart=1250):
    """Oiseau simple : un corps et deux ailes qui battent."""
    racine = vide(nom, loc)
    creer(nom + "_corps", cube(m), (0, 0, 0), (0.22, 0.55, 0.18), racine)
    for cote in (-1, 1):
        piv = vide(nom + "_aile", (cote * 0.1, 0, 0), racine)
        creer(nom + "_aile_m", cube(m), (cote * 0.65, 0, 0), (1.3, 0.28, 0.05), piv)
        fc = piv.driver_add("rotation_euler", 1)
        fc.driver.type = "SCRIPTED"
        fc.driver.expression = "%d*0.7*sin(frame*0.45+%.2f)" % (-cote, delai)
    # apparait doucement vers 0:52 puis s'eloigne
    racine.scale = (0.001, 0.001, 0.001)
    racine.keyframe_insert("scale", frame=f_depart)
    racine.scale = (1.0, 1.0, 1.0)
    racine.keyframe_insert("scale", frame=f_depart + 60)
    racine.location = loc
    racine.keyframe_insert("location", index=1, frame=f_depart)
    racine.location = (loc[0], loc[1] + 7.0 * (F_FIN - f_depart) / FPS, loc[2])
    racine.keyframe_insert("location", index=1, frame=F_FIN)


def verifier_sortie(scene):
    """Petite fenetre qui confirme que l'export MP4 est bien regle."""
    r = scene.render
    ok_video = r.image_settings.file_format == "FFMPEG"
    ok_mp4 = r.ffmpeg.format == "MPEG4"
    ok_chemin = r.filepath.startswith("//rendu")
    ok_fin = scene.frame_end == F_FIN
    lignes = [
        ("OK" if ok_video else "A CORRIGER") + " : sortie en vidéo (FFmpeg)",
        ("OK" if ok_mp4 else "A CORRIGER") + " : conteneur MPEG-4",
        ("OK" if ok_chemin else "A CORRIGER") + " : dossier de sortie //rendu",
        ("OK" if ok_fin else "A CORRIGER") + " : durée %d images" % F_FIN,
    ]
    ok = ok_video and ok_mp4 and ok_chemin and ok_fin
    if not ok:
        lignes.append("Onglet Sortie : choisis Vidéo / FFmpeg et MPEG-4 à la main")
    if not bpy.data.filepath:
        lignes.append("Pense à enregistrer le fichier .blend (Ctrl+S) avant le rendu")
    for l in lignes:
        print("LIBERTE :", l)

    def draw(self, context):
        for l in lignes:
            self.layout.label(text=l)
    try:
        bpy.context.window_manager.popup_menu(
            draw, title="Vérification de l'export", icon="INFO" if ok else "ERROR")
    except Exception:
        pass


def camera(nom, loc, rot, ortho=False):
    cd = bpy.data.cameras.new(nom)
    if ortho:
        cd.type = "ORTHO"
        cd.ortho_scale = 16
    else:
        cd.lens = 35
    cd.clip_start = 0.1
    cd.clip_end = 3000
    co = bpy.data.objects.new(nom, cd)
    COL.objects.link(co)
    co.location = loc
    co.rotation_euler = rot
    return co


def faire_voiture(nom, loc, rot_z, M, conducteur=False):
    racine = vide(nom, loc, rot=(0, 0, rot_z))
    creer(nom + "_caisse", cube(M["caisse"]), (0, 0, 0.85), (3.2, 1.6, 0.7), racine)
    creer(nom + "_cabine", cube(M["cabine"]), (-0.2, 0, 1.5), (1.7, 1.4, 0.6), racine)
    creer(nom + "_vitre", cube(M["vitre"]), (-0.2, 0, 1.5), (1.74, 1.45, 0.38), racine)
    pivots = []
    for ix in (-1.0, 1.0):
        for iy in (-0.8, 0.8):
            p = vide(nom + "_pivot", (ix, iy, R), parent=racine)
            creer(nom + "_roue", roue_mesh(M["roue"]), parent=p)
            creer(nom + "_rayon", cube(M["rayon"]), scale=(0.75, 0.32, 0.07), parent=p)
            pivots.append(p)
    if conducteur:
        creer(nom + "_tete", ico(M["tete"]), (0.2, -0.78, 1.52), (0.2, 0.12, 0.2), racine)
        creer(nom + "_epaules", cube(M["tete"]), (0.2, -0.78, 1.28), (0.5, 0.1, 0.22), racine)
        echarpe(nom + "_echarpe", racine, (0.12, -0.86, 1.38), M)
    return racine, pivots


# ---------------- CONSTRUCTION ----------------
def construire():
    global COL
    scene = bpy.context.scene

    # nettoyage (permet de relancer le script)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    if "Liberte" in bpy.data.collections:
        bpy.data.collections.remove(bpy.data.collections["Liberte"])
    for m in list(scene.timeline_markers):
        scene.timeline_markers.remove(m)
    COL = bpy.data.collections.new("Liberte")
    scene.collection.children.link(COL)

    # reglages de rendu
    scene.frame_start = 1
    scene.frame_end = F_FIN
    scene.render.fps = FPS
    scene.render.fps_base = 1
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    for moteur in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            scene.render.engine = moteur
            break
        except TypeError:
            pass
    try:
        scene.view_settings.view_transform = "Standard"
    except Exception:
        pass
    # sortie video MP4 (chaque reglage est essaye separement : Blender 5 a change
    # certains noms, et une erreur ne doit pas bloquer les autres)
    scene.render.filepath = "//rendu/liberte_"
    for attr, val in (("media_type", "VIDEO"), ("file_format", "FFMPEG")):
        try:
            setattr(scene.render.image_settings, attr, val)
        except Exception:
            pass
    for attr, val in (("format", "MPEG4"), ("codec", "H264"),
                      ("constant_rate_factor", "MEDIUM"), ("audio_codec", "AAC")):
        try:
            setattr(scene.render.ffmpeg, attr, val)
        except Exception:
            pass
    try:
        print("LIBERTE : sortie =", scene.render.image_settings.file_format,
              "|", scene.render.filepath)
    except Exception:
        pass

    # couleurs : (debut terne, fin vif) - ciel bleu, arbres verts, route bleutee
    ciel = matiere("ciel", (0.22, 0.30, 0.40, 1), (0.13, 0.45, 1.00, 1))
    col_loin = matiere("collines_loin", (0.20, 0.30, 0.40, 1), (0.22, 0.50, 0.75, 1))
    col_pres = matiere("collines", (0.04, 0.12, 0.07, 1), (0.10, 0.42, 0.14, 1))
    tr_mid = matiere("tronc_mid", (0.06, 0.04, 0.03, 1), (0.20, 0.10, 0.04, 1))
    ci_mid = matiere("cime_mid", (0.04, 0.12, 0.07, 1), (0.12, 0.55, 0.08, 1))
    tr_near = matiere("tronc_near", (0.05, 0.03, 0.02, 1), (0.18, 0.09, 0.04, 1))
    ci_near = matiere("cime_near", (0.02, 0.08, 0.04, 1), (0.05, 0.38, 0.04, 1))
    route = matiere("route", (0.03, 0.04, 0.07, 1), (0.06, 0.08, 0.14, 1))
    tiret = matiere("tirets", (0.55, 0.58, 0.60, 1), (0.90, 0.90, 0.85, 1))
    M = {
        "caisse": matiere("voiture_caisse", (0.75, 0.10, 0.08, 1)),
        "cabine": matiere("voiture_cabine", (0.55, 0.07, 0.06, 1)),
        "vitre": matiere("voiture_vitre", (0.55, 0.75, 0.90, 1)),
        "roue": matiere("voiture_roue", (0.02, 0.02, 0.02, 1)),
        "rayon": matiere("voiture_rayon", (0.60, 0.60, 0.62, 1)),
        "tete": matiere("conducteur", (0.04, 0.03, 0.04, 1)),
        "echarpe": matiere("echarpe", (0.85, 0.45, 0.02, 1)),
    }

    # ===== PLANS 1 a 3 : vue de cote =====
    cam1 = camera("camera_cote", (0, -20, 3.2), (math.pi / 2, 0, 0), ortho=True)
    creer("ciel", cube(ciel), (0, 30, 3.2), (60, 0.2, 30))

    e_loin = vide("defile_collines_loin", (0, 25, 0))
    e_loin["xmax"] = 0.05 * D_TOT + 16
    collines("coll_loin", e_loin, 0, col_loin)
    cle_defilement(e_loin, 0.05)

    e_coll = vide("defile_collines", (0, 18, 0))
    e_coll["xmax"] = 0.12 * D_TOT + 16
    collines("coll", e_coll, 0, col_pres)
    cle_defilement(e_coll, 0.12)

    e_mid = vide("defile_arbres_loin", (0, 8, 0))
    foret("mid", e_mid, 0, 0.4, 1.4, 7.0, 1.6, 3.0, tr_mid, ci_mid, 0.05)
    cle_defilement(e_mid, 0.4)

    e_near = vide("defile_arbres_pres", (0, 2, 0))
    foret("near", e_near, 0, 0.7, 1.6, 11.0, 2.5, 4.5, tr_near, ci_near, 0.07)
    cle_defilement(e_near, 0.7)

    e_route = vide("defile_route", (0, 0, 0))
    xmax = D_TOT + 12
    creer("route", cube(route), ((xmax - 14) / 2, 0, -0.75), (xmax + 14, 1, 1.5), e_route)
    x, i = -12.0, 0
    while x < xmax:
        creer("tiret%d" % i, cube(tiret), (x, -0.6, -0.75), (1.8, 0.1, 0.12), e_route)
        x += 4.0
        i += 1
    cle_defilement(e_route, 1.0)

    voiture, pivots = faire_voiture("voiture", (-2.2, -1, 0), 0.0, M, True)
    for sec in range(SEC_COTE + 1):
        for p in pivots:
            p.rotation_euler[1] = TAB[sec] / R
            p.keyframe_insert("rotation_euler", index=1, frame=1 + sec * FPS)
    # petit rebond de la voiture
    n = 0
    for f in range(1, F_COTE + 1, 12):
        t = (f - 1) / FPS
        amp = 0.015 + 0.025 * min(1.0, t / 30.0)
        voiture.location.z = amp if n % 2 else -amp
        voiture.keyframe_insert("location", index=2, frame=f)
        n += 1

    traits_de_vent(matiere("traits_vent", (0.85, 0.90, 0.95, 1)))

    # panneaux de limitation : 30, 50, 90, puis FIN de limitation (a ~0:23)
    P = {"poteau": matiere("poteau", (0.20, 0.20, 0.22, 1)),
         "rouge": matiere("panneau_rouge", (0.70, 0.03, 0.03, 1)),
         "blanc": matiere("panneau_blanc", (0.90, 0.90, 0.90, 1)),
         "noir": matiere("panneau_noir", (0.02, 0.02, 0.02, 1)),
         "gris": matiere("panneau_gris", (0.15, 0.15, 0.17, 1))}
    for nom_p, sec, corps in (("p30", 4, "30"), ("p50", 10, "50"),
                              ("p90", 16, "90"), ("pfin", 23, "")):
        panneau(nom_p, e_route, TAB[sec], corps, P)

    # pluie legere au debut
    pluie(matiere("pluie", (0.55, 0.65, 0.80, 1)))

    # soleil qui se leve (0:20 a 0:45) derriere les collines
    m_soleil = matiere("soleil", (1.00, 0.80, 0.25, 1), (1.00, 0.95, 0.45, 1))
    m_halo = matiere("halo", (0.30, 0.40, 0.52, 1), (0.55, 0.75, 1.00, 1))
    e_sol = vide("levant", (3.5, 0, -4.0))
    creer("soleil", disque(m_soleil, 1.5), (0, 28, 0), parent=e_sol)
    creer("halo", disque(m_halo, 2.6), (0, 28.5, 0), parent=e_sol)
    for f, z in ((1, -4.0), (481, -4.0), (F_COTE, 5.2)):
        e_sol.location.z = z
        e_sol.keyframe_insert("location", index=2, frame=f)

    # nuages gris qui s'ecartent (0:15 a 0:40) et deviennent blancs
    m_nuage = matiere("nuages", (0.28, 0.30, 0.34, 1), (1.0, 1.0, 1.0, 1))
    for i, (nx, nz) in enumerate(((-9, 5.8), (-5.5, 4.4), (-1.5, 6.2), (2.0, 4.9),
                                  (5.5, 6.0), (9.0, 4.6), (0.5, 3.6))):
        g = vide("nuage%d" % i, (nx, 27, nz))
        for dx, dz, rx, rz in ((-1.4, -0.1, 1.7, 0.6), (0.0, 0.35, 2.1, 0.85), (1.5, -0.1, 1.6, 0.6)):
            creer("nuage%d_b" % i, ico(m_nuage), (dx, 0, dz), (rx, 1, rz), g)
        g.location.x = nx
        g.keyframe_insert("location", index=0, frame=1)
        g.keyframe_insert("location", index=0, frame=361)
        g.location.x = nx - 18 if nx <= 0.5 else nx + 18
        g.keyframe_insert("location", index=0, frame=961)

    # ===== PLAN 4 : vue de derriere, la voiture file vers l'horizon =====
    cam2 = camera("camera_derriere", (X4, -9, 2.0), (math.radians(89), 0, 0))
    ciel4 = matiere("ciel_plan4", (0.13, 0.45, 1.00, 1))
    sol4 = matiere("sol_plan4", (0.12, 0.45, 0.08, 1))
    route4 = matiere("route_plan4", (0.06, 0.08, 0.14, 1))
    tiret4 = matiere("tirets_plan4", (0.90, 0.90, 0.85, 1))
    tr4 = matiere("tronc_plan4", (0.20, 0.10, 0.04, 1))
    ci4 = matiere("cime_plan4", (0.08, 0.45, 0.06, 1))

    creer("ciel_plan4", cube(ciel4), (X4, 1100, 700), (3000, 0.1, 1500))
    creer("sol_plan4", cube(sol4), (X4, 490, -0.15), (600, 1020, 0.1))
    creer("route_plan4", cube(route4), (X4, 490, -0.05), (6, 1020, 0.1))
    y = 0.0
    while y < 1000:
        creer("tiret4", cube(tiret4), (X4, y, 0.02), (0.15, 3.0, 0.02))
        y += 8.0
    for dx in (-5.5, 5.5, -12.0, 12.0):
        y = random.uniform(4, 9)
        while y < 330:
            H = random.uniform(3.0, 5.0)
            w = H * random.uniform(0.40, 0.55)
            arbre("arbre4", None, X4 + dx, y, H, w, tr4, ci4, 0.06)
            y += random.uniform(6.0, 10.0)

    voiture4, pivots4 = faire_voiture("voiture_plan4", (X4, 0, 0), math.pi / 2, M)
    d4 = 12.0 * (F_FIN - F_COTE) / FPS
    voiture4.location.y = 0
    voiture4.keyframe_insert("location", index=1, frame=F_COTE)
    voiture4.location.y = d4
    voiture4.keyframe_insert("location", index=1, frame=F_FIN)
    for p in pivots4:
        p.rotation_euler[1] = 0
        p.keyframe_insert("rotation_euler", index=1, frame=F_COTE)
        p.rotation_euler[1] = d4 / R
        p.keyframe_insert("rotation_euler", index=1, frame=F_FIN)

    creer("halo_plan4", disque(matiere("halo4", (0.55, 0.80, 1.00, 1)), 85), (X4 + 60, 1095, 75))
    creer("soleil_plan4", disque(matiere("soleil4", (1.00, 0.95, 0.45, 1)), 40), (X4 + 60, 1090, 75))

    # titre LIBERTE : apparait en fondu a 1:00 (voix off : "Liberte" a 1:02)
    titre = texte("titre", "LIBERTÉ", (X4, 30, 8.5), 3.0,
                  matiere("titre", (0.13, 0.45, 1.00, 1), (1.0, 1.0, 1.0, 1), 1441, 1490))
    for f, v in ((1, 0.001), (1440, 0.001), (1441, 1.0)):
        titre.scale = (v, v, v)
        titre.keyframe_insert("scale", frame=f)

    # oiseaux qui s'envolent vers l'horizon (0:52 a la fin)
    m_oiseau = matiere("oiseaux", (0.05, 0.05, 0.07, 1))
    for i in range(7):
        oiseau("oiseau%d" % i, (X4 + random.uniform(-10, 10), random.uniform(30, 45),
                                random.uniform(8, 12)), m_oiseau, random.uniform(0, 6.28))

    # changement de camera automatique (marqueurs dans la timeline)
    m1 = scene.timeline_markers.new("plans 1 a 3", frame=1)
    m1.camera = cam1
    m2 = scene.timeline_markers.new("plan 4", frame=F_COTE)
    m2.camera = cam2
    scene.camera = cam1
    scene.frame_set(1)
    verifier_sortie(scene)


prefs = bpy.context.preferences.edit
ancien = prefs.keyframe_new_interpolation_type
prefs.keyframe_new_interpolation_type = "LINEAR"
try:
    construire()
finally:
    prefs.keyframe_new_interpolation_type = ancien

print("LIBERTE : scene construite. Appuie sur Espace pour voir l'animation.")
