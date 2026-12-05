"""Representative top-down shot samples, shared by the scene and minimap.
This companion can be imported without Blender. Coordinates are metres.
"""
from kit.minimap import SceneLayout
import math

def make_layout():
    l=SceneLayout('LIARS HICCUPS',bounds=(-40,45,-35,35),horizon_radius=82)
    l.roads=[('Main street',4,0,80,7),('Bridge deck',28,0,8,6)]
    l.rivers=[('River',28,0,16,160)]
    l.buildings=[('Bakery',-25,-7,10,4,'#b35346'),('School',-10,-7,10,4,'#a74236'),('Blue house',1,-8.5,5,4,'#4391a5'),('Orange house',10,-8.5,5,4,'#d98b4f'),('Rose house',2,8.5,5,4,'#c57a7a'),('Green house',11,8.5,5,4,'#83ab61')]
    for j in range(36):
        a=math.tau*j/36;radius=62+(j%3)*2;x=radius*math.cos(a);y=radius*math.sin(a)
        if 18<x<38 and abs(y)>40:continue
        l.buildings.append((f'{"Shop" if j%9==0 else "House"} {j+1}',x,y,5,4,['#c76355','#599ab9','#c5a453','#8c78ad','#75a97a','#d99b71'][j%6]))
    l.trees=[('School tree A',-15,-8.5,.85),('School tree B',-5,-8.5,.85),('Tree A',-1,-7.8,.7),('Tree B',13,-7.8,.7),('Tree C',-1,7.8,.7),('Tree D',14,7.8,.7)]
    for j in range(36):
        a=math.tau*j/36;radius=62+(j%3)*2;x=radius*math.cos(a);y=radius*math.sin(a)
        if 18<x<38 and abs(y)>40:continue
        if j%2==0:l.trees.append((f'Horizon tree {j+1}',x-3*math.sin(a),y+3*math.cos(a),.8))
    # Camera samples mirror selected paths; FOV is the horizontal field in plan.
    l.cameras=[(1,-22.797,1.338,-25,-2,53.70),(2,-22.705,1.044,-25,-2,42.18),(3,-9.987,4.926,-10,1.2,51.48),(4,-8.638,4.929,-8.65,1.2,51.48),(5,7.05,-.65,4.45,2.6,56.11),(6,22.7,-4.6,25.5,.2,48.46),(7,26.833,-3.131,24.2,-.5,42.18),(8,23.397,-2.123,26.5,.3,48.46),(9,17.153,-14.878,28,0,78.58),(10,8.216,-6.2,9.416,.2,64.65),(11,3.476,1.674,5,-1,35.64)]
    l.characters=[(1,'Hero',-25,-2,56,'#df2637'),(2,'Hero',-25,-2,56,'#df2637'),(3,'Hero',-9.2,1.2,155,'#df2637'),(3,'Crush',-10.8,1.2,25,'#36bd38'),(4,'Hero',-9.5,1.2,25,'#df2637'),(4,'Principal',-7.8,1.2,155,'#2a80a8'),(5,'Hero',4.25,2.6,0,'#df2637'),(5,'Kid A',1.4,4.4,-50,'#38b8a0'),(5,'Kid B',2.6,4.4,-50,'#a74cb7'),(5,'Kid C',3.8,4.4,-50,'#dd9e30'),(6,'Mayor',25.5,.2,210,'#273a83'),(6,'Kid A',25,1.8,20,'#bc67a8'),(6,'Kid B',27.3,-.4,140,'#27acb2'),(7,'Hero',24.2,-.5,-40,'#df2637'),(8,'Mayor',26.5,.3,220,'#273a83'),(10,'Mayor',7.82,0,180,'#273a83'),(10,'Crowd A',12.42,.1,180,'#ce5555'),(10,'Crowd B',11.02,.9,180,'#d87562'),(10,'Crowd C',10.32,2.5,180,'#c8425e'),(10,'Crowd D',10.32,-2.3,180,'#bc5f5f'),(11,'Hero',5,-1,120,'#df2637')]
    return l
