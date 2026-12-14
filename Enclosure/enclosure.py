"""LightMeter enclosure. Units are mm. Front PCB copper is Z=0; +Y is down."""

import json
import math
from pathlib import Path

import cadquery as cq


OUTPUT = Path(__file__).resolve().parent
PRINT = OUTPUT / 'Print'
# PCB datum in both KiCad projects: (97.50, 75.00).
DIALS = ((-12.35, 6.70), (12.35, 6.70))
HOLES = ((-4.15, 11.40), (4.15, 11.40))
BATTERY = (0, -2.50)
SWITCH = (0, 11.00)
SENSOR = (0, 3.70)
DOOR_SCREW = (14.0, 16.65)
CONTROL_FACE = 23.40
DISPLAY_FACE = CONTROL_FACE - .50
DISPLAY_SEAT = DISPLAY_FACE - 6.40
DISPLAY_CENTERS = (-13.10, 0, 13.10)
DISPLAY_PCB_Y = -9.50
DISPLAY_SHIFT = -.50
DISPLAY_Y = DISPLAY_PCB_Y + DISPLAY_SHIFT
DOOR_SEAM = -14.40
REAR_FACE = -16.20
WALL_BOTTOM = 20.35
TIP_RADIUS = 7.40
DIAL_CLEARANCE = .36
BUTTON_STROKE = .48
# Preserve the carrier datum and screw engagement with the routed four-layer PCB.
MAIN_THICKNESS = 1.57
TRAY_TOP = -4.00
SPACER_HEIGHT = -TRAY_TOP - MAIN_THICKNESS
SPACER_RADIUS = 1.45
TAIL_LIMIT = 1.00


def block(x0, x1, y0, y1, z0, z1):
    return cq.Workplane('XY').box(x1 - x0, y1 - y0, z1 - z0, centered=(False, False, False)).val().translate((x0, y0, z0))


def rounded(x0, x1, y0, y1, z0, z1, radius, rim=0):
    prism = cq.Workplane(obj=block(x0, x1, y0, y1, z0, z1)).edges('|Z').fillet(radius)
    if rim:
        prism = prism.edges('>Z or <Z').fillet(rim)
    return prism.val()


def cylinder(radius, low, high, at=(0, 0)):
    return cq.Solid.makeCylinder(radius, high - low, cq.Vector(*at, low))


def y_hole(radius, y0, y1, x, z):
    return cq.Solid.makeCylinder(radius, y1 - y0, cq.Vector(x, y0, z), cq.Vector(0, 1, 0))


def cut(shape, *tools):
    return shape.cut(*tools).clean()


def fuse(shape, *others):
    return shape.fuse(*others).clean()


def d_bore(radius, flat, low, high):
    return cylinder(radius, low, high).intersect(block(-radius-1, flat, -radius-1, radius+1, low-.1, high+.1))


def round_entry(radius, top, amount, center):
    # Revolving a quarter-circle enlarges the user-facing edge of a cylindrical opening.
    mid = amount / math.sqrt(2)
    return (cq.Workplane('XZ').moveTo(0, top-amount-.04).lineTo(radius, top-amount-.04)
            .lineTo(radius, top-amount).threePointArc((radius+amount-mid,top-amount+mid),(radius+amount,top))
            .lineTo(radius+amount,top+.16).lineTo(0,top+.16).close().revolve(360,(0,0),(0,1))
            .val().translate((*center,0)))


def display_mouth():
    sections = []
    for z, half_width, top, bottom, radius in (
        (6.60, 19.93, -19.10, -.30, .65),
        (22.40, 19.93, -19.10, -.52, .65),
        (CONTROL_FACE, 20.23, -19.27, -.44, .85),
        (CONTROL_FACE + .20, 20.23, -19.27, -.44, .85),
    ):
        tool = rounded(-half_width, half_width, top, bottom, z - .10, z, radius)
        sections.append(max(tool.Faces(),key=lambda face: face.Center().z).outerWire())
    return cq.Solid.makeLoft(sections, ruled=True)


