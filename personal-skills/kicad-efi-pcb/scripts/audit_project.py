#!/usr/bin/env python3
"""Read saved KiCad board facts without editing files or imposing project rules."""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
from pathlib import Path
import re
import sys

TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|[()]|[^\s()"]+')


def parse(text):
    """Parse one S-expression for inspection; do not use this as a serializer."""
    stack, result, pos = [], None, 0
    while pos < len(text):
        if text[pos].isspace():
            pos += 1
            continue
        token = TOKEN.match(text, pos)
        if token is None:
            raise ValueError(f'Unsupported token at character {pos}')
        atom = token.group()
        pos = token.end()
        if atom == '(':
            if not stack and result is not None:
                raise ValueError('Multiple root expressions')
            node = []
            if stack:
                stack[-1].append(node)
            stack.append(node)
        elif atom == ')':
            if not stack:
                raise ValueError('Unbalanced closing parenthesis')
            result = stack.pop()
        else:
            if not stack:
                raise ValueError('Token outside S-expression')
            stack[-1].append(json.loads(atom) if atom.startswith('"') else atom)
    if stack or result is None:
        raise ValueError('Unbalanced or empty S-expression')
    return result


def kids(node, key):
    return [x for x in node if isinstance(x, list) and x and x[0] == key]


def first(node, key):
    return next(iter(kids(node, key)), [])


def val(node, key, default=None):
    item = first(node, key)
    return item[1] if len(item) > 1 else default


def coords(node, key='at'):
    item = first(node, key)
    return [float(x) for x in item[1:3]] if len(item) >= 3 else None


def net_name(node, codes):
    item = first(node, 'net')
    if len(item) >= 3:
        return item[2]
    if len(item) == 2:
        return codes.get(item[1], val(node, 'net_name', item[1]))
    return val(node, 'net_name', '')


def fingerprint(path):
    raw = path.read_bytes()
    return {'path': str(path), 'sha256': hashlib.sha256(raw).hexdigest(),
            'mtime_ns': path.stat().st_mtime_ns}


def stackup_entries(root):
    # KiCad 10 repeats material/thickness after each bare addsublayer token.
    for layer in kids(first(first(root, 'setup'), 'stackup'), 'layer'):
        sheets = [[]]
        for item in layer[2:]:
            if item == 'addsublayer':
                sheets.append([])
            else:
                sheets[-1].append(item)
        for index, fields in enumerate(sheets):
            entry = {'layer': layer[1], 'type': val(layer, 'type')}
            if len(sheets) > 1:
                entry['sublayer'] = index + 1
            for key in ('thickness', 'material', 'epsilon_r', 'loss_tangent'):
                entry[key] = val([None, *fields], key)
            yield entry


def inspect(board_path):
    board_path = Path(board_path).resolve()
    root = parse(board_path.read_text(encoding='utf-8-sig'))
    if root[0] != 'kicad_pcb':
        raise ValueError('Expected a kicad_pcb root expression')
    project_dir = board_path.parent
    pro_path = board_path.with_suffix('.kicad_pro')
    pro = json.loads(pro_path.read_text(encoding='utf-8-sig')) if pro_path.exists() else {}
    codes = {x[1]: x[2] for x in kids(root, 'net') if len(x) >= 3}
    facts = {'source': fingerprint(board_path), 'format_version': val(root, 'version'),
             'generator_version': val(root, 'generator_version'),
             'board_thickness_mm': val(first(root, 'general'), 'thickness')}
    if pro_path.exists():
        facts['project_source'] = fingerprint(pro_path)
    facts['copper_layers'] = [x[1] for x in first(root, 'layers')[1:]
                              if isinstance(x, list) and len(x) > 1 and x[1].endswith('.Cu')]
    facts['copper_layer_count'] = len(facts['copper_layers'])
    facts['stackup'] = list(stackup_entries(root))
    settings = pro.get('board', {}).get('design_settings', {})
    facts['saved_rules'] = settings.get('rules', {})
    facts['saved_rule_severities'] = settings.get('rule_severities', {})
    facts['saved_drc_exclusions'] = settings.get('drc_exclusions', [])
    facts['net_settings'] = pro.get('net_settings', {})
    facts['top_level_sheets'] = pro.get('schematic', {}).get('top_level_sheets', [])
    facts['schematic_files_in_directory'] = sorted(p.name for p in project_dir.glob('*.kicad_sch'))
    facts['custom_rules_file'] = (
        str(board_path.with_suffix('.kicad_dru')) if board_path.with_suffix('.kicad_dru').exists() else None)
    facts['outline_elements'] = [{
        'kind': x[0], 'uuid': val(x, 'uuid', val(x, 'tstamp')),
        **{k: coords(x, k) for k in ('start', 'mid', 'end', 'center') if first(x, k)},
        'points_mm': [[float(v) for v in p[1:3]] for p in kids(first(x, 'pts'), 'xy')],
    } for x in root if isinstance(x, list) and x and x[0].startswith('gr_')
        and val(x, 'layer') == 'Edge.Cuts']
    for item in facts['outline_elements']:
        if item['kind'] == 'gr_rect':
            item['rectangle_size_mm'] = [
                round(abs(a-b), 9) for a, b in zip(item['start'], item['end'])]
    fps = []
    for fp in kids(root, 'footprint') + kids(root, 'module'):
        props = {x[1]: x[2] for x in kids(fp, 'property') if len(x) >= 3}
        for t in kids(fp, 'fp_text'):
            if t[1] in ('reference', 'value'):
                props.setdefault(t[1].capitalize(), t[2])
        at = first(fp, 'at')
        fps.append({
            'reference': props.get('Reference', ''), 'value': props.get('Value', ''),
            'footprint': fp[1], 'uuid': val(fp, 'uuid', val(fp, 'tstamp')),
            'layer': val(fp, 'layer'), 'position_mm': coords(fp),
            'rotation_deg': float(at[3]) if len(at) > 3 else 0,
            'pads': [{
                'number': p[1], 'type': p[2], 'shape': p[3],
                'net': net_name(p, codes), 'local_position_mm': coords(p),
                'rotation_deg': float(first(p, 'at')[3]) if len(first(p, 'at')) > 3 else 0,
                'roundrect_rratio': float(val(p, 'roundrect_rratio', '0')),
                'size_mm': coords(p, 'size'), 'drill': first(p, 'drill')[1:],
                'layers': first(p, 'layers')[1:], 'zone_connect': val(p, 'zone_connect'),
            } for p in kids(fp, 'pad')],
        })
    facts['footprints'] = sorted(fps, key=lambda x: x['reference'])
    facts['zones'] = [{
        'uuid': val(z, 'uuid', val(z, 'tstamp')), 'name': val(z, 'name', ''),
        'net': net_name(z, codes), 'layer': val(z, 'layer'),
        'layers': first(z, 'layers')[1:], 'priority': val(z, 'priority', '0'),
        'minimum_thickness_mm': val(z, 'min_thickness'),
        'pad_connection': first(z, 'connect_pads')[1:],
        'fill_settings': first(z, 'fill')[1:],
        'saved_filled_polygon_count': len(kids(z, 'filled_polygon')),
    } for z in kids(root, 'zone')]
    for item, zone in zip(facts['zones'], kids(root, 'zone')):
        item['outline_points_mm'] = [
            [float(v) for v in p[1:3]]
            for polygon in kids(zone, 'polygon')
            for p in kids(first(polygon, 'pts'), 'xy')]
    stats = collections.defaultdict(collections.Counter)
    lengths = collections.Counter()
    for track in kids(root, 'segment'):
        net = net_name(track, codes)
        key = f'{val(track, "layer")} / {val(track, "width")} mm'
        stats[net][key] += 1
        lengths[net] += math.dist(coords(track, 'start'), coords(track, 'end'))
    facts['track_width_counts'] = {net: dict(c) for net, c in sorted(stats.items())}
    facts['straight_segment_lengths_mm'] = {n: round(v, 6) for n, v in sorted(lengths.items())}
    facts['arc_track_count'] = len(kids(root, 'arc'))
    facts['vias'] = [{
        'net': net_name(v, codes), 'position_mm': coords(v),
        'diameter_mm': val(v, 'size'), 'drill_mm': val(v, 'drill'),
        'layers': first(v, 'layers')[1:],
    } for v in kids(root, 'via')]
    facts['board_text'] = [
        {'text': t[1], 'layer': val(t, 'layer'), 'position_mm': coords(t)}
        for t in kids(root, 'gr_text')]
    facts['limits'] = [
        'Saved-file inventory only; no requirements, ERC, DRC or complete netlist comparison applied.',
        'Layer count, net names, dimensions and manufacturing minima are reported, not prescribed.',
        'Straight-segment lengths include branches and omit arcs, pad paths and vertical via length.',
        'Outline inventory does not establish a closed or manufacturable board boundary.',
        'Saved zone fills do not prove connectivity, minimum current path width or current capacity.',
        'No certification of impedance, thermal performance, component ratings or purchasing availability.',
    ]
    return facts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project', type=Path, help='Directory with one PCB, or an explicit .kicad_pcb file')
    parser.add_argument('--output', type=Path, help='Optional independent JSON report; otherwise print facts')
    args = parser.parse_args()
    board = args.project
    if board.is_dir():
        boards = list(board.glob('*.kicad_pcb'))
        if len(boards) != 1:
            parser.error('Specify the PCB file: directory does not contain exactly one .kicad_pcb.')
        board = boards[0]
    if board.suffix.lower() != '.kicad_pcb' or not board.is_file():
        parser.error('A saved .kicad_pcb file is required.')
    if args.output:
        if args.output.suffix.lower() != '.json':
            parser.error('Report output must use .json, never a project/schematic/PCB filename.')
        if args.output.exists() and args.output.resolve() == board.with_suffix('.kicad_pro').resolve():
            parser.error('Refusing to overwrite project configuration.')
    try:
        result = json.dumps(inspect(board), ensure_ascii=False, indent=2)
    except (ValueError, KeyError, IndexError, TypeError, OSError) as exc:
        parser.exit(2, f'Cannot inspect this saved format: {exc}\n')
    if args.output:
        args.output.write_text(result + '\n', encoding='utf-8')
        print(f'Read-only inventory saved: {args.output.resolve()}')
    else:
        if hasattr(sys.stdout, 'reconfigure'):
            sys.stdout.reconfigure(encoding='utf-8')
        print(result)


if __name__ == '__main__':
    main()
