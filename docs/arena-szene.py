"""Hintergrund „Arena“: eigene Szene. python szene.py AUSGABE BREITE PROBEN [AUSSCHNITT|- [ohne|drache]]   (bpy 4.2)

ohne: alles außer dem Drachen; drache: nur er, mit durchsichtigem Grund. So kann er im bewegten Hintergrund schweben."""
import bpy, math, random, sys
from mathutils import Vector, noise, Matrix
AUS, B, PROBEN = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene; C = S.collection; R = random.Random(24)
MITTE = Vector((8.5, 46, 13.5)); RAD = 12.5

def stoff(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; n = m.node_tree; n.nodes.clear()
    return m, n, n.nodes.new('ShaderNodeOutputMaterial')
def knoten(n, art, **e):
    k = n.nodes.new(art)
    for a, w in e.items():
        if a in k.bl_rna.properties and a != 'inputs': setattr(k, a, w)
        else: k.inputs[a.replace('_', ' ')].default_value = w
    return k
def rgb(h, s=1): return tuple((int(h[i:i+2], 16) / 255) ** 2.2 for i in (1, 3, 5)) + (s,)
def leucht(name, farbe, staerke):
    m, n, o = stoff(name); e = knoten(n, 'ShaderNodeEmission', Color=rgb(farbe), Strength=staerke); n.links.new(e.outputs[0], o.inputs[0]); return m
def fels(name, farbe, rau=.55, nass=0, skala=1.2, bump=.6):
    m, n, o = stoff(name); L = n.links.new
    p = knoten(n, 'ShaderNodeBsdfPrincipled', Base_Color=rgb(farbe), Roughness=rau); t = n.nodes.new('ShaderNodeTexCoord')
    a = knoten(n, 'ShaderNodeTexNoise', Scale=skala, Detail=14, Roughness=.62); L(t.outputs['Object'], a.inputs[0])
    v = knoten(n, 'ShaderNodeTexVoronoi', feature='DISTANCE_TO_EDGE', Scale=skala * .7); 
    vz = knoten(n, 'ShaderNodeMix', data_type='VECTOR'); vz.inputs[0].default_value = .25; L(t.outputs['Object'], vz.inputs[4]); L(a.outputs['Color'], vz.inputs[5]); L(vz.outputs[1], v.inputs[0])
    r = n.nodes.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].position = 0; r.color_ramp.elements[1].position = .06; L(v.outputs[0], r.inputs[0])
    b1 = knoten(n, 'ShaderNodeBump', Strength=bump, Distance=.25); L(a.outputs[0], b1.inputs['Height'])
    b2 = knoten(n, 'ShaderNodeBump', Strength=.7, Distance=.08); L(r.outputs[0], b2.inputs['Height']); L(b1.outputs[0], b2.inputs['Normal']); L(b2.outputs[0], p.inputs['Normal'])
    if nass:
        w = knoten(n, 'ShaderNodeTexNoise', Scale=.35, Detail=5); L(t.outputs['Object'], w.inputs[0])
        q = n.nodes.new('ShaderNodeValToRGB'); q.color_ramp.elements[0].position = .44; q.color_ramp.elements[0].color = (.04,) * 3 + (1,); q.color_ramp.elements[1].position = .58; q.color_ramp.elements[1].color = (.5,) * 3 + (1,)
        L(w.outputs[0], q.inputs[0]); L(q.outputs[0], p.inputs['Roughness'])
    L(p.outputs[0], o.inputs[0]); return m
def metall(name, farbe, rau):
    m, n, o = stoff(name); p = knoten(n, 'ShaderNodeBsdfPrincipled', Base_Color=rgb(farbe), Metallic=.55, Roughness=rau); t = n.nodes.new('ShaderNodeTexCoord')
    a = knoten(n, 'ShaderNodeTexNoise', Scale=3, Detail=10); n.links.new(t.outputs['Object'], a.inputs[0]); b = knoten(n, 'ShaderNodeBump', Strength=.15, Distance=.05); n.links.new(a.outputs[0], b.inputs['Height']); n.links.new(b.outputs[0], p.inputs['Normal'])
    n.links.new(p.outputs[0], o.inputs[0]); return m
def ding(name, ecken, flaechen, m, glatt=False):
    me = bpy.data.meshes.new(name); me.from_pydata(ecken, [], flaechen); me.update(); ob = bpy.data.objects.new(name, me); C.objects.link(ob); me.materials.append(m)
    if glatt: me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    return ob
FELS, KLIPPE, BODEN = fels('Fels', '#575068', .6, 0, 2.6, .8), fels('Klippe', '#6a6080', .7, 0, 4.5, 1), fels('Boden', '#3a3546', .4, 1, .9)
STAHL, HELL = metall('Stahl', '#4f4b66', .38), metall('Hell', '#b4aecb', .35)
GLUT, LILA, KALT = leucht('Glut', '#ff6a2a', 26), leucht('Lila', '#c23bff', 20), leucht('Kalt', '#ff9d5a', 40)