def housing():
    shell = rounded(-22.5, 22.5, -20.0, WALL_BOTTOM, DOOR_SEAM, CONTROL_FACE, 2.25)
    shell = cq.Workplane(obj=shell).edges('>Z').fillet(.33).edges('<Z').fillet(.68).val()
    pockets = [rounded(-21.30, 21.30, -19.16, 19.12, -16.3, 7.0, .52),
               rounded(-21.27, -3.30, .65, 19.05, 6.5, 21.64, .70),
               rounded(3.30, 21.27, .65, 19.05, 6.5, 21.64, .70),
               display_mouth(),
               rounded(-3.00, 3.00, .24, 7.85, 8.25, 24.15, .95)]
    shell = cut(shell, *pockets)

    # Post feet register the front of the PCB. The wing supports sit outside the display bodies.
    ledges = [rounded(20.24, 22.12, -15.85, -11.85, 0, 1.35, .55),
              rounded(-22.12, -20.24, -15.85, -11.85, 0, 1.35, .55)]
    posts = [cylinder(1.67, 0, CONTROL_FACE - .80, point) for point in HOLES]
    lower_button_bridge = rounded(-4.4, 4.4, 9.0, 13.0, 3.12, 4.25, .65)
    screw_receiver = rounded(10.55, 17.45, 13.77, WALL_BOTTOM - .15, -14.35, -8.45, .70)
    shoe_blocks = [rounded(x - 1.98, x + 1.98, 16.4, WALL_BOTTOM - .15, 1.30, 7.30, .85) for x in (-9.8, 9.8)]
    shell = fuse(shell, *ledges, *posts, lower_button_bridge, screw_receiver, *shoe_blocks)

    # The upper crown clears the entire dial at any angle. The front notch exposes the teeth.
    openings = [cylinder(TIP_RADIUS + DIAL_CLEARANCE, 16.10, CONTROL_FACE + .80, point) for point in DIALS]
    openings += [rounded(x0, x1, 3.5, 9.9, 18.20, CONTROL_FACE + 1, 1.15)
                 for x0, x1 in ((-21.25, -18.44), (18.44, 21.25))]
    openings.extend(round_entry(TIP_RADIUS + DIAL_CLEARANCE, CONTROL_FACE, .24, point) for point in DIALS)
    openings += [cylinder(2.225, 20.90, CONTROL_FACE + .55, SWITCH),
                 cylinder(1.62, 4.25, 20.94, SWITCH), cylinder(1.56, 2.96, 4.27, SWITCH),
                 cq.Solid.makeCone(1.85, 2.47, 1.59, cq.Vector(*SENSOR, 6.78), cq.Vector(0, 0, 1)),
                 cylinder(1.85, 6.48, 6.89, SENSOR),
                 rounded(-7.93, 7.93, 14.66, 17.72, 6.78, 9.40, .42),
                 round_entry(2.225, CONTROL_FACE, .20, SWITCH)]
    openings.extend(cylinder(.675, -.14, 3.80, point) for point in HOLES)

    openings += [cylinder(1.67, -16.31, -8.30, DOOR_SCREW)]
    trap = cq.Workplane('XY', origin=(*DOOR_SCREW, -13.18)).polygon(6, 6.76).extrude(4.93).val()
    openings.append(trap)
    for x in (-13.3, 13.3):
        openings.append(rounded(x - 2.40, x + 2.40, -19.82, -18.50, -13.24, -11.63, .30))
    for x in (-9.8, 9.8):
        openings.append(y_hole(.83, 16.72, WALL_BOTTOM + .15, x, 4.30))
    return cut(shell, *openings)


