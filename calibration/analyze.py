#!/usr/bin/env python3
"""Fit one reflected-light gain, then evaluate a separate locked validation set."""
from collections import Counter, defaultdict
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import statistics as st

import numpy as np

HERE = Path(__file__).resolve().parent
METER = (HERE.parent/'PIC Code/LightMeter.X/meter.h').read_text()
FIELDS = ('kind unit optics firmware reference session scene sample source temp_c '
          'vbat_v aperture iso ref_ev100 status flags_hex raw_hex').split()
IDENTITY = FIELDS[:5]
TIMES = [(int(t)/1e6, label) for t,label in re.findall(r'{(\d+), "(\w+)"}', METER)]


def constant(name):
    return float(re.search(r'^#define '+name+r' ([\d.]+)', METER, re.M)[1])


LUX = constant('DTS_LUX_PER_CODE')
FLOOR = constant('MIN_USABLE_CODES')
DENOM = constant('REFLECTED_K')*constant('WINDOW_SR')
VERSION = dict(lux_per_code=LUX, floor=FLOOR, k_omega=DENOM, algorithm='EV offset v1')


def decode(raw):
    if not re.fullmatch('[0-9A-Fa-f]{8}', raw):
        raise ValueError('expected four result bytes as eight hex digits')
    word = int(raw,16)
    e = word >> 28
    if e>8:
        raise ValueError('invalid exponent')
    check = 0
    for i in range(4,32):
        if word & (1<<i):
            check ^= 1
            if i%2: check ^= 2
            if i%4 == 3: check ^= 4
            if i in (11,19,27): check ^= 8
    if check != word & 15:
        raise ValueError('CRC failure labelled OK')
    return ((word>>8)&0xfffff)<<e


def read(path):
    rows, seen, scenes = [], set(), {}
    with path.open(encoding='utf-8-sig',newline='') as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != FIELDS:
            raise ValueError('use supplied template header')
        for i,r in enumerate(reader,2):
            try:
                if None in r or None in r.values():
                    raise ValueError('wrong column count')
                r = {k:v.strip() for k,v in r.items()}
                if any(not r[k] for k in FIELDS[:-2]):
                    raise ValueError('missing required field')
                if r['kind'] not in ('synthetic','physical'):
                    raise ValueError('kind must be physical or synthetic')
                if rows and any(r[k]!=rows[0][k] for k in IDENTITY):
                    raise ValueError('mixed dataset or instrument identities')
                key = (r['session'],r['sample'])
                if key in seen:
                    raise ValueError('duplicate sample in session')
                seen.add(key)
                for name in ('temp_c','vbat_v','ref_ev100','aperture','iso'):
                    r[name] = float(r[name])
                    if not math.isfinite(r[name]):
                        raise ValueError('non-finite '+name)
                if not (1<=r['aperture']<=32 and 25<=r['iso']<=3200 and
                        0<r['vbat_v']<=3.6 and -50<=r['ref_ev100']<=50):
                    raise ValueError('invalid settings or reference')
                group = (r['session'],r['source'],r['ref_ev100'],r['aperture'],r['iso'])
                if scenes.setdefault(r['scene'],group)!=group:
                    raise ValueError('scene must have fixed session, source, reference and settings')
                if r['status'] not in ('OK','OVER','ERROR'):
                    raise ValueError('unknown status')
                r['result'] = r['status']
                if r['status'] == 'OK':
                    if not re.fullmatch('0[4-7]',r['flags_hex']):
                        raise ValueError('require ready, no overload or reserved flags')
                    code = decode(r['raw_hex'])
                    r.update(codes=code,lux=code*LUX)
                    if code < FLOOR:
                        r['result'] = 'FLOOR'
                    else:
                        r['base'] = math.log2(100*r['lux']/DENOM)
                rows.append(r)
            except ValueError as e:
                raise ValueError(f'{path} line {i}: {e}') from e
    if not rows:
        raise ValueError('no measurements')
    return rows


def by(rows,key):
    groups = defaultdict(list)
    for r in rows:
        groups[r[key]].append(r)
    return groups


def stats(values):
    x = np.array(values,dtype=float)
    if not len(x):
        return None
    bias = float(x.mean())
    return dict(n=len(x),bias=bias,mae=float(abs(x).mean()),rmse=math.sqrt(np.mean(x*x)),
                p95_abs=float(np.quantile(abs(x),.95)),max_abs=max(map(abs,values)),
                fraction_within_0_3=float(np.mean(abs(x)<=.3)))


def session_bootstrap(groups):
    # Resample whole acquisition sessions and keep all scenes within each.
    sessions = defaultdict(list)
    for scene in groups.values():
        sessions[scene[0]['session']].append(st.mean(r['base']-r['ref_ev100'] for r in scene))
    if len(sessions)<2:
        return None
    totals = np.array([sum(g) for g in sessions.values()])
    counts = np.array([len(g) for g in sessions.values()])
    rng = np.random.default_rng(2720)
    draws = rng.integers(0,len(totals),(4000,len(totals)))
    return totals[draws].sum(axis=1)/counts[draws].sum(axis=1)


def predict(r,offset):
    ref = r['ref_ev100']
    t = r['aperture']**2*100/(r['iso']*2**(r['base']+offset))
    r.update(legacy_error=math.log2(100*r['lux']/250)-ref, base_error=r['base']-ref,
             ev100=r['base']+offset, error=r['base']+offset-ref,seconds=t)
    if t<TIMES[0][0] or t>TIMES[-1][0]:
        r['label'] = 'HI' if t<TIMES[0][0] else 'LO'
        return
    snap,label = min(TIMES,key=lambda x:abs(math.log2(t/x[0])))
    q = math.log2(t/snap)
    r.update(label=label,rounding_error=q,total_error=r['error']+q)