# ---- Himmel: Nebel und Sterne
W = bpy.data.worlds.new('W'); S.world = W; W.use_nodes = True; n = W.node_tree; n.nodes.clear(); L = n.links.new
o = n.nodes.new('ShaderNodeOutputWorld'); t = n.nodes.new('ShaderNodeTexCoord')
a = knoten(n, 'ShaderNodeTexNoise', Scale=2.1, Detail=12, Roughness=.6, Distortion=.9); L(t.outputs['Generated'], a.inputs[0])
r = n.nodes.new('ShaderNodeValToRGB'); e = r.color_ramp.elements; e[0].position = .3; e[0].color = rgb('#0d0826'); e[1].position = .82; e[1].color = rgb('#ff8a6a')
for p, c in ((.46, '#1c0f4a'), (.58, '#4d1c8c'), (.69, '#a5309e')): q = e.new(p); q.color = rgb(c)
L(a.outputs[0], r.inputs[0]); g = knoten(n, 'ShaderNodeBackground', Strength=.55); L(r.outputs[0], g.inputs[0])
v = knoten(n, 'ShaderNodeTexVoronoi', Scale=170); L(t.outputs['Generated'], v.inputs[0]); s = n.nodes.new('ShaderNodeValToRGB'); s.color_ramp.elements[0].position = .02; s.color_ramp.elements[0].color = (1, 1, 1, 1); s.color_ramp.elements[1].position = .075; s.color_ramp.elements[1].color = (0, 0, 0, 1)
L(v.outputs[0], s.inputs[0]); h = knoten(n, 'ShaderNodeBackground', Strength=2.2); L(s.outputs[0], h.inputs[0]); ad = n.nodes.new('ShaderNodeAddShader'); L(g.outputs[0], ad.inputs[0]); L(h.outputs[0], ad.inputs[1]); L(ad.outputs[0], o.inputs[0])

# ---- Portal: Wirbel
m, n, o = stoff('Wirbel'); L = n.links.new; t = n.nodes.new('ShaderNodeTexCoord'); sx = n.nodes.new('ShaderNodeSeparateXYZ'); L(t.outputs['Object'], sx.inputs[0])
def rechne(op, x, y=None, z=None):
    k = n.nodes.new('ShaderNodeMath'); k.operation = op
    for i, w in enumerate((x, y, z)):
        if w is None: continue
        if isinstance(w, (int, float)): k.inputs[i].default_value = w
        else: L(w, k.inputs[i])
    return k.outputs[0]
X, Z = sx.outputs[0], sx.outputs[2]
rr = rechne('SQRT', rechne('ADD', rechne('MULTIPLY', X, X), rechne('MULTIPLY', Z, Z))); q = rechne('DIVIDE', rr, RAD)      # 0 Mitte, 1 Rand
dreh = rechne('MULTIPLY', rechne('LOGARITHM', rechne('ADD', q, .06), math.e), 2.6)
co, si = rechne('COSINE', dreh), rechne('SINE', dreh)
x2 = rechne('SUBTRACT', rechne('MULTIPLY', X, co), rechne('MULTIPLY', Z, si)); z2 = rechne('ADD', rechne('MULTIPLY', X, si), rechne('MULTIPLY', Z, co))
nx, nz = rechne('DIVIDE', x2, rechne('ADD', rr, .4)), rechne('DIVIDE', z2, rechne('ADD', rr, .4))
cv = n.nodes.new('ShaderNodeCombineXYZ'); L(rechne('MULTIPLY', nx, 2.6), cv.inputs[0]); L(rechne('MULTIPLY', nz, 2.6), cv.inputs[1]); L(rechne('MULTIPLY', q, 1.7), cv.inputs[2])
f1 = knoten(n, 'ShaderNodeTexNoise', Scale=1.5, Detail=13, Roughness=.66, Distortion=.7); L(cv.outputs[0], f1.inputs[0])
f2 = knoten(n, 'ShaderNodeTexNoise', Scale=4.5, Detail=10, Roughness=.6, noise_type='RIDGED_MULTIFRACTAL'); L(cv.outputs[0], f2.inputs[0])
kern = rechne('POWER', rechne('SUBTRACT', 1, rechne('MINIMUM', q, 1)), 2.4)
wert = rechne('ADD', rechne('MULTIPLY', f1.outputs[0], .85), rechne('ADD', rechne('MULTIPLY', kern, .75), rechne('MULTIPLY', rechne('POWER', q, 10), .22)))
r = n.nodes.new('ShaderNodeValToRGB'); e = r.color_ramp.elements; e[0].position = .28; e[0].color = rgb('#12042e'); e[1].position = 1; e[1].color = rgb('#fff3dc')
for p, c in ((.40, '#4311a0'), (.50, '#a01fe0'), (.60, '#ff3fa8'), (.72, '#ff7a3c'), (.85, '#ffc07a')): z_ = e.new(p); z_.color = rgb(c)
L(wert, r.inputs[0]); st = rechne('ADD', .5, rechne('MULTIPLY', rechne('POWER', rechne('MAXIMUM', wert, 0), 3.2), 9)); st = rechne('ADD', st, rechne('MULTIPLY', rechne('POWER', f2.outputs[0], 3), .55))
em = n.nodes.new('ShaderNodeEmission'); L(r.outputs[0], em.inputs[0]); L(st, em.inputs[1]); L(em.outputs[0], o.inputs[0])
N = 128; w = ding('Wirbel', [(0, 0, 0)] + [(RAD * math.cos(2 * math.pi * i / N), 0, RAD * math.sin(2 * math.pi * i / N)) for i in range(N)], [(0, i + 1, (i + 1) % N + 1) for i in range(N)], m); w.location = MITTE