def rear_door():
    face = rounded(-22.27, 22.27, -19.78, WALL_BOTTOM - .22, REAR_FACE, DOOR_SEAM, 2.05, .40)
    # A shallow register drops into the rear wall; the upper hooks engage before the screw.
    lip = rounded(-20.96, 20.96, -18.80, 18.77, DOOR_SEAM - .18, -13.38, 1.02, .12)
    lip = cut(lip, rounded(10.27, 17.73, 13.50, 19.55, DOOR_SEAM - .02, -13.20, .87))
    door = fuse(face, lip)
    for x in (-13.3, 13.3):
        stem = rounded(x - 1.94, x + 1.94, -18.96, -17.51, -14.13, -12.02, .34, .12)
        tab = rounded(x - 1.93, x + 1.93, -19.60, -18.30, -12.97, -12.00, .30, .12)
        door = fuse(door, stem, tab)
    for x in (-14.4, 14.4):
        door = fuse(door, rounded(x - 2.12, x + 2.12, -16.46, -15.20, -13.65, -5.15, .43, .14))
    return cut(door, cylinder(1.67, REAR_FACE - .08, -12.80, DOOR_SCREW))


def dial():
    # Interpolated periodic lobes give rounded teeth and roots without sharp gear corners.
    teeth = 20
    def profile(z, bevel):
        points = []
        for i in range(teeth * 8):
            angle = math.tau * i / (teeth * 8)
            radius = TIP_RADIUS - .51 - bevel + .51 * math.cos(teeth * angle)
            points.append(cq.Vector(radius * math.cos(angle), radius * math.sin(angle), z))
        return cq.Wire.assembleEdges([cq.Edge.makeSpline(points, periodic=True)])

    # Short rounded lofts avoid a B-rep fillet crossing the periodic spline seam.
    z0, round_edge = 18.20, .25
    rim = ((0, .25), (.035, .1225), (.105, .0463), (.25, 0))
    lower = cq.Solid.makeLoft([profile(z0+h, r) for h,r in rim])
    middle = cq.Solid.extrudeLinear(profile(z0+round_edge,0), [], cq.Vector(0,0,CONTROL_FACE-z0-2*round_edge))
    upper = cq.Solid.makeLoft([profile(CONTROL_FACE-h,r) for h,r in reversed(rim)])
    wheel = fuse(lower, middle, upper)
    hub = cylinder(4.13, 16.35, 18.9)
    wheel = cut(fuse(wheel, hub), d_bore(3.13, 1.61, 16.25, 22.55))
    return wheel


def plunger():
    crown = cylinder(2.05, 21.38, 23.30, SWITCH)
    crown = cq.Workplane(obj=crown).edges('>Z').fillet(.30).val()
    stem = cylinder(1.28, 1.95, 21.57, SWITCH)
    tip = cylinder(.61, 1.33, 2.10, SWITCH)
    groove = cut(cylinder(1.36, 2.51, 3.10, SWITCH), cylinder(.92, 2.50, 3.11, SWITCH))
    return cut(fuse(crown, stem, tip), groove)


def button_clip():
    x, y = SWITCH
    blank = cylinder(1.94, 2.53, 3.08, SWITCH)
    return cut(blank, cylinder(1.02, 2.48, 3.13, SWITCH),
               rounded(x-.86, x+.86, y-.16, y+2.10, 2.50, 3.11, .26))


def shoe_foot():
    # Rotation maps local Z into +Y. The rails run along the final Z direction.
    resting = 4.30
    flange = rounded(-12.15, 12.15, -4.13, 4.13, 0, 1.83, 1.18, .38)
    riser = rounded(-5.90, 5.90, -6.33, 6.33, 1.60, 7.78, .65, .35)
    plate = rounded(-9.10, 9.10, -6.90, 6.90, 7.50, 9.18, .62, .20)
    foot = fuse(flange, riser, plate)
    for x in (-9.8, 9.8):
        foot = cut(foot, cylinder(1.10, -.10, 2.0, (x, 0)), cylinder(1.83, .91, 2.01, (x, 0)))
    return foot.rotate((0, 0, 0), (1, 0, 0), -90).translate((0, WALL_BOTTOM, resting))


