"""Fit the KiCad adapter board body into the existing LightMeter enclosure."""

import json
import sys
from pathlib import Path

import cadquery as cq


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "Enclosure"))
import enclosure as case


BOTTOM = case.DISPLAY_SEAT - 1.00
SOCKET_HEIGHT = 7.37  # Samtec SSM catalogue, -SV. Verify assembled height.
MOUTH = BOTTOM - SOCKET_HEIGHT
POST = 2.54 + 11.43
PIN_HALF = .635 / 2
PIN_STEPS = (-6.35, -3.81, -1.27, 1.27, 3.81, 6.35)
INSULATOR_Y = case.DISPLAY_PCB_Y


def build(board_step):
    parts, refs = case.build()
    raw = cq.importers.importStep(str(board_step)).val().rotate((0,0,0),(1,0,0),180)
    face = max(raw.Faces(), key=lambda surface: surface.Center().z)
    board = cq.Solid.extrudeLinear(face.outerWire(), face.innerWires(), cq.Vector(0,0,1.00))
    board = board.translate((0,0,BOTTOM - board.BoundingBox().zmin))
    b = board.BoundingBox()
    assert len(face.innerWires()) == 36
    assert all(abs(actual - expected) < .001 for actual, expected in
               zip((b.xlen,b.ymin,b.ymax,b.zmin,b.zmax),(39.44,-18.25,-1.70,15.50,16.50)))

    spacer = case.rounded(-1.0,1.0,-14.50,-4.50,0,BOTTOM,.30)
    spacers = [spacer.translate((x,0,0)) for x in case.DISPLAY_CENTERS]
    sockets, headers, tails = [], [], []
    for x in (center + dx for center in case.DISPLAY_CENTERS for dx in (-3.81,3.81)):
        y = INSULATOR_Y
        upper = case.block(x-1.27,x+1.27,y-7.75,y+7.75,MOUTH,BOTTOM)
        terminals = [case.block(x-2.43,x+2.43,y+dy-.34,y+dy+.34,BOTTOM-.60,BOTTOM) for dy in PIN_STEPS]
        holes = [case.block(x-.45,x+.45,y+dy-.45,y+dy+.45,MOUTH-.1,BOTTOM+.1) for dy in PIN_STEPS]
        sockets.append(case.cut(case.fuse(upper,*terminals),*holes))
        lower = case.block(x-1.24,x+1.24,y-7.75,y+7.75,0,2.54)
        pins = [case.block(x-PIN_HALF,x+PIN_HALF,y+dy-PIN_HALF,y+dy+PIN_HALF,2.50,POST) for dy in PIN_STEPS]
        headers.append(case.fuse(lower,*pins))
        tails.extend(case.cylinder(.55,-case.MAIN_THICKNESS-case.TAIL_LIMIT,
                                   -case.MAIN_THICKNESS,(x,y+dy)) for dy in PIN_STEPS)

    report = {}
    def clear(name, first, second):
        volume = first.intersect(second).Volume()
        assert volume < .0001, (name,volume)
        report[name] = round(volume,6)

    shell = parts["housing"]
    groups = {"adapter PCB": board, "sockets": cq.Compound.makeCompound(sockets),
              "headers": cq.Compound.makeCompound(headers), "spacers": cq.Compound.makeCompound(spacers)}
    for name, group in groups.items():
        clear(name+" to housing",group,shell)
        clear(name+" to encoder bodies",group,cq.Compound.makeCompound(refs["encoders"]))
    clear("adapter PCB to display bodies",board,cq.Compound.makeCompound(refs["displays"]))
    clear("spacers to socket tails",groups["spacers"],groups["sockets"])
    clear("spacers to male headers",groups["spacers"],groups["headers"])
    clear("male pins to female housings",groups["headers"],groups["sockets"])
    clear("solder tails to the battery PCB",cq.Compound.makeCompound(tails),refs["tray"])
    clear("solder tails to housing",cq.Compound.makeCompound(tails),shell)

    # Continuous insertion sweep of the PCB, strips and supports. The expansion
    # allows 0.15 mm per edge for milling and positioning around the nominal outline.
    path = case.block(b.xmin-.15,b.xmax+.15,b.ymin-.15,b.ymax+.15,-16.40,case.DISPLAY_SEAT)
    clear("adapter assembly rear insertion with 0.15 mm per-edge allowance",path,shell)
    spins = cq.Compound.makeCompound([case.cylinder(case.TIP_RADIUS+.025,18.18,case.CONTROL_FACE+.01,xy)
                                      for xy in case.DIALS])
    for i, display in enumerate(refs["displays"],1):
        d = display.BoundingBox()
        sweep = case.block(d.xmin-.125,d.xmax+.125,d.ymin-.125,d.ymax+.125,-16.40,d.zmax+.25)
        clear(f"display {i} rear insertion",sweep,shell)
        clear(f"display {i} clearance to full dial rotation",sweep,spins)

    assert 4.34 < POST - MOUTH - .45 < POST - MOUTH + .45 < 7.24
    report.update({
        "main PCB thickness (mm)": case.MAIN_THICKNESS,
        "carrier spacer height (mm)": round(case.SPACER_HEIGHT, 3),
        "tail plane to carrier (mm)": round(cq.Compound.makeCompound(tails).distance(refs["tray"]),3),
        "display recess (mm)": round(case.CONTROL_FACE-case.DISPLAY_FACE,2),
        "adapter PCB dimensions (mm)": [39.44,16.55,1.00],
        "adapter underside above main PCB (mm)": BOTTOM,
        "minimum PCB to shell clearance (mm)": round(board.distance(shell),3),
        "minimum rear insertion allowance to shell (mm)": round(path.distance(shell),3),
        "minimum spacer to socket tail clearance (mm)": round(groups["spacers"].distance(groups["sockets"]),3),
        "minimum display to turning dial clearance with package allowance (mm)": round(min(
            spins.distance(case.block(d.xmin-.125,d.xmax+.125,d.ymin-.125,d.ymax+.125,d.zmin,d.zmax+.25))
            for d in (display.BoundingBox() for display in refs["displays"])),3),
        "socket insertion (mm)": round(POST - MOUTH,2),
        "socket insertion with stack allowance (mm)": [round(POST-MOUTH-.45,2),round(POST-MOUTH+.45,2)],
        "pin tip to adapter underside (mm)": round(BOTTOM-POST,2),
    })

    assembly = cq.Assembly(name="LightMeter - display adapter")
    for name in ("housing","rear_door","plunger","button_clip","shoe_foot","coin_screw"):
        assembly.add(parts[name],name=name,color=cq.Color(.23,.26,.25))
    for i,(dial,hole) in enumerate(zip(case.DIALS,case.HOLES),1):
        assembly.add(parts["dial"].translate((*dial,0)),name=f"dial_{i}",color=cq.Color(.15,.16,.17))
        assembly.add(parts["spacer"].translate((*hole,0)),name=f"battery_spacer_{i}",color=cq.Color(.65,.62,.54))
    assembly.add(refs["pcb"],name="main PCB reference",color=cq.Color(.18,.36,.25))
    assembly.add(board,name="display adapter PCB",color=cq.Color(.25,.55,.42))
    for kind, shapes, color in (("display",refs["displays"],(.19,.20,.20)),
                                ("spacer",spacers,(.68,.64,.53)),
                                ("socket",sockets,(.14,.15,.15)),("header",headers,(.66,.53,.27))):
        for i,shape in enumerate(shapes,1):
            assembly.add(shape,name=f"{kind}_{i}",color=cq.Color(*color))
    assembly.export(str(HERE/"LightMeter-DisplayAdapter-Assembly.step"))
    printable = spacer.rotate((0,0,0),(0,1,0),90).translate((-BOTTOM/2,-INSULATOR_Y,1))
    cq.exporters.export(printable,str(HERE/"DisplayAdapter-Spacer.stl"),tolerance=.035,angularTolerance=.15)
    (HERE/"Assembly-fit.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({key:value for key,value in report.items() if value},indent=2))


if __name__ == "__main__":
    build(Path(sys.argv[1]))
