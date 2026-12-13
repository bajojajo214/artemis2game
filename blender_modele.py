"""Generowanie edytowalnej sceny Blender i siatek do gry.
blender -b --factory-startup --python-exit-code 1 --python blender_modele.py
"""
from pathlib import Path
import math
from math import sin, cos, pi
import bpy
import bmesh
import numpy as np
from mathutils import Vector

folder = Path(__file__).resolve().parent
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.unit_settings.system = 'METRIC'
sc.render.engine = 'CYCLES'
sc.render.resolution_x = 1600
sc.render.resolution_y = 1000
colors = dict(white=(.925,.95,.98), navy=(.038,.12,.275), black=(.064,.078,.10),
              glass=(.037,.117,.18), orange=(1.,.39,.056), rubber=(.045,.055,.06),
              rim=(.69,.75,.80), head=(.87,.96,1.), red=(.95,.044,.035), tail=(.29,.018,.02),
              suit=(.944,.367,.047), grey=(.26,.32,.38), teal=(.14,.86,.96))
materials={}
for tag,col in colors.items():
    mat = bpy.data.materials.new(tag)
    mat.diffuse_color = (*(x**2.2 for x in col),1.)
    mat.metallic = .72 if tag in ('rim','glass') else .09
    mat.roughness = .17 if tag in ('glass','white') else .42
    materials[tag]=mat
group='van'
collections={}
origins = dict(van=(0,0,0),wheel=(3,0,0),pack=(-3,0,0),helmet=(-3,0,1.1))
def vec(x,y,z):
    return (x,-z,y)

def create(name, mesh, col, bevel=0, smooth=False):
    if group not in collections:
        collections[group]=bpy.data.collections.new(group)
        sc.collection.children.link(collections[group])
    obj=bpy.data.objects.new(name,mesh)
    collections[group].objects.link(obj)
    obj.location=origins[group]
    mesh.materials.append(materials[col])
    obj["part"]=group
    if mesh.__class__==bpy.types.Mesh:
        if smooth:
            for poly in mesh.polygons:poly.use_smooth=True
        if bevel:
            mod=obj.modifiers.new("Zaokrąglenia","BEVEL")
            mod.width=bevel
            mod.segments=4 if bevel>.025 else 2
            mod.limit_method='ANGLE'
            mod.angle_limit=.3
            mod.harden_normals=True
            obj.modifiers.new("Normalne","WEIGHTED_NORMAL")
    return obj

def extrude(name,pts,axis,mid,depth,col,b=0.):
    coords=[]
    for sign in (-1,1):
        for a,c in pts:
            v=[a,c]
            v.insert(axis,mid+sign*depth/2)
            coords.append(vec(*v))
    n=len(pts)
    faces=[tuple(range(n)),tuple(reversed(range(n,n*2)))]
    for i in range(n):
        j=(i+1)%n
        faces.append((i,j,n+j,n+i))
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(coords,[],faces)
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    return create(name,mesh,col,b)

def box(name,x,y,z,w,h,l,col,b=0.,angle=0.):
    pts=[(y+a*cos(angle)-c*sin(angle),z+a*sin(angle)+c*cos(angle))
         for a,c in ((-h/2,-l/2),(h/2,-l/2),(h/2,l/2),(-h/2,l/2))]
    return extrude(name,pts,0,x,w,col,b)

def circle(name,x,y,z,r,width,col,b=0.):
    return extrude(name,[(y+r*cos(i*pi/24),z+r*sin(i*pi/24)) for i in range(48)],0,x,width,col,b)

def text3d(msg,pos,col,size,side):
    curve=bpy.data.curves.new('Napis',type='FONT')
    curve.body=msg
    curve.size=size
    curve.align_x='CENTER'
    curve.align_y='CENTER'
    curve.extrude=.002
    o=create(msg,curve,col)
    o.location=vec(*pos)
    o.rotation_euler=(pi/2,0,pi/2*side)

# Przekrój z wnękami nadkolowymi, belką podłogową i pochylonym przodem.
profile=[(.48,-3.22),(2.47,-3.22),(2.77,-2.98),(2.83,-2.5),(2.83,1.72),
         (2.68,2.13),(1.57,2.82),(1.46,3.2),(1.25,3.37),(.48,3.37)]