def coin_screw():
    # The CAD shows the M3 shank envelope; the core and thread are called out in the build notes.
    head = cylinder(3.40, REAR_FACE - 1.58, REAR_FACE + .05, DOOR_SCREW)
    head = cq.Workplane(obj=head).edges('<Z').fillet(.37).val()
    head = cut(head, rounded(DOOR_SCREW[0]-2.84, DOOR_SCREW[0]+2.84, DOOR_SCREW[1]-.96, DOOR_SCREW[1]+.96,
                             REAR_FACE - 1.66, REAR_FACE - .22, .76))
    return fuse(head, cylinder(1.48, REAR_FACE - .09, REAR_FACE + 6.0, DOOR_SCREW))


def spacer():
    return cut(cylinder(SPACER_RADIUS, TRAY_TOP, -MAIN_THICKNESS),
               cylinder(.96, TRAY_TOP-.10, -MAIN_THICKNESS+.10))


def display_riser():
    # The open end keeps the two pin rows and their insulated joints accessible.
    stand = rounded(-6.05, 6.05, -18.25, -2.14, 0, DISPLAY_SEAT, .45)
    channel = rounded(-4.95, 4.95, -17.25, -1.80, -.10, DISPLAY_SEAT + .10, .45)
    return cut(stand, channel)


def references():
    pcb_path = [(-21,-18.7),(21,-18.7),(21,13.7),(8.75,13.7),(8.75,18.7),(-8.75,18.7),(-8.75,13.7),(-21,13.7)]
    pcb = cq.Workplane('XY', origin=(0, 0, -MAIN_THICKNESS)).polyline(pcb_path).close().extrude(MAIN_THICKNESS).val()
    tray = block(-19.25, 19.25, -16.75, 13.25, TRAY_TOP-.8, TRAY_TOP)
    pcb = cut(pcb, *(cylinder(.90, -MAIN_THICKNESS-.20, .15, xy) for xy in HOLES))
    tray = cut(tray, *(cylinder(.90, -4.95, -3.85, xy) for xy in HOLES))
    displays = [block(x - 6.35, x + 6.35, DISPLAY_Y - 8.89, DISPLAY_Y + 8.89,
                      DISPLAY_SEAT, DISPLAY_FACE) for x in DISPLAY_CENTERS]
    wiring, led_tails, led_drills = [], [], []
    for x in DISPLAY_CENTERS:
        pins = [(x + side, DISPLAY_PCB_Y + pitch) for side in (-3.81, 3.81)
                for pitch in (-6.35, -3.81, -1.27, 1.27, 3.81, 6.35)]
        sleeves = []
        for px, py in pins:
            section = cq.Workplane('XY', origin=(px, py, .20)).circle(.80).val()
            sleeves.append(cq.Solid.extrudeLinear(section, [],
                           cq.Vector(0, DISPLAY_SHIFT, DISPLAY_SEAT - .20)))
            led_drills.append(cylinder(.50, -MAIN_THICKNESS-.10, .10, (px, py)))
        wiring.append(cq.Compound.makeCompound(sleeves))
        led_tails.append(cq.Compound.makeCompound([cylinder(.55, -MAIN_THICKNESS-TAIL_LIMIT, -MAIN_THICKNESS, pin) for pin in pins]))
    pcb = cut(pcb, *led_drills)
    encoders = [block(x - 6.25, x + 6.25, y - 6.70, y + 6.70, 0, 6.50) for x,y in DIALS]
    bushings = [cylinder(3.50, 6.50, 11.50, xy) for xy in DIALS]
    shafts = [fuse(cylinder(3.00, 11.49, 14.55), d_bore(3.00, 1.50, 14.50, 21.50)).translate((*xy, 0)) for xy in DIALS]
    holder = block(-18.35, 18.35, -10.55, 5.55, -12.30, -4.80)
    cell = cylinder(12.25, -12.20, -7.20, BATTERY)
    switch = block(-1.5, 1.5, 9.75, 12.25, 0, 1.20)
    optics = block(-1.15, 1.15, 2.70, 4.70, 0, .65)
    connector = block(-7.62, 7.62, 14.91, 17.47, 0, 8.50)
    screws = [cylinder(1.59, -6.0, -4.8, xy) for xy in HOLES]
    return dict(pcb=pcb, tray=tray, displays=displays, display_wiring=wiring, led_tails=led_tails, encoders=encoders,
                bushings=bushings, shafts=shafts, holder=holder, cell=cell, switch=switch,
                optics=optics, connector=connector, screw_heads=screws)


