#!/usr/bin/env python3
"""KiCad 10. Run configured checks plus a stricter diagnostic pass in a copy."""
from collections import Counter
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BOARDS = ['LightMeter','BatteryCarrier/BatteryCarrier','DisplayAdapter/DisplayAdapter']


def run(*args):
    subprocess.run(['kicad-cli',*args], check=True)


def diagnostics(directory,normal):
    # Promote the checks actually ignored by this version. Never edit the checkout.
    for name in BOARDS:
        pro = directory/(name+'.kicad_pro')
        d = json.loads(pro.read_text())
        settings = d['board']['design_settings']
        settings['drc_exclusions'] = []
        for check,section in [('drc',settings),('erc',d.setdefault('erc',{}))]:
            report = normal/(Path(name).name+'-'+check+'.json')
            if report.exists():
                for ignored in json.loads(report.read_text())['ignored_checks']:
                    section.setdefault('rule_severities',{})[ignored['key']]='warning'
        pro.write_text(json.dumps(d))
    rules = directory/'LightMeter.kicad_dru'
    s = rules.read_text()
    if s.count('(min -1mm)') != 2:
        raise ValueError('review display courtyard rules before running stricter checks')
    rules.write_text(s.replace('(min -1mm)','(min 0mm)'))


def check(directory,dest):
    dest.mkdir()
    summary = {}
    for name in BOARDS:
        base = directory/name
        sch = base.with_suffix('.kicad_sch')
        pcb = base.with_suffix('.kicad_pcb')
        checks = [('pcb','drc',pcb,['--refill-zones','--all-track-errors'])]
        if sch.exists():
            checks[0][3].append('--schematic-parity')
            checks.insert(0,('sch','erc',sch,[]))
            run('sch','export','netlist','--format','kicadxml','-o',dest/(base.name+'.xml'),sch)
        for kind,action,path,opts in checks:
            report = dest/(base.name+'-'+action+'.json')
            run(kind,action,'--format','json','--severity-all',*opts,'-o',report,path)
            data = json.loads(report.read_text())
            issues = data.get('violations',[]) + sum([s['violations'] for s in data.get('sheets',[])],[])
            summary[report.stem] = dict(counts=Counter(
                ('excluded ' if i.get('excluded') else '')+i['severity']+' '+i['type'] for i in issues),
                unconnected=len(data.get('unconnected_items',[])),
                parity=len(data.get('schematic_parity',[])),
                ignored=[x['key'] for x in data['ignored_checks']])
    (dest/'counts.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(dest, json.dumps(summary,indent=2))
    return summary


if __name__=='__main__':
    if len(sys.argv)!=2:
        sys.exit('usage: python3 tools/verify_design.py NEW_REPORT_DIRECTORY')
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True,exist_ok=False)
    run('version')
    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp)
        for d in ('.','BatteryCarrier','DisplayAdapter'):
            (project/d).mkdir(exist_ok=True)
            for f in (ROOT/d).iterdir():
                if f.name.endswith('.pretty'):
                    shutil.copytree(f,project/d/f.name)
                elif f.suffix in ('.kicad_pcb','.kicad_sch','.kicad_sym','.kicad_pro','.kicad_dru') or f.name.endswith('-lib-table'):
                    shutil.copy2(f,project/d)
        configured = check(project,out/'configured')
        diagnostics(project,out/'configured')
        stricter = check(project,out/'diagnostic')
        if any(s['ignored'] for s in stricter.values()):
            sys.exit('Some diagnostic checks remain disabled. Inspect counts.json.')
        for name,s in configured.items():
            expected = {'excluded error pth_inside_courtyard':36} if name=='DisplayAdapter-drc' else {}
            if s['parity'] or s['unconnected'] or s['counts']!=expected:
                sys.exit('Configured results changed. Review '+name)
    print('Matches configured baseline. Diagnostic conflicts require physical review.')