for z in (2.08,-2.1):
    profile += [(.48,z+.705)]+[(.55+.705*sin(a*pi/12),z+.705*cos(a*pi/12)) for a in range(13)]+[(.48,z-.705)]
extrude("Nadwozie",profile,0,0,2.58,"white",.098)
box("Podwozie",0,.54,0,1.93,.36,6.26,"black",.09)
box("Panorama",0,2.156,2.494,2.31,1.276,.084,"glass",.041,-.558)
box("Daszek",0,2.762,1.887,2.46,.092,.35,"navy",.035,-.26)
box("Przedni pas",0,1.091,3.345,2.494,.48,.137,"navy",.064)
box("Zderzak",0,.607,3.245,2.58,.266,.35,"black",.098)
box("Wlot powietrza",0,.925,3.408,1.121,.43,.09,"black",.036)
for j in range(4):
    box("Kratka",0,.78+j*.095,3.467,1.04,.022,.03,"rim",.008)
box("Tylny zderzak",0,.58,-3.189,2.53,.27,.249,"black",.082)
box("Tylne szyby",0,2.052,-3.216,2.36,.903,.102,"glass",.044)
box("Pas z tyłu",0,1.39,-3.247,2.39,.295,.06,"navy",.019)
box("Światła stop",0,2.592,-3.145,1.07,.052,.045,"red",.015)
box("Łączenie drzwi",0,1.629,-3.269,.031,1.86,.02,"black")
box("Tablica",0,1.021,-3.233,.72,.26,.04,"navy",.016)
box("Klimatyzacja",0,2.905,-.73,1.58,.177,2.1,"white",.084)
for i in range(5):
    box("Wentylacja",0,2.996,-1.34+.17*i,1.18,.013,.072,"grey",.005)
for side in (-1,1):
    x=side*1.29
    box("Słupek tylny",side*1.094,1.31,-3.247,.288,.83,.08,"tail",.038)
    for i in range(3):
        box("LED czerwony",side*1.094,1.05+i*.222,-3.299,.205,.135,.045,"red",.021)
    box("Reflektor LED",side*.906,1.189,3.428,.535,.115,.076,"head",.036)
    box("Kierunkowskaz",side*1.151,1.035,3.428,.062,.27,.065,"orange",.02)
    box("Światło przeciwmgłowe",side*.874,.669,3.419,.28,.05,.03,"head",.011)
    box("Listwa progowa",x,.583,.0,.13,.185,2.736,"black",.046)
    for z in (-2.10,2.08):
        for j in range(14):
            a=pi*(j+.5)/14
            box("Nadkole",x,.55+.683*sin(a),z+.683*cos(a),.101,.172,.074,"black",.012,-a)
        circle("Wnęka koła",side*1.022,.559,z,.689,.077,"black",.012)
    for z,l in ((-2.309,1.245),(-.945,1.365),(.512,1.42)):
        box("Okno pasażera",x,2.106,z,.077,.851,l,"black",.036)
        box("Szyba boczna",side*1.335,2.106,z,.02,.755,l-.094,"glass",.009)
    extrude("Kabina",[(1.684,1.275),(2.53,1.275),(2.53,2.02),(1.684,2.566)],0,x,.091,"glass",.034)
    box("Grafika granatowa",x,1.45,-.16,.041,.278,5.784,"navy",.014)
    box("Linia pomarańczowa",x,1.268,.012,.042,.058,5.59,"orange",.01)
    for z in (-1.634,1.25):
        box("Drzwi",x,1.512,z,.03,1.838,.023,"grey",.007)
        box("Klamka",side*1.342,1.61,z+.248,.086,.061,.305,"black",.016)
    box("Lusterko",side*1.516,1.993,2.254,.202,.415,.319,"navy",.065)
    box("Ramię",side*1.396,1.876,2.254,.26,.068,.102,"black",.026)
    box("Szkło",side*1.516,1.993,2.095,.157,.29,.03,"rim",.013)
    box("Reling",side*.94,2.859,-.52,.083,.086,4.528,"grey",.024)
    text3d("O R I O N",(side*1.319,1.453,-.13),"white",.249,side)
    text3d("CREW    /    02",(side*1.31,.951,-.09),"navy",.177,side)
    for z in (-2.93,2.966):
        box("Światło obrysowe",x,.789,z,.073,.083,.172,"orange",.024)