def nominal_fit(parts, refs):
    report = {}

    def clear(name, first, second, limit=.025):
        volume = first.intersect(second).Volume()
        report[name] = round(volume, 6)
        assert volume < limit, (name, volume)

    for name, shape in parts.items():
        assert len(shape.Solids()) == 1 and shape.isValid(), name

    assert abs(parts['spacer'].BoundingBox().zlen - SPACER_HEIGHT) < .001
    assert abs(refs['pcb'].BoundingBox().zlen - MAIN_THICKNESS) < .001
    for i, xy in enumerate(HOLES, 1):
        ring = parts['spacer'].translate((*xy, 0))
        for name in ('pcb', 'tray'):
            board = refs[name]
            clear(f'spacer {i} to {name}', ring, board, .0001)
            assert ring.distance(board) < .0001
        clear(f'spacer {i} to housing', ring, parts['housing'], .0001)
    assert SPACER_HEIGHT > TAIL_LIMIT
    report['main PCB thickness (mm)'] = MAIN_THICKNESS
    report['carrier spacer height (mm)'] = round(SPACER_HEIGHT, 3)
    report['tail plane to carrier (mm)'] = round(SPACER_HEIGHT-TAIL_LIMIT, 3)
    shell = parts['housing']
    door = parts['rear_door']
    for x0, x1 in ((-21.77, -21.45), (21.45, 21.77)):
        for y in (-10, 6.70):
            rim = block(x0, x1, y - .20, y + .20, CONTROL_FACE - .20, CONTROL_FACE)
            assert rim.cut(shell).Volume() < .001, 'continuous front face at the side rim'
    for feature in ('pcb', 'tray', 'holder', 'switch', 'optics', 'connector'):
        clear('housing to ' + feature, shell, refs[feature])
        clear('rear door to ' + feature, door, refs[feature])
    for feature in ('displays','encoders','bushings','shafts','screw_heads'):
        for i, shape in enumerate(refs[feature]):
            clear(f'housing to {feature} {i+1}', shell, shape)
            clear(f'rear door to {feature} {i+1}', door, shape)
    clear('housing to rear door', shell, door)
    clear('housing to shoe', shell, parts['shoe_foot'])
    # Lift the lower edge while drawing the rear door down by 1.10 mm to release its upper hooks.
    pivot, axis = (0,-19.05,-12.50), (1,-19.05,-12.50)
    for i in range(1,11):
        fraction = i/10
        moving_door = door.rotate(pivot, axis, -15*fraction).translate((0,1.10*fraction,-.26*fraction))
        clear(f'coin door release {i}/10', shell, moving_door)
    for shift in (.3,.6,1,2,4,8):
        moving_door = door.rotate(pivot,axis,-15).translate((0,1.10,-.26-shift))
        clear(f'coin door withdrawal {shift} mm', shell, moving_door)

    for offset in (-19,-12,-6,-2,-.4):
        clear(f'main PCB rear insertion Z {offset} mm', shell, refs['pcb'].translate((0,0,offset)))
        clear(f'carrier rear insertion Z {offset} mm', shell, refs['tray'].translate((0,0,offset)))

    for i, (xy, shaft) in enumerate(zip(DIALS, refs['shafts'])):
        wheel = parts['dial'].translate((*xy, 0))
        clear(f'dial {i+1} to the aligned shaft', wheel, shaft)
        clear(f'dial {i+1} full rotation', shell, cylinder(TIP_RADIUS+.025, 18.18, CONTROL_FACE+.01, xy))
        clear(f'dial {i+1} hub clearance', shell, cylinder(4.15, 16.34, 18.20, xy))
        assert abs(wheel.BoundingBox().zmax - CONTROL_FACE) < .001

    dial_sweeps = cq.Compound.makeCompound([
        cylinder(TIP_RADIUS+.025,18.18,CONTROL_FACE+.01,xy) for xy in DIALS
    ])
    occluders = cq.Compound.makeCompound([shell, dial_sweeps])
    for i, x in enumerate(DISPLAY_CENTERS, 1):
        display, wires, tails = (refs[key][i - 1] for key in ('displays','display_wiring','led_tails'))
        stand = parts['display_riser'].translate((x, 0, 0))
        clear(f'display {i} riser to shell', shell, stand)
        clear(f'display {i} riser to PCB', stand, refs['pcb'])
        clear(f'display {i} riser to body', stand, display)
        clear(f'display {i} riser to wiring', stand, wires)
        clear(f'display {i} wiring to shell', shell, wires)
        clear(f'display {i} solder tails to shell', tails, shell)
        clear(f'display {i} solder tails to battery PCB', tails, refs['tray'])
        clear(f'display {i} riser to encoder bodies', stand, cq.Compound.makeCompound(refs['encoders']))
        # Both U-shaped rails must bear on the PCB and the back of the display.
        assert stand.intersect(display.translate((0,0,-.10))).Volume() > 2
        assert stand.intersect(refs['pcb'].translate((0,0,.10))).Volume() > 2
        # The riser and wire envelope are within this continuous rear-insertion sweep.
        path = block(x-6.475, x+6.475, DISPLAY_Y-9.015, DISPLAY_Y+9.015, -16.40, DISPLAY_FACE+.25)
        clear(f'display {i} rear insertion with package allowance', shell, path)
        clear(f'display {i} clearance to turning dials', path, dial_sweeps)

        # Start 0.10 mm below nominal to check a deeper display as well.
        start = DISPLAY_FACE - .10
        image = (cq.Workplane('XY', origin=(x,DISPLAY_Y,start))
                 .rect(12.16,17.24).val())
        rise = CONTROL_FACE + .001 - start
        directions = [('direct', 0, 0)] + [
            (f'45-degree view at azimuth {angle}', math.cos(math.radians(angle)), math.sin(math.radians(angle)))
            for angle in range(0, 360, 45)]
        for description, dx, dy in directions:
            ray = cq.Vector(rise*dx, rise*dy, rise)
            sight = cq.Solid.extrudeLinear(image, [], ray)
            clear(f'display {i} {description} sightline', occluders, sight, limit=.00005)

    button = parts['plunger']
    for i in range(5):
        delta = (0,0,-BUTTON_STROKE*i/4)
        clear(f'button stroke {i}/4', shell, button.translate(delta))
        clear(f'retaining clip stroke {i}/4', shell, parts['button_clip'].translate(delta))
    for travel in (.40, .80, 2.0, 5.0, 12.0, 20.0, 24.0):
        clear(f'button insertion, Z +{travel} mm', shell, button.translate((0,0,travel)))
    clear('button retaining clip to groove', button, parts['button_clip'])
    assert shell.intersect(button.translate((0,0,-BUTTON_STROKE-.10))).Volume() > .15, 'button hard stop'
    assert shell.intersect(parts['button_clip'].translate((0,0,.15))).Volume() > .05, 'button retention stop'

    # The cell is extracted toward the open rear face, with room to tip it out of the spring clip.
    for angle in (0, 12, 24):
        cell = refs['cell'].translate((0, 0, -4.0 - angle*.035))
        cell = cell.rotate((0, BATTERY[1], -16), (0, BATTERY[1]+1, -16), angle)
        clear(f'rear cell extraction {angle} degrees', shell, cell)

    # ISO 518 solid-shoe reference envelope, swept in the direction of insertion.
    throat = block(-6.25,6.25,WALL_BOTTOM+5.0,WALL_BOTTOM+7.5,-50,50)
    channel = block(-9.3,9.3,WALL_BOTTOM+7.5,WALL_BOTTOM+9.5,-50,50)
    rail = parts['shoe_foot'].intersect(block(-15,15,WALL_BOTTOM+5.0,WALL_BOTTOM+9.17,-40,40))
    assert rail.cut(fuse(throat,channel)).Volume() < .025, 'shoe insertion envelope'

    report['body width, height, and depth (mm)'] = [45.0,40.35,round(CONTROL_FACE-REAR_FACE,2)]
    report['display recess from face (mm)'] = round(CONTROL_FACE-DISPLAY_FACE,2)
    report['display riser height (mm)'] = round(DISPLAY_SEAT,2)
    report['display shift toward top edge (mm)'] = -DISPLAY_SHIFT
    report['dial radial clearance (mm)'] = DIAL_CLEARANCE
    report['dial diameter (mm)'] = 2*TIP_RADIUS
    report['button modelled travel (mm)'] = BUTTON_STROKE
    report['cell holder to closed door register (mm)'] = round(-12.30-(-13.38),2)
    report['shoe plate width, length and thickness (mm)'] = [18.2,13.8,1.68]
    return report


