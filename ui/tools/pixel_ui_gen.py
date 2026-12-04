#!/usr/bin/env python3
"""T2 웹 UI의 한국풍 16비트 픽셀 아트를 만드는 표준 도구.

생성(images)과 후처리를 한 파이프라인으로 묶어, 같은 사양(pixel_style.json)에서
항상 같은 픽셀 격자와 같은 색 팔레트가 나오게 한다.

  python3 ui/tools/pixel_ui_gen.py --list
  python3 ui/tools/pixel_ui_gen.py --category portrait --target 01 --dry-run
  python3 ui/tools/pixel_ui_gen.py --category portrait --target 01
  python3 ui/tools/pixel_ui_gen.py --category bg_lounge            # 원본을 픽셀화만
  python3 ui/tools/pixel_ui_gen.py --category seat_char --target seat_tiger   # 좌석 캐릭터 한 명
  python3 ui/tools/pixel_ui_gen.py --all --force
  python3 ui/tools/pixel_ui_gen.py --verify                        # 해시 + 규격(크기·격자·투명) 대조

파이프라인
  1) 생성 모드(edit/new): pixel_style.json 의 카테고리 프롬프트로 `images` 실행.
     edit 은 기존 에셋을 밑그림으로 써서 구도·투명 배경을 유지한다.
  2) 정규화(모든 모드): 긴 변 기준 native_width 로 BOX 다운스케일 → 고정 팔레트로
     quantize(dither=none) → 원본과 똑같은 크기로 NEAREST 업스케일.
     알파는 native 해상도에서 0/255 로 다듬어 실루엣을 칼같이 만든다.
  3) 원본 파일 경로(dest)에 덮어쓰고 manifest 에 프롬프트·파라미터·해시를 남긴다.

불변 규칙
  - dest 의 픽셀 크기는 항상 원본과 같다(새 에셋은 사양의 out_size). CSS·JS 가 쓰는 좌표·비율을 건드리지 않는다.
  - 왼쪽 위 픽셀 격자는 항상 같다: native_width 는 카테고리/에셋 단위로 고정.
  - 생성 자체는 모델에 따라 조금씩 달라질 수 있다. 그래서 '정규화'를 고정해
    결과의 격자·팔레트가 매번 같게 만들고, manifest 해시로 확인한다.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys

from PIL import Image, ImageChops, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))          # 저장소 루트
DEFAULT_CONFIG = os.path.join(HERE, 'pixel_style.json')
MANIFEST = os.path.join(HERE, 'pixel_manifest.json')
TMP_DIR = os.path.join(ROOT, '.pixel_tmp')
RESAMPLE_IN = {'BOX': Image.Resampling.BOX, 'NEAREST': Image.Resampling.NEAREST,
               'BILINEAR': Image.Resampling.BILINEAR, 'LANCZOS': Image.Resampling.LANCZOS}
RESAMPLE_OUT = {'NEAREST': Image.Resampling.NEAREST, 'BOX': Image.Resampling.BOX}
FORMAT_EXT = {'png': '.png', 'webp': '.webp'}


def load_config(path):
    with open(path, encoding='utf-8') as f:
        cfg = json.load(f)
    colors = [c.strip() for c in cfg['colors']]
    if len(colors) < 8 or len(colors) > 256:
        raise SystemExit('색 팔레트는 8~256색이어야 합니다(현재 %d).' % len(colors))
    for c in colors:
        if not (len(c) == 7 and c.startswith('#')):
            raise SystemExit('잘못된 색 값: %r' % c)
    cfg['_palette'] = build_palette(colors)
    return cfg


def build_palette(colors):
    """고정 팔레트(P 모드 1xN 이미지). quantize(palette=...) 에 그대로 쓴다."""
    pal = Image.new('P', (1, 1))
    flat = []
    for c in colors:
        flat.extend(int(c[i:i + 2], 16) for i in (1, 3, 5))
    flat.extend([0] * (768 - len(flat)))
    pal.putpalette(flat)
    return pal


def asset_paths(asset):
    src = os.path.join(ROOT, asset['source']) if asset.get('source') else None
    dest = os.path.join(ROOT, asset['dest'])
    return src, dest


def prompt_for(cfg, category, asset):
    style = cfg['style']
    text = ' '.join([
        category['prompt_prefix'].format(style_prefix=style['prompt_prefix'], subject=asset['subject'])
        if '{style_prefix}' in category['prompt_prefix'] else category['prompt_prefix'],
        asset.get('prompt', ''),
        category['prompt_suffix'].format(style_suffix=style['prompt_suffix'])
        if '{style_suffix}' in category['prompt_suffix'] else category['prompt_suffix'],
    ])
    return ' '.join(text.split())


def run_images(prompt, edit_path, out_path, quiet=False):
    cmd = ['images', prompt, '--out', out_path]
    if edit_path:
        cmd += ['--edit', edit_path]
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    if not quiet:
        print('  images' + (' --edit' if edit_path else '') + ' → ' + os.path.relpath(out_path, ROOT))
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if proc.returncode != 0:
        raise SystemExit('images 실패(%d): %s' % (proc.returncode, proc.stderr.strip()[:400]))
    payload = None
    for line in reversed(proc.stdout.splitlines()):
        line = line.strip()
        if line.startswith('{'):
            try:
                payload = json.loads(line)
                break
            except json.JSONDecodeError:
                continue
    if not payload or not payload.get('ok'):
        raise SystemExit('images 응답을 해석할 수 없습니다: %s' % proc.stdout[-400:])
    path = payload.get('data', {}).get('path')
    if not path:
        raise SystemExit('images 가 경로를 돌려주지 않았습니다: %s' % payload)
    if not os.path.isabs(path):
        path = os.path.join(ROOT, path)
    if not os.path.exists(path):
        alt = os.path.join('/workspace', payload['data']['path'])
        if os.path.exists(alt):
            path = alt
        else:
            raise SystemExit('images 결과 파일이 없습니다: %s' % path)
    return path


def key_background(im, tolerance=26):
    """생성 결과가 불투명 배경으로 돌아왔을 때, 테두리와 이어진 배경만 투명하게 판다.

    눈동자처럼 외곽선 안에 갇힌 흰색은 테두리와 이어져 있지 않으므로 남는다.
    픽셀 아트는 가장자리가 칼같아야 하므로 반투명 대신 0/255 두 값만 쓴다.
    """
    rgb = im.convert('RGB')
    w, h = rgb.size
    corners = [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]
    px = rgb.load()
    samples = [px[x, y] for x in range(w) for y in (0, h - 1)]
    samples += [px[x, y] for y in range(h) for x in (0, w - 1)]
    bg = tuple(sorted(s[i] for s in samples)[len(samples) // 2] for i in range(3))
    diff = ImageChops.difference(rgb, Image.new('RGB', (w, h), bg))
    r, g, b = diff.split()
    mx = ImageChops.lighter(ImageChops.lighter(r, g), b)
    near = mx.point(lambda v: 0 if v <= tolerance else 255)   # 0 = 배경 후보
    fill = near.copy()
    for pt in corners:
        if fill.getpixel(pt) == 0:
            ImageDraw.floodfill(fill, pt, 128, thresh=0)
    alpha = fill.point(lambda v: 0 if v == 128 else 255)
    out = rgb.convert('RGBA')
    out.putalpha(ImageChops.multiply(im.convert('RGBA').getchannel('A'), alpha))
    return out


def fit_contain(im, box, anchor='bottom'):
    """알파 실루엣을 잘라 box(native px) 안에 비율 유지해 넣는다(늘리지 않는다).

    생성 결과는 캐릭터가 프레임을 얼마나 채우는지 매번 다르다. 그래서 실루엣
    경계로 잘라낸 뒤 box 안에 맞춰 넣어, 9종이 같은 키 기준으로 서게 한다.
    """
    w, h = box
    bbox = im.getchannel('A').getbbox()
    if bbox:
        im = im.crop(bbox)
    sw, sh = im.size
    if not sw or not sh:
        return Image.new('RGBA', (w, h), (0, 0, 0, 0))
    scale = min(w / sw, h / sh)
    nw = max(1, min(w, round(sw * scale)))
    nh = max(1, min(h, round(sh * scale)))
    content = im.resize((nw, nh), Image.Resampling.BOX)
    canvas = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    x = (w - nw) // 2
    y = h - nh if anchor == 'bottom' else (h - nh) // 2
    canvas.paste(content, (x, max(0, y)), content)
    return canvas


def normalize(src_path, dest_path, category, native_width, fmt=None, quantize=None, out_size=None,
              native_box=None):
    """원본 구도를 유지한 채 픽셀 격자·팔레트만 고정한다. 결과 크기 = out_size(없으면 원본)."""
    im = Image.open(src_path)
    im.load()
    size = tuple(out_size) if out_size else im.size
    fmt = (fmt or category.get('format') or os.path.splitext(dest_path)[1].lstrip('.')).lower()
    native_width = int(native_width or category['native_width'])
    if category.get('alpha_key'):
        im = key_background(im, int(category['alpha_key'].get('tolerance', 26))
                            if isinstance(category['alpha_key'], dict) else 26)
    has_alpha = im.mode in ('RGBA', 'LA') or (im.mode == 'P' and 'transparency' in im.info)

    if native_box:
        # 실루엣을 잘라 고정 크기 native 격자에 앉힌다(비율 유지, 아래 맞춤).
        anchor = (category.get('fit') or {}).get('anchor', 'bottom')
        im = fit_contain(im.convert('RGBA'), native_box, anchor)
        rgb = im.convert('RGB')
        alpha = im.getchannel('A')
        native_w, native_h = native_box
    else:
        native_w = max(8, min(size[0], native_width))
        native_h = max(8, round(size[1] * native_w / size[0]))
        rgb = im.convert('RGB')
        alpha = im.convert('RGBA').getchannel('A') if has_alpha else None

    small = rgb.resize((native_w, native_h), RESAMPLE_IN[category.get('resample', 'BOX')])
    if (quantize if quantize is not None else category.get('quantize', True)):
        small = small.quantize(palette=category['_palette'], dither=Image.Dither.NONE).convert('RGB')
    big = small.resize(size, RESAMPLE_OUT[category.get('upscale', 'NEAREST')])

    if alpha is not None:
        small_a = alpha.resize((native_w, native_h), Image.Resampling.BOX)
        small_a = small_a.point(lambda v: 255 if v >= 96 else 0)
        big_a = small_a.resize(size, Image.Resampling.NEAREST)
        out = big.convert('RGBA')
        out.putalpha(big_a)
    else:
        out = big

    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    kwargs = {'optimize': True} if fmt == 'png' else {'lossless': True, 'method': 6}
    out.save(dest_path, fmt.upper(), **kwargs)
    return {
        'size': list(size),
        'native': [native_w, native_h],
        'format': fmt,
        'block': round(size[0] / native_w, 3),
        'colors': len(out.convert('RGB').getcolors(maxcolors=1 << 20) or []),
    }


def spec_report(cfg, asset, path):
    """파일이 사양(크기·격자·투명)에 맞는지 확인한다. --verify 가 해시와 함께 본다."""
    from PIL import Image
    problems = []
    with Image.open(path) as im:
        size = im.size
        mode = im.mode
        alpha = im.getchannel('A') if mode in ('RGBA', 'LA') else None
        bbox = alpha.getbbox() if alpha is not None else None
    want = tuple(asset.get('out_size') or ())
    if want and size != want:
        problems.append('크기 %dx%d (사양 %dx%d)' % (size[0], size[1], want[0], want[1]))
    box = asset.get('native_box')
    if box:
        ratio = size[0] / size[1]
        want_ratio = box[0] / box[1]
        if abs(ratio - want_ratio) > 0.02:
            problems.append('비율 %.3f (격자 %.3f)' % (ratio, want_ratio))
    if asset['category'] == 'seat_char':
        if alpha is None:
            problems.append('알파 없음')
        elif not bbox:
            problems.append('빈 그림')
        elif bbox[2] - bbox[0] < want[0] * 0.5:
            problems.append('실루엣 폭 %dpx (너무 좁음)' % (bbox[2] - bbox[0]))
    return problems


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def load_manifest():
    if not os.path.exists(MANIFEST):
        return {'version': 1, 'assets': {}}
    with open(MANIFEST, encoding='utf-8') as f:
        return json.load(f)


def save_manifest(man):
    with open(MANIFEST, 'w', encoding='utf-8') as f:
        json.dump(man, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write('\n')


def select_assets(cfg, args):
    cats = cfg['categories']
    out = []
    for a in cfg['assets']:
        if args.category and args.category != 'all' and a['category'] != args.category:
            continue
        if args.target and a['target'] != args.target:
            continue
        out.append(a)
    return out


def print_dry_run(cfg, category, asset, native_width):
    print('target   : %s (%s)' % (asset['target'], asset['category']))
    print('source   : %s' % (asset.get('source') or '(새로 생성)'))
    print('dest     : %s' % asset['dest'])
    print('mode     : %s' % category.get('mode', 'edit'))
    print('prompt   : %s' % prompt_for(cfg, category, asset))
    if asset.get('native_box'):
        print('native   : %dx%d 칸에 실루엣을 비율 유지해 %s 맞춤 → quantize %d색 → NEAREST'
              % (asset['native_box'][0], asset['native_box'][1],
                 (category.get('fit') or {}).get('anchor', 'bottom'),
                 len(cfg['colors'])))
    else:
        print('native   : %d px wide (BOX) → quantize %d색 (dither=%s) → NEAREST → 원본 크기 유지'
              % (native_width, len(cfg['colors']), cfg.get('dither', 'none')))
    print('format   : %s' % category.get('format', 'png'))
    print()


def main(argv=None):
    ap = argparse.ArgumentParser(description='T2 한국풍 16비트 픽셀 에셋 생성·정규화')
    ap.add_argument('--config', default=DEFAULT_CONFIG)
    ap.add_argument('--category', default=None,
                    help='portrait|bg_airport|bg_lounge|bg_table|card_badge|mockup|all')
    ap.add_argument('--target', default=None, help='에셋 이름(예: 01, hanok, card_featured)')
    ap.add_argument('--all', action='store_true', help='--category all 과 같다')
    ap.add_argument('--source', default=None, help='이번 실행에서만 쓸 밑그림 경로')
    ap.add_argument('--out', default=None, help='이번 실행에서만 쓸 저장 경로')
    ap.add_argument('--native-width', type=int, default=None, help='픽셀 격자 가로 크기(px)')
    ap.add_argument('--no-generate', action='store_true', help='images 없이 원본을 정규화만')
    ap.add_argument('--dry-run', action='store_true', help='명령·프롬프트만 출력')
    ap.add_argument('--force', action='store_true', help='이미 있어도 다시 만든다')
    ap.add_argument('--verify', action='store_true', help='manifest 해시와 실제 파일을 대조')
    ap.add_argument('--list', action='store_true', help='에셋 목록')
    ap.add_argument('--quiet', action='store_true', help='images 실행 로그를 줄인다')
    args = ap.parse_args(argv)

    cfg = load_config(args.config)
    if args.all:
        args.category = 'all'

    if args.list:
        for a in cfg['assets']:
            print('%-14s %-12s %s' % (a['category'], a['target'], a['dest']))
        return 0

    man = load_manifest()
    if args.verify:
        by_dest = {a['dest']: a for a in cfg['assets']}
        bad = 0
        for dest, rec in sorted(man['assets'].items()):
            path = os.path.join(ROOT, dest)
            if not os.path.exists(path):
                print('MISSING %s' % dest); bad += 1; continue
            got = sha256(path)
            ok = got == rec.get('sha256')
            notes = spec_report(cfg, by_dest[dest], path) if dest in by_dest else []
            print('%s %s%s' % ('OK  ' if ok and not notes else 'DIFF', dest,
                               ('  ' + '; '.join(notes)) if notes else ''))
            bad += 0 if ok and not notes else 1
        print('%d개 확인, %d개 불일치 (해시·규격)' % (len(man['assets']), bad))
        return 1 if bad else 0

    if not args.category:
        ap.error('--category 또는 --list 를 지정하세요. (--category all 로 전체)')

    assets = select_assets(cfg, args)
    if not assets:
        raise SystemExit('해당하는 에셋이 없습니다: category=%s target=%s' % (args.category, args.target))

    done = 0
    for asset in assets:
        category = cfg['categories'][asset['category']]
        category['_palette'] = cfg['_palette']
        native_width = args.native_width or asset.get('native_width') or category['native_width']
        src, dest = asset_paths(asset)
        if args.source:
            src = os.path.abspath(args.source)
        if args.out:
            dest = os.path.abspath(args.out)

        if args.dry_run:
            print_dry_run(cfg, category, asset, native_width)
            continue

        if os.path.exists(dest) and not args.force and not args.out:
            print('skip %s (이미 있음, --force 로 다시)' % os.path.relpath(dest, ROOT))
            continue

        # 목표 크기는 항상 '원래 dest 파일'의 크기다. CSS/JS 좌표가 여기에 맞춰져 있다.
        out_size = None
        for probe in (dest, src):
            if probe and os.path.exists(probe):
                try:
                    with Image.open(probe) as im_probe:
                        out_size = im_probe.size
                    break
                except Exception:
                    pass

        if not asset.get('source'):
            # 새로 만드는 에셋은 사양에 적힌 출력 크기를 쓴다(지킬 원본이 없으므로).
            osz = asset.get('out_size') or category.get('out_size')
            if osz:
                out_size = tuple(osz)

        mode = 'normalize' if args.no_generate else category.get('mode', 'edit')
        print('[%s] %s (%s)' % (asset['category'], asset['target'], mode))
        native_box = tuple(asset['native_box']) if asset.get('native_box') else None
        base = src
        if mode in ('edit', 'new') and not args.no_generate:
            if mode == 'edit' and not (src and os.path.exists(src)):
                raise SystemExit('밑그림이 없습니다: %s (--no-generate 로 정규화만 하려면 그 플래그 사용)' % src)
            tmp = os.path.join(TMP_DIR, '%s_%s.png' % (asset['category'], asset['target']))
            base = run_images(prompt_for(cfg, category, asset), src if mode == 'edit' else None, tmp,
                              quiet=args.quiet)
        if not base or not os.path.exists(base):
            raise SystemExit('밑그림이 없습니다: %s' % base)

        info = normalize(base, dest, category, native_width, out_size=out_size, native_box=native_box)
        rec = {
            'category': asset['category'],
            'mode': mode,
            'prompt': prompt_for(cfg, category, asset),
            'source': os.path.relpath(base, ROOT) if base.startswith(ROOT) else base,
            'origin': asset.get('source'),
            'native_width': info['native'][0],
            'palette_size': len(cfg['colors']),
            'dither': cfg.get('dither', 'none'),
            'size': info['size'],
            'sha256': sha256(dest),
        }
        man['assets'][os.path.relpath(dest, ROOT)] = rec
        save_manifest(man)
        print('  saved %s  %dx%d → %dx%d  (%d색 팔레트)'
              % (os.path.relpath(dest, ROOT), info['size'][0], info['size'][1],
                 info['native'][0], info['native'][1], len(cfg['colors'])))
        done += 1

    if not args.dry_run:
        print('%d개 완료. manifest: %s' % (done, os.path.relpath(MANIFEST, ROOT)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