# ---- Portal: Ring aus Maschinenteilen
def segment(a0, a1, r0, r1, tief, m, fase=.12, y=0):
    n_ = max(2, int((a1 - a0) / .03)); ec, fl = [], []
    for i in range(n_ + 1):
        a = a0 + (a1 - a0) * i / n_
        for r_, y_ in ((r0, -tief), (r1, -tief), (r1, tief), (r0, tief)): ec.append((r_ * math.cos(a), y_ + y, r_ * math.sin(a)))
    for i in range(n_):
        for k in range(4): fl.append((i * 4 + k, i * 4 + (k + 1) % 4, i * 4 + 4 + (k + 1) % 4, i * 4 + 4 + k))
    fl += [(3, 2, 1, 0), tuple(n_ * 4 + k for k in range(4))]
    ob = ding('Teil', ec, fl, m); ob.location = MITTE
    if fase: b = ob.modifiers.new('f', 'BEVEL'); b.width = fase; b.segments = 2; b.limit_method = 'ANGLE'
    return ob
segment(0, 2 * math.pi - .0001, RAD - .1, RAD + 1.0, .7, STAHL, 0); segment(0, 2 * math.pi - .0001, RAD - .28, RAD - .1, .25, KALT, 0, -.35)
T = 24
for i in range(T):
    a = 2 * math.pi * i / T; d = 2 * math.pi / T; gross = i % 3 == 0
    segment(a + .02, a + d - .02, RAD + .35, RAD + (2.7 if gross else 1.9), 1.25 if gross else .95, STAHL)
    segment(a + d * .3, a + d * .7, RAD + (2.4 if gross else 1.5), RAD + (3.9 if gross else 2.3), .7, HELL)
    segment(a + d * .2, a + d * .8, RAD + .8, RAD + .98, .05, LILA if i % 2 else GLUT, 0, -1.28 if gross else -.98)
    vorn = -1.27 if gross else -.97
    for _ in range(9):       # Platten, Rippen und Leitungen
        u, l_ = R.uniform(.08, .8), R.uniform(.05, .16); r_ = R.uniform(1.1, 2.3 if gross else 1.6); segment(a + d * u, a + d * (u + l_), RAD + r_, RAD + r_ + R.uniform(.08, .35), R.uniform(.05, .16), HELL if R.random() < .4 else STAHL, .02, vorn)
    for u in (.06, .1, .9, .94): segment(a + d * u, a + d * (u + .018), RAD + .5, RAD + (2.55 if gross else 1.75), .07, HELL, .01, vorn)
    segment(a - .02, a + .02, RAD + .9, RAD + 1.5, .75, HELL, .05); segment(a + d * .35, a + d * .65, RAD + .42, RAD + .62, .1, HELL, .02, vorn)
    if gross: segment(a + d * .46, a + d * .54, RAD + 1.2, RAD + 3.4, .06, GLUT, 0, -1.27)

# ---- Fels
def brocken(ort, groesse, seed, m=FELS, stufen=5, kantig=.55, strecke=(1, 1, 1)):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=stufen, radius=1); ob = bpy.context.object; ob.data.materials.append(m); off = Vector((seed * 7.3, seed * 3.1, seed * 5.7))
    for v_ in ob.data.vertices:
        p = v_.co.normalized(); w1 = noise.voronoi(p * 1.35 + off)[0]; k = .72 + kantig * (w1[1] - w1[0]) + .22 * noise.fractal(p * 2 + off, 1, 2, 6)
        v_.co = Vector((p.x * strecke[0], p.y * strecke[1], p.z * strecke[2])) * k
    if groesse > 5:
        for v_ in ob.data.vertices: p = v_.co; v_.co = p * (1 + .10 * noise.fractal(Vector((p.x * 4, p.y * 4, p.z * 1.6)) + off, .9, 2.1, 7) + .05 * noise.ridged_multi_fractal(Vector((p.x * 7, p.y * 7, p.z * 2.2)) + off, 1, 2, 5, 1, 2))
    ob.scale = (groesse,) * 3; ob.location = ort; return ob