def build():
    parts = dict(housing=housing(), rear_door=rear_door(), dial=dial(), plunger=plunger(),
                 button_clip=button_clip(), shoe_foot=shoe_foot(), coin_screw=coin_screw(), spacer=spacer(),
                 display_riser=display_riser())
    return parts, references()


def export(parts, refs):
    PRINT.mkdir(exist_ok=True)
    assembly = cq.Assembly(name='LightMeter housing')
    colors = {'housing': (.21,.24,.25), 'rear_door': (.23,.26,.27), 'dial': (.14,.16,.17),
              'plunger': (.57,.22,.15), 'button_clip': (.62,.59,.51), 'shoe_foot': (.17,.19,.20),
              'coin_screw': (.72,.72,.69), 'spacer': (.62,.59,.51), 'display_riser': (.62,.59,.51)}
    positions = {'dial': DIALS, 'spacer': HOLES, 'display_riser': [(x,0) for x in DISPLAY_CENTERS]}
    for name, shape in parts.items():
        color = cq.Color(*colors[name])
        if name in positions:
            for idx, xy in enumerate(positions[name], 1):
                assembly.add(shape.translate((*xy,0)), name=f'{name}_{idx}', color=color)
        else:
            assembly.add(shape, name=name, color=color)
        if name != 'coin_screw':
            bound = shape.BoundingBox()
            part = shape.translate((-(bound.xmin+bound.xmax)/2,-(bound.ymin+bound.ymax)/2,-bound.zmin))
            cq.exporters.export(part, str(PRINT / f'{name}.stl'), tolerance=.045, angularTolerance=.14)
    assembly.add(refs['pcb'], name='main_pcb_reference', color=cq.Color(.27,.44,.36))
    for idx, display in enumerate(refs['displays'], 1):
        assembly.add(display, name=f'display_{idx}_reference', color=cq.Color(.16,.17,.17))
    assembly.export(str(OUTPUT / 'LightMeter-Enclosure.step'))


if __name__ == '__main__':
    parts, refs = build()
    fits = nominal_fit(parts, refs)
    export(parts, refs)
    (OUTPUT / 'Fit-check.json').write_text(json.dumps(fits, indent=2)+'\n', encoding='utf-8')
    print(f'{len(fits)} nominal fit checks. STEP and STL exported.')
