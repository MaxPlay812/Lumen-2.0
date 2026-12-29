"""Generate compact display addresses from KiCad audit output."""
from pathlib import Path
import csv,sys
root=Path(__file__).resolve().parent
board=root.parents[1]/'hardware/RGB/day'
rows=list(csv.DictReader((board/'mapping.csv').open()))
header=['// Generated from RGB24.kicad_pcb by audit.py and generate.py.',
        '#pragma once','#include <stdint.h>','namespace rgb24 {',
        'struct Address {uint8_t x,y,bank,sw,cs;};',
        'inline constexpr Address map[]={']
used=set()
points=set()
for n,r in enumerate(rows,1):
    assert r['ref']==f'D{n}'
    x,y=[float(r[k])/1.25+10 for k in ('x_mm','y_mm')]
    assert x.is_integer() and y.is_integer() and (x,y) not in points
    points.add((x,y))
    bank='ABC'.index(r['SW'][0])
    sw=int(r['SW'][3:])-1
    cs=int(r['R'][3:])-1
    assert 0<=sw<12 and 0<=cs<=30 and cs%3==0
    for i,k in enumerate('RGB'):
        assert r[k]==r['SW'][0]+'CS'+str(cs+i+1)
        assert (bank,sw,cs+i) not in used
        used.add((bank,sw,cs+i))
    header.append(f'    {{{int(x)},{int(y)},{bank},{sw},{cs}}},')
assert len(used)==1023 and len(points)==341
target=root/'addresses.hpp'
data='\n'.join(header+['};','}'])+'\n'
if '--check' in sys.argv:
    if data!=target.read_text(): raise SystemExit('PCB map changed')
else: target.write_text(data)