def zufallsdrehung(ob): ob.rotation_euler = [R.uniform(0, 6.3) for _ in range(3)]
n_ = 0
while n_ < 64:       # schwebende Trümmer, der Blick auf den Wirbel bleibt frei
    a = R.uniform(0, 6.283); d = R.uniform(1.25, 3.3) * RAD; p = MITTE + Vector((d * math.cos(a) * 1.25, R.uniform(-22, 14), d * math.sin(a) * .85))
    if p.z < 3.5: continue
    im = lambda q_: Vector((q_.x / (q_.y + 10.5), (q_.z - .95) / (q_.y + 10.5)))      # Lage im Bild: nichts vor Ring und Wirbel
    if p.y < 46 and (im(p) - im(MITTE)).length < 1.5 * RAD / 56.5: continue
    gr = R.choice([.25, .35, .5, .8, 1.2, 2.0, 2.9]) * R.uniform(.7, 1.2); zufallsdrehung(brocken(p, gr, n_ + 1, stufen=5 if gr > .7 else 4)); n_ += 1
for i in range(170):   # Splitter
    a = R.uniform(0, 6.283); d = R.gauss(1.28, .16) * RAD; p = MITTE + Vector((d * math.cos(a), R.uniform(-9, 2), d * math.sin(a)))
    if p.z > 1.5: zufallsdrehung(brocken(p, R.uniform(.05, .2), i + 90, stufen=2))
for x, y, gr, h_, s_ in ((-30, 38, 9, 3.2, 201), (-20, 58, 8, 3.9, 202), (-43, 52, 13, 3.4, 203), (42, 48, 11, 3.0, 204), (33, 66, 8, 4.2, 205), (56, 60, 14, 3.3, 206), (-9, 88, 9, 2.6, 207), (24, 92, 10, 2.4, 208), (-13.5, 14, 2.6, 1.7, 209), (17, 12, 2.4, 1.5, 210), (-62, 80, 16, 3.6, 211)):
    ob = brocken((x, y, gr * .5), gr, s_, KLIPPE if gr > 5 else FELS, stufen=7 if gr > 5 else 6, kantig=.8, strecke=(.75, .75, h_ * .62)); ob.rotation_euler = (R.uniform(-.1, .1), R.uniform(-.12, .12), R.uniform(0, 6))
# Boden: ein Feld aus Platten, vorn eine Kante, auf der der Kämpfer steht
nx_, ny_ = 420, 520; ec = []
for j in range(ny_ + 1):
    y = -13 + 95 * (j / ny_) ** 1.7
    for i in range(nx_ + 1):
        x = (i / nx_ - .5) * (16 + 1.75 * (y + 13)) + (y + 11) * .15
        z_ = .5 * noise.fractal(Vector((x * .13, y * .13, 3)), 1, 2, 5); v1 = noise.voronoi(Vector((x * .32, y * .32, 0)))[0]; z_ += .3 * min(v1[1] - v1[0], .35)
        weg = abs(x - 1.6 - (y) * .15); z_ += .035 * max(weg - 4, 0) ** 1.35; d_ = math.hypot(x - 1.65, y); z_ = z_ * min(1, d_ / 3 + .1) + .62 * math.exp(-(d_ / 1.9) ** 4) - .15; ec.append((x, y, z_))
fl = [(j * (nx_ + 1) + i, j * (nx_ + 1) + i + 1, (j + 1) * (nx_ + 1) + i + 1, (j + 1) * (nx_ + 1) + i) for j in range(ny_) for i in range(nx_)]
ding('Boden', ec, fl, BODEN, True)
for i in range(120):
    y = R.uniform(-9, 34); seite = R.choice([-1, 1]); x = 1.65 + y * .15 + seite * R.uniform(2.6, 4.5 + (y + 11) * .55); brocken((x, y, .05), R.uniform(.08, .5), 300 + i, stufen=4)
# Kristalle
for cx, cy, s_ in ((-5.2, 3, 1), (-7.6, 9, 1.6), (9.8, 6.5, 1.5), (7.4, 1.0, .75), (-3.4, 17, 1.7), (16, 22, 2.6), (-14, 27, 3)):
    for k in range(R.randint(5, 8)):
        h_ = s_ * R.uniform(.45, 1.35); ra = h_ * .13; ec = [(ra * math.cos(i * math.pi / 3), ra * math.sin(i * math.pi / 3), z_) for z_ in (0, h_ * .75) for i in range(6)] + [(0, 0, h_)]
        ob = ding('Kristall', ec, [(i, (i + 1) % 6, (i + 1) % 6 + 6, i + 6) for i in range(6)] + [(i + 6, (i + 1) % 6 + 6, 12) for i in range(6)], bpy.data.materials.get('Kristall') or None or FELS)
        ob.location = (cx + R.gauss(0, .22 * s_), cy + R.gauss(0, .22 * s_), .1); ob.rotation_euler = (R.gauss(0, .38), R.gauss(0, .38), R.uniform(0, 6)); ob['k'] = 1