group="wheel"
circle("Opona",0,0,0,.55,.336,"rubber",.069)
circle("Kołnierz",.155,0,0,.363,.067,"rim",.025)
circle("Tarcza",.18,0,0,.317,.057,"black",.019)
circle("Piasta",.213,0,0,.119,.078,"navy",.025)
for i in range(9):
    a=2*pi*i/9
    box("Szprycha",.207,.206*cos(a),.206*sin(a),.055,.248,.055,"rim",.014,a+.18)
    circle("Śruba",.25,.079*cos(a),.079*sin(a),.017,.02,"rim",.003)
for i in range(36):
    a=i*2*pi/36
    box("Bieżnik",0,.544*cos(a),.544*sin(a),.243,.022,.052,"black",.006,a)
group='pack'
box("Plecak",0,0,0,.409,.485,.218,"white",.06)
box("Rama",0,.0,-.093,.361,.418,.064,"navy",.025)
box("Panel",0,.032,-.129,.312,.238,.047,"white",.018)
box("Pas",0,.043,-.155,.313,.039,.014,"orange",.004)
for i in range(4):
    box("Kratka",0,.123-i*.015,-.156,.22,.006,.007,"grey")
for i in range(3):
    box("Diody",-.087+i*.087,-.135,-.128,.054,.012,.014,"teal")
for s in (-1,1):
    box("Zaczep",s*.206,.039,.041,.046,.258,.128,"grey",.017)
group='helmet'
for side in (-1,1):
    circle("Zawias",.157*side,.0,-.012,.084,.061,"navy",.011)
    circle("Obudowa",.181*side,.0,-.012,.068,.035,"white",.009)
    circle("Zaślepka",.201*side,.0,-.012,.039,.01,"orange",.003)
box("Uszczelka",0,.116,-.053,.212,.074,.164,"navy",.036)
box("Lampa",0,.125,-.036,.117,.072,.191,"white",.026)
box("Szkło lampy",0,.126,.06,.085,.037,.006,"head",.002)

# Ewaluacja modyfikatorów i grupowanie trójkątów według materiału.
graph=bpy.context.evaluated_depsgraph_get()
graph.update()
chunks={}
for obj in list(sc.objects):
    g=obj['part']
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    tag=obj.data.materials[0].name
    data=chunks.setdefault(g+'_'+tag,[])
    for tri in mesh.loop_triangles:
        for i,k in enumerate(tri.vertices):
            v=evaluated.matrix_world @ mesh.vertices[k].co - Vector(origins[g])
            n=evaluated.matrix_world.to_3x3() @ Vector(tri.split_normals[i])
            data.append((v.x,v.z,-v.y,n.x,n.z,-n.y))
    evaluated.to_mesh_clear()
np.savez_compressed(folder/'orion.npz', **{name:np.array(v,np.float32) for name,v in chunks.items()})
print("Eksport:",len(chunks),"siatek,",sum(len(v) for v in chunks.values())//3,"trójkątów")
# Kopie kół w scenie roboczej. W grze są animowane niezależnie.
for s in (-1,1):
    for z in (-2.10,2.08):
        inst=bpy.data.objects.new("Koło",None)
        inst.instance_type='COLLECTION'
        inst.instance_collection=collections['wheel']
        inst.scale.x=s
        inst.location=vec(s*(1.206-3),.55,z)
        collections['van'].objects.link(inst)
sc.world=bpy.data.worlds.new("Studio")
sc.world.color=(.5,.57,.67)
bpy.ops.object.light_add(type='AREA',location=(4,1,7))
bpy.context.object.data.energy=900
bpy.context.object.data.size=6
bpy.ops.object.camera_add(location=(10,-6,5))
cam=bpy.context.object
cam.rotation_euler=(Vector((0,0,1.42))-cam.location).to_track_quat('-Z','Y').to_euler()
sc.camera=cam
bpy.ops.wm.save_as_mainfile(filepath=str(folder/'Orion.blend'),compress=True)
