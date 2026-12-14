"""Direct-ray estimate and optional black insert prototype. All geometry in mm."""
import math
import cadquery as cq
import enclosure as case


def projected_sr(z=.30, pitch=.02):
    # Point receiver. Integrate cos(theta) dOmega = d^2/r^4 dA over the
    # rounded lip. Confirm that the lower throat and insert don't clip it.
    d = case.CONTROL_FACE - z
    a = case.SENSOR[1] - .24
    b = 7.85 - case.SENSOR[1]
    corner = math.hypot(3, max(a, b))
    assert corner * (7.0-z) / d < 1.85
    nx, ny = round(6/pitch), round((a+b)/pitch)
    dx, dy = 6/nx, (a+b)/ny
    total = 0.
    for i in range(nx):
        x = (i+.5)*dx-3
        for j in range(ny):
            y = (j+.5)*dy-a
            if math.hypot(max(0,abs(x)-2.05),max(0,abs(y-(b-a)/2)-(a+b)/2+.95)) <= .95:
                total += d*d*dx*dy / (x*x+y*y+d*d)**2
    return total


def check_insert():
    # Optional insert bonded to underside of roof. Leave 0.30 mm over F.Cu.
    # Upper contact land outside cone, r=2.15..2.85. Glue included in height.
    ring = case.cylinder(2.85,.30,7.0,case.SENSOR).cut(case.cylinder(2.15,.2,7.1,case.SENSOR))
    shell = case.housing()
    refs = case.references()
    c4 = case.block(-1.5,1.5,7.0,8.6,0,1.6)
    assert ring.isValid() and len(ring.Solids()) == 1
    assert ring.intersect(shell).Volume() < 1e-5 and ring.distance(shell) < 1e-5
    assert ring.translate((0,0,.01)).intersect(shell).Volume() > .10
    for body in [refs['pcb'],refs['optics'],refs['switch'],c4,*refs['encoders']]:
        assert ring.distance(body) > .20
    # A conservative circular cone covers the entire rectangular entrance,
    # but only out to z=7. Confirm the actual rectangular path above separately.
    for z in [0., .6]:
        cone = cq.Solid.makeCone(0, 1.72, 7-z, cq.Vector(*case.SENSOR,z))
        assert cone.intersect(shell).Volume() < 1e-5 and ring.distance(cone) > .2
        # Sight lines to the four straight edges and four inside corners.
        for x, y in [(0,.25),(0,7.84),(2.99,3.70),(-2.99,3.70)] + [
                (x,y) for x in (-2.70,2.70) for y in (.55,7.54)]:
            line = cq.Edge.makeLine((*case.SENSOR,z),(x,y,case.CONTROL_FACE+.01))
            assert line.distance(shell) > 0.001
    return ring


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions for geometry checks')
    for z in [0., .30, .60]:
        omega = projected_sr(z)
        assert abs(omega-projected_sr(z,.01)) < .00002
        print(f'z={z:.2f}  projected sr={omega:.6f}  legacy t / ideal t={20/omega:.1f}')
    ring = check_insert().translate((0,-case.SENSOR[1],-.30))
    cq.exporters.export(ring,str(case.PRINT/'optional_light_shield.stl'),tolerance=.03,angularTolerance=.1)