m, n, o = stoff('Kristall'); p = knoten(n, 'ShaderNodeBsdfPrincipled', Base_Color=rgb('#d9481a'), Roughness=.08); p.inputs['Emission Color'].default_value = rgb('#ff4a12'); fr = knoten(n, 'ShaderNodeLayerWeight', Blend=.35); r_ = knoten(n, 'ShaderNodeMapRange'); r_.inputs[3].default_value = .12; r_.inputs[4].default_value = 4; n.links.new(fr.outputs['Fresnel'], r_.inputs[0]); n.links.new(r_.outputs[0], p.inputs['Emission Strength']); n.links.new(p.outputs[0], o.inputs[0])
for ob in C.objects:
    if 'k' in ob: ob.data.materials[0] = m

# ---- Blitze
def blitz(a, b, streu, dicke, m, tiefe=7, aeste=2):
    p = [Vector(a), Vector(b)]; s_ = streu
    for _ in range(tiefe):
        q_ = [p[0]]
        for u, v_ in zip(p, p[1:]): q_ += [(u + v_) / 2 + Vector([R.gauss(0, s_) for _ in range(3)]), v_]
        p = q_; s_ *= .52
    c = bpy.data.curves.new('Blitz', 'CURVE'); c.dimensions = '3D'; c.bevel_depth = dicke; sp = c.splines.new('POLY'); sp.points.add(len(p) - 1)
    for i, v_ in enumerate(p): sp.points[i].co = (*v_, 1); sp.points[i].radius = 1 - .75 * i / len(p)
    ob = bpy.data.objects.new('Blitz', c); C.objects.link(ob); c.materials.append(m)
    for _ in range(aeste):
        i = R.randrange(len(p) // 5, len(p) * 4 // 5); r_ = (p[-1] - p[0]); blitz(p[i], p[i] + r_ * R.uniform(.2, .4) + Vector([R.gauss(0, r_.length * .16) for _ in range(3)]), streu * .4, dicke * .5, m, tiefe - 2, 0)
HB, HO = leucht('Blitz', '#a45cff', 34), leucht('BlitzO', '#ff7a3a', 30)
ring = lambda g_, r_=RAD + 2.6: MITTE + Vector((r_ * math.cos(math.radians(g_)), -1.3, r_ * math.sin(math.radians(g_))))
for g_, ziel, m_ in ((160, (-17, 41, 19), HB), (125, (-6, 50, 34), HO), (28, (30, 42, 24), HB), (62, (22, 50, 36), HB), (200, (-10, 36, 4), HO), (-12, (27, 36, 3.5), HO)): blitz(ring(g_), ziel, 1.1, .04, m_)

# ---- Der Kämpfer, von hinten
RUEST, TUCH = metall('Ruestung', '#2c2a38', .3), None
m, n, o = stoff('Tuch'); p = knoten(n, 'ShaderNodeBsdfPrincipled', Base_Color=rgb('#6a1420'), Roughness=.8); p.inputs['Sheen Weight'].default_value = .6; n.links.new(p.outputs[0], o.inputs[0]); TUCH = m
import bmesh
FIG = bpy.data.objects.new('Figur', None); C.objects.link(FIG)
def haut(name, punkte, kanten, m, glatt=2):
    me = bpy.data.meshes.new(name); me.from_pydata([p[:3] for p in punkte], kanten, []); ob = bpy.data.objects.new(name, me); C.objects.link(ob); ob.parent = FIG
    k = ob.modifiers.new('h', 'SKIN'); s_ = ob.modifiers.new('s', 'SUBSURF'); s_.levels = s_.render_levels = glatt
    for i, p in enumerate(punkte): me.skin_vertices[0].data[i].radius = (p[3], p[4] if len(p) > 4 else p[3])
    me.skin_vertices[0].data[0].use_root = True; me.materials.append(m); return ob
def kugel(ort, gr, m, dreh=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1); ob = bpy.context.object; ob.scale = gr; ob.location = ort; ob.rotation_euler = dreh; ob.parent = FIG; ob.data.materials.append(m); ob.data.polygons.foreach_set('use_smooth', [True] * len(ob.data.polygons)); return ob
# x rechts, y nach vorn (vom Betrachter weg), z hoch
haut('Leib', [(0, 0, .98, .15, .11), (0, .01, 1.15, .13, .10), (0, .02, 1.35, .19, .13), (0, .01, 1.5, .17, .11), (0, .01, 1.58, .085), (0, .02, 1.66, .075)], [(i, i + 1) for i in range(5)], RUEST)
haut('BeinL', [(-.10, 0, .98, .135), (-.2, .07, .56, .105), (-.27, .0, .14, .082), (-.29, .16, .05, .082)], [(0, 1), (1, 2), (2, 3)], RUEST)
haut('BeinR', [(.10, 0, .98, .135), (.21, .03, .55, .105), (.30, -.10, .14, .082), (.34, .04, .05, .082)], [(0, 1), (1, 2), (2, 3)], RUEST)
haut('ArmL', [(-.21, 0, 1.49, .075), (-.36, -.02, 1.24, .078), (-.40, .10, 1.0, .066), (-.40, .14, .92, .05)], [(0, 1), (1, 2), (2, 3)], RUEST)
haut('ArmR', [(.21, 0, 1.49, .075), (.40, -.03, 1.27, .078), (.55, .06, 1.06, .066), (.58, .08, .99, .05)], [(0, 1), (1, 2), (2, 3)], RUEST)
kugel((0, .03, 1.765), (.118, .135, .145), RUEST); kugel((-.27, 0, 1.53), (.14, .13, .095), HELL, (0, -.45, 0)); kugel((.27, 0, 1.53), (.14, .13, .095), HELL, (0, .45, 0))
kugel((-.205, .06, .57), (.085, .09, .1), HELL); kugel((.215, .02, .56), (.085, .09, .1), HELL)
for s_ in (-1, 1): haut('Horn', [(s_ * .09, .02, 1.82, .045), (s_ * .2, .0, 1.86, .036), (s_ * .265, -.02, 1.96, .024), (s_ * .245, -.02, 2.08, .006)], [(0, 1), (1, 2), (2, 3)], HELL)
haut('Guertel', [(-.16, 0, 1.0, .05, .1), (.16, 0, 1.0, .05, .1)], [(0, 1)], HELL, 1)
# Umhang im Wind nach links
ec, NU, NV = [], 40, 60
for j in range(NV + 1):
    v_ = j / NV
    for i in range(NU + 1):
        u = i / NU - .5; breit = .40 + .62 * v_ ** 1.1; wind = -.62 * v_ ** 1.8
        falte = .055 * v_ ** .7 * math.sin(u * 26 + 3 * v_) + .03 * v_ * math.sin(u * 47 + 5); saum = .06 * math.sin(u * 19) + .05 * math.sin(u * 41)
        ec.append((u * breit + wind, -.15 - .20 * v_ - .16 * math.sin(v_ * 3) * (1 - 2 * abs(u)) + falte, 1.56 - 1.28 * v_ + .16 * v_ ** 2 * (-u * 1.6) + .22 * max(v_ - .5, 0) * (.5 - u) + saum * max(v_ - .8, 0) * 3))
um = ding('Umhang', ec, [(j * (NU + 1) + i, j * (NU + 1) + i + 1, (j + 1) * (NU + 1) + i + 1, (j + 1) * (NU + 1) + i) for j in range(NV) for i in range(NU)], TUCH, True); um.parent = FIG
k = um.modifiers.new('d', 'SOLIDIFY'); k.thickness = .012
# Schwert: leuchtende Klinge schräg nach unten rechts
def leiste(a, b, br, di, m, spitz=.0):
    a, b = Vector(a), Vector(b); l_ = b - a; q_ = l_.to_track_quat('Z', 'Y'); h_ = l_.length
    ec = [q_ @ Vector(v_) + a for v_ in ((-br, 0, 0), (0, -di, 0), (br, 0, 0), (0, di, 0), (-br * .8, 0, h_ * .88), (0, -di * .8, h_ * .88), (br * .8, 0, h_ * .88), (0, di * .8, h_ * .88), (0, 0, h_))]
    ob = ding('Leiste', ec, [(3, 2, 1, 0)] + [(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)] + [(i + 4, (i + 1) % 4 + 4, 8) for i in range(4)], m); ob.parent = FIG; return ob
KL = leucht('Klinge', '#ff8a3c', 30); leiste((.60, .09, .95), (1.10, .16, .02), .045, .014, KL); leiste((.605, .09, .95), (.52, .08, 1.12), .02, .02, HELL); leiste((.49, .09, .90), (.71, .09, 1.0), .022, .022, HELL)
FIG.location = (1.65, 0, .47); FIG.scale = (1.12,) * 3; FIG.rotation_euler = (0, 0, -.12)

# ---- Drache vor dem Wirbel
HAUT = metall('Schuppen', '#1b1626', .45); DR = bpy.data.objects.new('Drache', None); C.objects.link(DR); FIG_, FIG = FIG, DR
haut('Rumpf', [(-5.6, .5, -1.0, .03), (-4.7, .3, -1.5, .06), (-3.6, .1, -1.5, .11), (-2.5, 0, -1.05, .18), (-1.5, 0, -.5, .28), (-.5, 0, -.05, .42), (.4, 0, .25, .46), (1.05, 0, .62, .28), (1.45, 0, 1.12, .19), (1.8, 0, 1.55, .16), (2.25, 0, 1.68, .17), (2.65, 0, 1.52, .11), (3.0, 0, 1.36, .06)], [(i, i + 1) for i in range(12)], HAUT)
haut('Kiefer', [(2.2, 0, 1.58, .09), (2.6, 0, 1.3, .06), (2.88, 0, 1.12, .035)], [(0, 1), (1, 2)], HAUT)
for s_ in (-1, 1):
    haut('Horn', [(2.15, s_ * .08, 1.78, .06), (1.85, s_ * .2, 2.0, .04), (1.45, s_ * .26, 2.05, .012)], [(0, 1), (1, 2)], HAUT)
    haut('Bein', [(-.7, s_ * .25, -.2, .2), (-1.0, s_ * .35, -.75, .12), (-1.5, s_ * .35, -.8, .07), (-1.75, s_ * .35, -1.05, .05)], [(0, 1), (1, 2), (2, 3)], HAUT); haut('Arm', [(.7, s_ * .25, .15, .14), (.95, s_ * .35, -.35, .08), (.6, s_ * .35, -.6, .05)], [(0, 1), (1, 2)], HAUT)
for i in range(16):
    f_ = i / 15; q_ = [(-4.2, -1.45), (-2.5, -.9), (-.5, .33), (1.0, .95), (1.7, 1.75)]; g_ = f_ * 3.999; u = int(g_); x_ = q_[u][0] + (q_[u + 1][0] - q_[u][0]) * (g_ - u); z_ = q_[u][1] + (q_[u + 1][1] - q_[u][1]) * (g_ - u); h_ = .16 + .22 * math.sin(f_ * 3.1); ding('Zacke', [(x_ - .14, 0, z_ - .08), (x_ + .16, 0, z_ + .02), (x_ - .16, 0, z_ + h_), (x_, -.05, z_), (x_, .05, z_)], [(0, 3, 2), (3, 1, 2), (0, 2, 4), (4, 2, 1)], HAUT).parent = DR
m, n, o = stoff('Flughaut'); d_ = knoten(n, 'ShaderNodeBsdfDiffuse', Color=rgb('#1a0a1c')); tr = knoten(n, 'ShaderNodeBsdfTranslucent', Color=rgb('#8a2038')); mx = n.nodes.new('ShaderNodeMixShader'); mx.inputs[0].default_value = .4; n.links.new(d_.outputs[0], mx.inputs[1]); n.links.new(tr.outputs[0], mx.inputs[2]); n.links.new(mx.outputs[0], o.inputs[0]); FLUG = m
def fluegel(wurzel, ell, hand, spitzen, ende):
    W_ = Vector(hand); kn = [Vector(p) for p in spitzen] + [Vector(ende)]
    haut('Knochen', [(*wurzel, .17), (*ell, .11), (*hand, .08)], [(0, 1), (1, 2)], HAUT)
    for s_ in spitzen: mi_ = (W_ + Vector(s_)) / 2 + (W_ - Vector(ell)).normalized() * .18; haut('Finger', [(*hand, .055), (*mi_, .038), (*s_, .012)], [(0, 1), (1, 2)], HAUT)
    haut('Kralle', [(*hand, .06), (W_.x + .12, W_.y, W_.z + .3, .012)], [(0, 1)], HAUT)
    for a_, b_ in zip(kn, kn[1:]):
        ursprung = W_; rand = []
        for i in range(13): u = i / 12; p = a_.lerp(b_, u); rand.append(p.lerp(ursprung, .26 * math.sin(math.pi * u)))
        z__ = [ursprung] if b_ != kn[-1] else [Vector(wurzel), Vector(ell), ursprung]; ding('Haut', [*z__, *rand], [tuple([*range(len(z__))] + [len(z__) + i for i in range(13)])] if len(z__) == 1 else [(1, 2, *range(3, 10)), (0, 1, *range(9, 16))], FLUG).parent = DR
fluegel((.45, -.3, .5), (-.35, -1.0, 1.75), (.1, -1.5, 3.05), [(-.7, -2.0, 5.3), (-2.3, -1.9, 4.6), (-3.5, -1.6, 3.2), (-3.4, -1.1, 1.6)], (-1.5, -.2, -.25))
fluegel((.5, .3, .55), (1.0, 1.0, 1.95), (1.75, 1.5, 3.2), [(3.7, 2.0, 5.3), (4.0, 1.9, 3.95), (3.15, 1.6, 2.75)], (.75, .3, .6))
DR.location = MITTE + Vector((-6.4, -13, 2.6)); DR.scale = (1.22,) * 3; DR.rotation_euler = (0, -.16, .1); FIG = FIG_

# ---- Funken in der Luft
ob0 = None
for i in range(260):
    y = R.uniform(-7, 34); x = 1.6 + .15 * y + R.gauss(0, 3 + (y + 11) * .32); z_ = R.uniform(.2, 3 + (y + 11) * .42); r_ = R.uniform(.004, .013) * (1 + (y + 11) * .055)
    if ob0 is None: bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1); ob0 = bpy.context.object; ob0.data.materials.append(GLUT); ob = ob0
    else: ob = bpy.data.objects.new('Funke', ob0.data); C.objects.link(ob)
    ob.location = (x, y, z_); ob.scale = (r_, r_, r_ * R.uniform(1, 3.2)); ob.rotation_euler = (R.uniform(-.8, .8), R.uniform(-.8, .8), 0)