def plot(out,summary,valid,means):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes = plt.subplots(2,2,figsize=(11,7.2),layout='constrained')
    fig.suptitle(summary['identity']['kind'].upper()+'   /   '+summary['stage']+'   /   positive error = faster exposure')
    for ax,key,xlabel in zip(axes.flat[:3],['ref_ev100','temp_c','vbat_v'],
                             ['Reference EV100','Temperature (°C)','Loaded supply (V)']):
        ax.axhspan(-.3,.3,color='#edf4ed')
        ax.axhline(0,color='black',lw=.7)
        if key=='ref_ev100':
            ax.scatter([r[key] for r in valid],[r['base_error'] for r in valid],
                       color='#787e86',marker='x',s=20,label='Gain 1')
        for source,rows in by(valid,'source').items():
            ax.scatter([r[key] for r in rows],[r['error'] for r in rows],s=13,alpha=.7,label=source)
        ax.set(xlabel=xlabel,ylabel='Error (EV)')
    axes[0,0].legend(fontsize=8)
    ax = axes[1,1]
    ax.scatter([ref+err/2 for ref,err in means],[e for _,e in means],color='#116974',s=22)
    ax.axhline(summary['scene_means']['bias'],color='#213147')
    for limit in summary['agreement_limits']:
        ax.axhline(limit,ls='--',color='#be5931')
    ax.set(xlabel='Mean of reference and meter (EV100)',ylabel='Meter − reference (EV)',
           title='Bland–Altman, one point per scene')
    fig.savefig(out/'residuals.png',dpi=160)
    plt.close(fig)


def analyze(path,out,model_path=None):
    rows = read(path)
    identity = {k:rows[0][k] for k in IDENTITY}
    valid = [r for r in rows if r['result']=='OK']
    groups = by(valid,'scene')
    sessions = sorted(by(rows,'session'))
    scenes = sorted(by(rows,'scene'))
    if len(groups)<2:
        raise ValueError('need at least two usable scenes')
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    boot = session_bootstrap(groups)
    if model_path is None:
        stage = 'fit'
        offset = -st.mean(st.mean(r['base']-r['ref_ev100'] for r in g) for g in groups.values())
        model = dict(identity=identity, constants=VERSION, sessions=sessions, scenes=scenes,
                     fit_sha256=digest, offset_ev=offset, gain=2**offset,
                     gain_ci95=None if boot is None else np.quantile(2**(-boot),[.025,.975]).tolist())
    else:
        stage = 'validation'
        model = json.loads(model_path.read_text())
        if model['constants']!=VERSION or model['identity']!=identity:
            raise ValueError('model mismatch')
        if set(model['sessions']) & set(sessions) or set(model['scenes']) & set(scenes):
            raise ValueError('session or scene overlaps training data')
        offset = model['offset_ev']
        if not math.isfinite(offset) or not math.isclose(model['gain'],2**offset):
            raise ValueError('inconsistent model')
    for r in valid:
        predict(r,offset)
    means = [(g[0]['ref_ev100'],st.mean(r['error'] for r in g)) for g in groups.values()]
    errors = [err for _,err in means]
    bias, sd = st.mean(errors), st.stdev(errors)
    df = len(valid)-len(groups)
    repeat = math.sqrt(sum((r['error']-e)**2 for g,(_,e) in zip(groups.values(),means)
                           for r in g)/df) if df else None
    summary = dict(stage=stage,identity=identity,input_sha256=digest,fit_sha256=model['fit_sha256'],
                   sessions=len(sessions),attempts=len(rows),gain=model['gain'],
                   outcomes=Counter(r['result'] for r in rows),
                   scene_means=stats(errors),agreement_limits=[bias-1.96*sd,bias+1.96*sd],
                   scene_bias_ci95=None if boot is None else np.quantile(boot+offset,[.025,.975]).tolist(),
                   pooled_repeatability_ev=repeat,repeat_df=df,
                   individual={k:stats([r[k] for r in valid if k in r]) for k in
                               ('legacy_error','base_error','error','rounding_error','total_error')},
                   shutter_out_of_range=sum('total_error' not in r for r in valid),
                   by_source={k:stats([r['error'] for r in g]) for k,g in by(valid,'source').items()},
                   within_target_per_attempt=sum(abs(r['error'])<=.3 for r in valid)/len(rows))
    out.mkdir(parents=True,exist_ok=False)
    if stage=='fit':
        (out/'model.json').write_text(json.dumps(model,indent=2,allow_nan=False)+'\n')
    report = json.dumps(summary,indent=2,allow_nan=False)+'\n'
    (out/'summary.json').write_text(report)
    with (out/'readings.csv').open('w',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=FIELDS+'result codes lux base legacy_error base_error ev100 error seconds label rounding_error total_error'.split())
        writer.writeheader()
        writer.writerows(rows)
    plot(out,summary,valid,means)
    return summary


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['fit','validate'])
    parser.add_argument('csv',type=Path)
    parser.add_argument('out',type=Path,help='new output directory')
    parser.add_argument('--model',type=Path)
    args = parser.parse_args()
    if (args.action=='validate') != bool(args.model):
        parser.error('supply --model only and always for validate')
    try:
        summary = analyze(args.csv,args.out,args.model)
    except (ValueError,KeyError,OSError,OverflowError) as exc:
        parser.error(str(exc))
    print(summary['identity']['kind'],summary['stage'],'gain',summary['gain'],'see',args.out)
