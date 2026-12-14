#!/usr/bin/env python3
"""Compare two project trees after regeneration. Geometry screens, not B-rep equality."""
import json
from pathlib import Path
import sys

import cadquery as cq
import numpy as np


def mesh(path):
    data = np.fromfile(path,dtype='3f4,(3,3)f4,u2',offset=84)['f1'].astype(float)
    if not len(data) or not np.all(np.isfinite(data)):
        raise ValueError(path)
    volume = np.einsum('ij,ij->',data[:,0,:],np.cross(data[:,1,:],data[:,2,:]))/6
    return np.r_[data.min(axis=(0,1)),data.max(axis=(0,1)),volume]


def assembly(path):
    body = cq.importers.importStep(str(path)).val()
    if not body.isValid() or not body.Solids():
        raise ValueError(path)

    def properties(s):
        b = s.BoundingBox()
        return [b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax,*s.Center().toTuple(),s.Volume()]

    return np.array(sorted(map(properties,body.Solids()),key=lambda a:np.round(a,4).tolist()))


if __name__=='__main__':
    if len(sys.argv)!=3:
        sys.exit('usage: compare_cad.py EXPECTED_TREE REGENERATED_TREE')
    src,out = map(Path,sys.argv[1:])
    for pattern in ['Enclosure/Print/*.stl','DisplayAdapter/*.stl','*/*.step']:
        files = sorted(src.glob(pattern))
        if not files:
            sys.exit('No files for '+pattern)
        for f in files:
            read = mesh if f.suffix=='.stl' else assembly
            a,b = read(f),read(out/f.relative_to(src))
            if a.shape!=b.shape:
                sys.exit('Different number of solids in '+f.name)
            lengths = abs(a[...,:-1]-b[...,:-1]).max()
            volumes = abs(a[...,-1]-b[...,-1]).max()
            print(f.name,a.shape,f'max delta {lengths:.3g} mm, {volumes:.3g} mm^3')
            if lengths>1e-4 or volumes>1e-3:
                sys.exit('Check geometry of '+f.name)
    for f in ['Enclosure/Fit-check.json','DisplayAdapter/Assembly-fit.json']:
        if json.loads((src/f).read_text()) != json.loads((out/f).read_text()):
            sys.exit('Different fit results in '+f)
