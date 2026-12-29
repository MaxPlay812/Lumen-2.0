"""Vector review views from triangulated solids and a central section."""
import cadquery as cq

def render(root,objects):
    svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1260" height="920" viewBox="0 0 1260 920"><rect width="100%" height="100%" fill="#101D2D"/><g font-family="Arial,sans-serif" fill="#EBF4FB">']
    def label(x,y,t,size=16):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}">{t}</text>')
    def paint(shape,color,project):
        vertices,faces=shape.tessellate(.045,.15)
        points=[project(v.x,v.y,v.z) for v in vertices]
        paths=[]
        for a,b,c in faces:
            x,y=points[a]
            u,v=points[b]
            w,t=points[c]
            if (u-x)*(t-y)-(w-x)*(v-y)<-1e-5:
                paths.append(f'M{x:.1f},{y:.1f}L{u:.1f},{v:.1f} {w:.1f},{t:.1f}Z')
        svg.append(f'<path fill="#{color}" stroke="#{color}" stroke-width=".35" d="{"".join(paths)}"/>')
    label(38,48,'LUMEN    /    RGB24 · 341',28)
    label(38,79,'Сборка по слоям · условные корпуса')
    label(620,48,'Разрез по центру платы   /   мм',24)
    slab=cq.Solid.makeBox(40,.02,20,cq.Vector(-20,-.01,-1))
    for name,s,b,color,stage in sorted(objects,key=lambda item:(item[4],item[2].zmin)):
        paint(s,color,lambda x,y,z:(240+10.5*x,826-2.7*y-4*z-stage*89))
        if b.ymin<0<b.ymax:
            paint(s.intersect(slab),color,lambda x,y,z:(922+15*x,345-15*z))
    for i,line in enumerate(['Корпус','Ячейка','Выводы','Плата','Рассеиватель','Стекло','Обод','Винты']):
        label(466,814-101*i,line,15)
    for i,line in enumerate(['Ø38,4 по корпусу · световой проём Ø27,2',
         '14,60 до обода · 15,05 с головками · плата Ø27,6 × 0,8',
         'Стекло 0,80 · опаловая вставка 0,40 · воздух ≥0,12',
         'LED с припоем ≤0,63 по модели · плата от z = 11,20',
         'Макет Ø30 × 6,5 · резерв Ø31 × 7,3 · дно 1,00']):
        label(625,385+26*i,line)
    label(620,555,'Оборот   /   со стороны аккумулятора',21)
    for name,s,b,color,stage in sorted(objects,key=lambda item:-item[2].zmax):
        if stage==3 and b.zmin<=11.2:
            paint(s,color,lambda x,y,z:(803-9.3*x,741-9.3*y))
    for i,line in enumerate(['Оранжевый — U5','J1 → D342 → U5','J2 → GND','J3 / J4 — ячейка','J5 / J6 — NTC','4 слоя HDI']):
        label(995,640+32*i,line)
    (root/'views.svg').write_text(''.join(svg)+'</g></svg>')
