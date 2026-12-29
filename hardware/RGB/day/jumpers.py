"""Screen pairs of vias for direct same-side Metric1005 jumper replacements."""
from collections import Counter
from itertools import combinations
from pathlib import Path
import math,sys
import shapely as geo
from zone_area import fields,sex

def get(obj,key):
    return fields(obj,key)[0][1:]

def screen(board,layer):
    court=[]
    for f in fields(board,'footprint'):
        if get(f,'layer')!=[layer]:continue
        x,y=get(f,'at')
        for rect in fields(f,'fp_rect'):
            if not get(rect,'layer')[0].endswith('CrtYd'):continue
            a,b=get(rect,'start')
            c,d=get(rect,'end')
            court.append(geo.box(x+a,y+b,x+c,y+d))
    tracks=[]
    vias=[]
    ends=set()
    for s in fields(board,'segment'):
        if get(s,'layer')!=[layer]:continue
        net=get(s,'net')[0]
        a,b=get(s,'start'),get(s,'end')
        ends.update([(net,*a),(net,*b)])
        tracks.append((net,geo.LineString([a,b]).buffer(.05+get(s,'width')[0]/2)))
    for v in fields(board,'via'):
        if layer in get(v,'layers'):
            vias.append((get(v,'net')[0],*get(v,'at')))
    counts=Counter()
    for a,b in combinations(vias,2):
        if a[0]!=b[0] or a not in ends or b not in ends:continue
        if a[0] in ('/GND','/BAT','/VLED','/VIN','/VIO','/PACK_N','/CELL_N','/RIM_P'):continue
        dx,dy=abs(a[1]-b[1]),abs(a[2]-b[2])
        if abs(max(dx,dy)-.95)>.101 or min(dx,dy)>.101:continue
        counts['pitch']+=1
        x,y=(a[1]+b[1])/2,(a[2]+b[2])/2
        w,h=(.8,.35) if dx>dy else (.35,.8)
        if math.hypot(abs(x-100)+w,abs(y-100)+h)>13.55:continue
        if any(geo.box(x-w,y-h,x+w,y+h).intersects(c) for c in court):continue
        counts['space']+=1
        def land(sign):
            u,v=(x+sign*.475,y) if dx>dy else (x,y+sign*.475)
            r,t=(.25,.275) if dx>dy else (.275,.25)
            return geo.box(u-r,v-t,u+r,v+t)
        pads=geo.union(land(-1),land(1))
        if any(pads.intersects(c) for net,c in tracks if net!=a[0]):continue
        if any(pads.distance(geo.Point(v[1:]))<.225 for v in vias if v not in (a,b)):continue
        counts['candidates']+=1
        print(a,b)
    print(layer,dict(counts))

if __name__=='__main__':
    board=sex.loads(Path(sys.argv[1]).read_text())
    for layer in ('F.Cu','B.Cu'):screen(board,layer)