# ---- Licht, Kamera
def flaeche(ort, ziel, gr, farbe, watt):
    l_ = bpy.data.lights.new('L', 'AREA'); l_.size = gr; l_.color = rgb(farbe)[:3]; l_.energy = watt; ob = bpy.data.objects.new('L', l_); C.objects.link(ob); ob.location = ort; ob.rotation_euler = (Vector(ziel) - Vector(ort)).to_track_quat('-Z', 'Y').to_euler(); ob.visible_camera = False; ob.visible_glossy = False
flaeche((-26, 6, 30), (0, 40, 8), 14, '#7a5cff', 52000); flaeche((40, 0, 26), (14, 44, 10), 14, '#ff5fb0', 46000); flaeche((-4, -8, 6), (1.6, 0, 1.4), 3, '#8a78ff', 170); flaeche((8, 24, 34), MITTE, 9, '#ff9a6a', 20000)
k = bpy.data.cameras.new('K'); k.lens = 27; ka = bpy.data.objects.new('K', k); C.objects.link(ka); S.camera = ka; ka.location = (0, -10.5, .95); ka.rotation_euler = (math.radians(90 + 9.5), 0, math.radians(-3)); k.clip_end = 500

# ---- Berechnen: Dunst nach Entfernung, Lichthöfe
S.render.engine = 'CYCLES'; S.cycles.samples = PROBEN; S.cycles.use_adaptive_sampling = True; S.cycles.adaptive_threshold = .02; S.cycles.use_denoising = True; S.cycles.denoiser = 'OPENIMAGEDENOISE'; S.cycles.max_bounces = 5; S.cycles.sample_clamp_indirect = 6
S.render.resolution_x = B; S.render.resolution_y = B * 5 // 8; S.render.resolution_percentage = 100
TEIL = sys.argv[5] if len(sys.argv) > 5 else ''
if len(sys.argv) > 4 and sys.argv[4] != '-': S.render.use_border = True; S.render.border_min_x, S.render.border_max_x, S.render.border_min_y, S.render.border_max_y = map(float, sys.argv[4].split(','))
S.render.use_persistent_data = False
S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Punchy'; S.view_settings.exposure = .15
VL = bpy.context.view_layer; VL.use_pass_mist = True; W.mist_settings.start = 14; W.mist_settings.depth = 130; W.mist_settings.falloff = 'LINEAR'
S.use_nodes = True; n = S.node_tree; n.nodes.clear(); L = n.links.new; rl = n.nodes.new('CompositorNodeRLayers'); co = n.nodes.new('CompositorNodeComposite')
S.render.film_transparent = True; H = bpy.data.scenes.new('Himmel'); H.world = W; H.camera = ka; H.collection.objects.link(ka); H.render.engine = 'CYCLES'; H.cycles.samples = 16; H.cycles.use_denoising = False
for a_ in ('resolution_x', 'resolution_y', 'resolution_percentage'): setattr(H.render, a_, getattr(S.render, a_))
hi = n.nodes.new('CompositorNodeRLayers'); hi.scene = H
mr = n.nodes.new('CompositorNodeMath'); mr.operation = 'MULTIPLY'; mr.inputs[1].default_value = .8; L(rl.outputs['Mist'], mr.inputs[0])
fa = n.nodes.new('CompositorNodeSetAlpha'); fa.mode = 'APPLY'; fa.inputs[0].default_value = rgb('#54267e'); L(rl.outputs['Alpha'], fa.inputs[1])
mi = n.nodes.new('CompositorNodeMixRGB'); L(mr.outputs[0], mi.inputs[0]); L(rl.outputs[0], mi.inputs[1]); L(fa.outputs[0], mi.inputs[2])
ue = n.nodes.new('CompositorNodeAlphaOver'); L(hi.outputs[0], ue.inputs[1]); L(mi.outputs[0], ue.inputs[2])
sa = n.nodes.new('CompositorNodeHueSat'); sa.inputs['Saturation'].default_value = 1.18; L(ue.outputs[0], sa.inputs[0]); mi = sa
gl = n.nodes.new('CompositorNodeGlare'); gl.glare_type = 'FOG_GLOW'; gl.quality = 'HIGH'; gl.threshold = 1.1; gl.size = 9; gl.mix = -.72; L(mi.outputs[0], gl.inputs[0])
L(gl.outputs[0], co.inputs[0])
echse = {DR, *DR.children_recursive}
if TEIL == 'ohne':
    for ob in echse: ob.hide_render = True
if TEIL == 'drache':
    for ob in C.objects: ob.visible_camera = ob in echse
    n.links.remove(sa.inputs['Image'].links[0]); L(ue.inputs[2].links[0].from_socket, sa.inputs['Image']); L(sa.outputs[0], co.inputs[0]); S.render.image_settings.color_mode = 'RGBA'
S.render.image_settings.file_format = 'PNG'; S.render.image_settings.color_depth = '16'; S.render.filepath = AUS; bpy.ops.render.render(write_still=True)
