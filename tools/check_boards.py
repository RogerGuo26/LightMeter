#!/usr/bin/env python3
"""Check LightMeter interfaces outside ERC/DRC and report via drill intersections."""
from collections import defaultdict
import heapq
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'personal-skills/kicad-efi-pcb/scripts'))
from audit_project import inspect, parse, kids, coords, val


def rotate(point, degrees):
    x, y = point
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return x*c - y*s, x*s + y*c


def index(board):
    result = {}
    for fp in board['footprints']:
        for pad in fp['pads']:
            delta = rotate(pad['local_position_mm'], -fp['rotation_deg'])
            pad['xy'] = tuple(a+b for a, b in zip(fp['position_mm'], delta))
            result.setdefault((fp['reference'], pad['number']), []).append(pad)
    return result


def pad_distance(point, pad):
    """Signed distance to a rect, roundrect or circle in the pad's own axes."""
    x, y = rotate([a-b for a,b in zip(point, pad['xy'])], pad['rotation_deg'])
    w, h = pad['size_mm']
    if pad['shape'] == 'circle':
        return math.hypot(x, y) - w/2
    assert pad['shape'] in ('roundrect', 'rect')
    radius = min(w, h) * pad['roundrect_rratio']
    dx, dy = abs(x)-w/2+radius, abs(y)-h/2+radius
    return math.hypot(max(dx, 0), max(dy, 0)) + min(max(dx, dy), 0) - radius


def supply_paths(board, pads):
    """Planar centerline estimates. No plane shortcuts, pad spreading or barrel length."""
    root = parse((ROOT/'LightMeter.kicad_pcb').read_text())
    graph = defaultdict(list)

    def point(xy, layer):
        return round(xy[0],4), round(xy[1],4), layer

    def link(a, b, length):
        graph[a].append((length,b))
        graph[b].append((length,a))

    for t in kids(root,'segment'):
        if val(t,'net') == '/VBAT':
            a,b = [point(coords(t,k),val(t,'layer')) for k in ('start','end')]
            link(a,b,math.dist(a[:2],b[:2]))
    for via in board['vias']:
        if via['net'] == '/VBAT':
            for layer in board['copper_layers'][1:]:
                link(point(via['position_mm'],'F.Cu'),point(via['position_mm'],layer),0)
    for key,side in [(('U1','7'),'B.Cu'),(('U1','30'),'B.Cu'),(('U2','1'),'F.Cu')]:
        source = point(pads[key][0]['xy'],side)
        todo = [(0,source)]
        lengths = {}
        while todo:
            length,vertex = heapq.heappop(todo)
            if vertex in lengths:
                continue
            lengths[vertex] = length
            for distance,other in graph[vertex]:
                heapq.heappush(todo,(length+distance,other))
        values = {}
        for ref in ['C1','C2','C3','C4']:
            dest = point(pads[ref,'1'][0]['xy'],'F.Cu' if ref=='C4' else 'B.Cu')
            values[ref] = round(lengths[dest],2) if dest in lengths else None
        print('VBAT endpoint paths, planar mm',key,values)


def main():
    if not __debug__:
        sys.exit('Run with assertions enabled')
    board = inspect(ROOT/'LightMeter.kicad_pcb')
    carrier = inspect(ROOT/'BatteryCarrier/BatteryCarrier.kicad_pcb')
    adapter = inspect(ROOT/'DisplayAdapter/DisplayAdapter.kicad_pcb')
    for b, expected in ((board, 1.57), (carrier, .80), (adapter, 1.00)):
        assert math.isclose(float(b['board_thickness_mm']), expected)
        if b['stackup']:
            assert math.isclose(sum(float(x['thickness'] or 0) for x in b['stackup']), expected)
    m, c, a = map(index, (board, carrier, adapter))
    supply_paths(board,m)

    def check(ref, pin, net):
        assert {p['net'] for p in m[ref,str(pin)]} == {'/'+net}, (ref,pin,net)

    # Microchip DS40002147 Table 3-2, 48-pin TQFP. Order follows the GPIO masks.
    for prefix, pins in [('COL', [4,5,3,10,8,9,36,27,12,2,16,17,14,15,28]),
                         ('ROW_EN', [1,21,22,23,24,25,26])]:
        for i,pin in enumerate(pins,1):
            check('U1',pin,prefix+(f'{i:02}' if prefix == 'COL' else str(i)))
    for pin,net in {6:'GND',7:'VBAT',30:'VBAT',31:'GND',18:'ICSPCLK',19:'ICSPDAT',
                    20:'MCLR_VPP',32:'ISO_A',33:'ISO_B',34:'AP_A',35:'AP_B',
                    40:'PWR_KEY_N',41:'I2C_SCL',46:'I2C_SDA',48:'ALS_INT'}.items():
        check('U1',pin,net)
    for pin,net in {1:'VBAT',2:'GND',4:'GND',5:'I2C_SCL',7:'ALS_INT',8:'I2C_SDA'}.items():
        check('U2',pin,net)
    for i,net in enumerate(['MCLR_VPP','VBAT','GND','ICSPDAT','ICSPCLK'],1):
        check('J1',i,net)
    for i,net in enumerate(['VBAT','GND'],1):
        check('TP'+str(i+3),1,net)
        assert c['TP'+str(i),'1'][0]['net'] == c['BT1',str(i)][0]['net'] == '/'+net
        hole = ('H'+str(i),'')
        assert m[hole][0]['xy'] == c[hole][0]['xy'] == (97.5+(-4.15 if i==1 else 4.15),86.4)
    for i in range(1,16):
        check(f'R{i}',1,f'COL{i:02}')
        check(f'R{i}',2,f'AN{i:02}')
    for i in range(1,8):
        for pin,net in enumerate([f'ROW_EN{i}','GND',f'K{i}'],1):
            check(f'Q{i}',pin,net)

    # Kingbright column anodes and row cathodes, socket centre between hand pads.
    display_nets = [1,'K3',2,'K5','K6','K7',4,5,'K4',3,'K2','K1']
    for ds in range(3):
        ref = f'DS{ds+1}'
        for i,net in enumerate(display_nets):
            if isinstance(net,int):
                net = f'AN{net+5*ds:02}'
            check(ref,i+1,net)
            key = ref,str(i+1)
            x,y = m[key][0]['xy']
            assert math.dist(a[key][0]['xy'], (x,y-.5)) < 1e-5
            lands = a[f'J{2*ds+1+i//6}',str(i%6+1)]
            assert len(lands) == 2
            assert {p['net'] for p in lands+a[key]} == {f'/{ref}_{i+1:02}_{net}'}
            assert math.dist([sum(axis)/2 for axis in zip(*(p['xy'] for p in lands))],(x,y)) < 1e-5
    print('PASS board thickness, supply, ICSP, GPIO nets and 36 display paths/centres')
    for ref in ('H1','H2'):
        point = m[ref,''][0]['xy']
        gap,key = min((pad_distance(point,p)-1.45, key) for key,pads in m.items()
                      for p in pads if p['type']=='smd')
        print(f'{ref} 2.90 mm spacer to nearest SMD copper {key}: {gap:.3f} mm')
        assert gap > 0
    hits = []
    for key,pads in m.items():
        for p in pads:
            if p['type'] != 'smd':
                continue
            for v in board['vias']:
                d = pad_distance(v['position_mm'],p)
                if d < float(v['drill_mm'])/2-1e-6:
                    hits.append('.'.join(key))
    print(f'DFM REVIEW: {len(hits)} nominal via drills intersect SMD copper:', *sorted(hits))


if __name__ == '__main__':
    main()
