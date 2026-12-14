"""Synthetic fixtures for the pipeline only. No physical performance is inferred."""
from pathlib import Path
from tempfile import TemporaryDirectory
import csv
import json
import math
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'calibration'))
import analyze as a


def frame(code, counter=1):
    word = (code<<8) | (counter<<4)
    for i,mask in enumerate([0xfffffff0,0xaaaaaaa0,0x88888880,0x08080800]):
        word |= ((word&mask).bit_count()%2)<<i
    return f'{word:08x}'


def data(split):
    rows = []
    for i in range(6):
        for j in range(3):
            code = 2048<<i
            ref = math.log2(100*(code*.0004375)*2/(12.5*.08176))
            rows.append(dict(kind='synthetic',unit='test',optics='dummy',firmware='test',
                             reference='synthetic',session=split+str(i//2),scene=split+str(i),
                             sample=f'{i}_{j}',source='fixture',temp_c=20,vbat_v=3,
                             aperture=5.6,iso=100,ref_ev100=ref,status='OK',flags_hex='04',
                             raw_hex=frame(code,j)))
    return rows


def save(path,rows):
    with path.open('w',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=a.FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return path


class Pipeline(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.path=self.root/'test.csv'

    def test_end_to_end(self):
        cal = data('fit')
        fit = self.root/'fit'
        model = fit/'model.json'
        results = a.analyze(save(self.path,cal),fit)
        self.assertAlmostEqual(results['gain'],2)
        self.assertAlmostEqual(results['individual']['base_error']['bias'],-1)
        self.assertAlmostEqual(results['individual']['error']['rmse'],0)
        locked = model.read_bytes()
        rows = data('test')
        # Insert a known bias ONLY in the holdout, plus a repeatability perturbation.
        for r in rows:
            r['ref_ev100']+=.4
        rows[0]['raw_hex']=frame(4096)
        rows.extend([dict(rows[-1],sample='x',status='OVER',flags_hex='0c',raw_hex=''),
                     dict(rows[-1],sample='y',status='ERROR',raw_hex=''),
                     dict(rows[-1],sample='z',raw_hex=frame(16))])
        val = self.root/'val'
        stats = a.analyze(save(self.path,rows),val,model)
        self.assertEqual(locked,model.read_bytes())
        self.assertAlmostEqual(stats['individual']['error']['bias'],-.4+1/18)
        self.assertAlmostEqual(stats['pooled_repeatability_ev'],math.sqrt((2/3)/12))
        self.assertAlmostEqual(stats['within_target_per_attempt'],0.)
        self.assertEqual(stats['outcomes'],dict(OK=18,FLOOR=1,OVER=1,ERROR=1))
        self.assertEqual(len(stats['agreement_limits']),2)
        self.assertEqual(len(stats['scene_bias_ci95']),2)
        self.assertLessEqual(stats['individual']['rounding_error']['max_abs'],.529)
        self.assertTrue((val/'residuals.png').read_bytes().startswith(b'\x89PNG'))
        self.assertEqual(json.loads((val/'summary.json').read_text())['identity']['kind'],'synthetic')
        for field in ('session','scene','unit','optics','firmware','kind'):
            bad = data('val')
            for r in bad:
                if field in ('scene','session'):
                    r[field] = r[field].replace('val','fit')
                else:
                    r[field] = 'physical'
            with self.assertRaises(ValueError):
                a.analyze(save(self.path,bad),self.root/'bad',model)

    def test_reject(self):
        for changes in [dict(iso=0),dict(vbat_v='NaN'),dict(ref_ev100='inf'),dict(raw_hex='00000001'),
                        dict(raw_hex='90000000'),dict(flags_hex='0c'),dict(sample='0_1'),
                        dict(source='different'),dict(status='unknown')]:
            rows=data('bad')
            rows[0].update(changes)
            with self.assertRaises(ValueError):
                a.read(save(self.path,rows))
        with self.assertRaises(ValueError):
            a.read(save(self.path,[]))

    def test_decoder_and_shutters(self):
        self.assertEqual(a.decode(frame(0x8fffff,15)),268435200)
        self.assertEqual(len(a.TIMES),19)
        self.assertAlmostEqual(max(.5*math.log2(b[0]/c[0]) for c,b in zip(a.TIMES,a.TIMES[1:])),.529461,places=5)
        for t,label in a.TIMES[1:-1]:
            row = dict(iso=100,aperture=1,base=-math.log2(t),ref_ev100=1,lux=1)
            a.predict(row,0)
            self.assertEqual(row['label'],label)
            self.assertAlmostEqual(row['rounding_error'],0)


if __name__=='__main__':
    unittest.main()
