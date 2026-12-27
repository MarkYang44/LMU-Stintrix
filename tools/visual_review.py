"""Render the shipping Tk and HTML views with disposable race fixtures, never the user's library."""
import argparse
import csv
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / '_local'
OUT = LOCAL / 'visual-review'
sys.path[:0] = [str(ROOT / 'src'), str(ROOT), str(LOCAL / 'design-tools')]
SIZES = {'desktop': (1440, 900), 'tablet': (820, 1024), 'mobile': (390, 844)}


def audit_tokens():
    from design_tokens import PALETTES
    if PALETTES['dark']['ACCENT'] != '#c6ca4c' or PALETTES['light']['BUTTON'] != '#c6ca4c':
        raise ValueError('Stintrix brand yellow changed')
    def luminance(color):
        rgb = [int(color[i:i+2], 16)/255 for i in (1, 3, 5)]
        return .05 + sum(weight*(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4)
                         for weight,v in zip((.2126,.7152,.0722), rgb))
    pairs = [('INK','BUTTON'), ('INK','BUTTON_HOVER')]
    pairs += [(label, bg) for label in ('FG','MUTED','ACCENT','RED')
              for bg in ('BG','RAIL','FIELD','CARD','SELECT')]
    for mode, colors in PALETTES.items():
        if len(set(colors.values())) != len(colors):
            raise ValueError(f'{mode} has ambiguous recolor tokens')
        for label, bg in pairs:
            low, high = sorted(luminance(colors[key]) for key in (label,bg))
            if high/low < 4.5:
                raise ValueError(f'{mode} {label}/{bg} contrast {high/low:.2f}')


def sample(root, *, laps_only=False):
    from tests.test_personal_records import FeatureTests
    from laps import export_fastest
    from paths import ASSETS
    tracks = ['Monza', 'Silverstone', 'Circuit de Spa-Francorchamps', 'Sebring', 'Imola',
              'Watkins Glen International', 'Fuji Speedway', 'Interlagos', 'Circuit de Barcelona',
              'Bahrain', 'Daytona', 'Laguna Seca']
    cars = ['Ferrari 296 LMGT3 Evo', 'BMW M4 LMGT3', 'Porsche 911 GT3 R LMGT3', 'Ford Mustang LMGT3']
    if laps_only:
        spa = 'Circuit de Spa-Francorchamps'
        tracks[:3] = [spa, spa + ' Endurance', spa]
    for i, track in enumerate(tracks):
        folder = FeatureTests().session(root, f'fixture-{i}', track=track, vehicle=cars[i % len(cars)],
                                        driver=f'Driver-{i}' if laps_only else 'Alex Chen',
                                        started_utc=f'2026-04-{20-i:02}T12:30:00Z',
                                        **({'track_layout':track} if laps_only else {}))
        if not i:
            first = folder
        if not i or (laps_only and i==1):
            path = folder / 'inputs.csv'
            with path.open(encoding='utf-8-sig', newline='') as f:
                reader = csv.DictReader(f)
                rows = list(reader)
            for row in rows:
                phase = float(row['lap_distance_m']) / 1000 * math.tau + i*.12
                row.update(throttle=max(0, min(1, math.cos(phase*3)*1.25+.5)),
                           brake=max(0, -math.cos(phase*3-.8)-.12), steering=.55*math.sin(phase*4))
            with path.open('w', encoding='utf-8', newline='') as f:
                writer = csv.DictWriter(f, reader.fieldnames)
                writer.writeheader()
                writer.writerows(rows)
        export_fastest(folder, ASSETS / 'compare.html')
    return first


def pages(root, first):
    from paths import ASSETS
    from guidebook import prepare, page_url
    from lap_comparison import export_pair
    from reporting import render_review
    from tests.test_evo_comparison314 import pair
    from laps import track_script
    guide = prepare(root)
    render_review(first, ASSETS, track_script(ASSETS))
    lmu = export_pair(root, [(first, 1), (first, 4)], ASSETS / 'compare.html')
    evo_root = root / 'Simulators/ac_evo'
    # Use contrasting traces so occlusion or an empty plot is visible in QA.
    folders = pair(evo_root)
    for i,folder in enumerate(folders):
        path = folder / 'inputs.csv'
        with path.open(encoding='utf-8', newline='') as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        for row in rows:
            phase = float(row['lap_distance_m']) / 5000 * math.tau + i*.11
            row.update(throttle=max(0,min(1,math.cos(phase*3)+.48)),
                       brake=max(0,-math.cos(phase*3-.83)-.18),
                       speed_kmh=172+66*math.sin(phase*3)+20*math.sin(phase*4))
        with path.open('w',encoding='utf-8',newline='') as f:
            writer = csv.DictWriter(f,reader.fieldnames)
            writer.writeheader()
            writer.writerows(rows)
    evo = export_pair(evo_root, [(f, 2) for f in folders], ASSETS / 'compare.html')
    return {'cars': page_url(guide, 'cars', theme='light'),
            'tracks': page_url(guide, 'tracks', theme='dark'),
            'review': (first / 'review.html').as_uri(),
            'laps': Path(lmu['comparison']).as_uri(), 'evo': Path(evo['comparison']).as_uri()}


AUDIT = """() => {
 const issues=[], root=document.documentElement, vw=root.clientWidth;
 const tokens=getComputedStyle(root);
 const tablet=parseFloat(tokens.getPropertyValue('--grid-tablet'));
 if(!tablet) issues.push('missing design tokens');
 const label=e=>e.id||e.className||e.tagName;
 if(root.scrollWidth>vw+1) issues.push('page overflow '+(root.scrollWidth-vw));
 const zoom=document.querySelectorAll('.toolbar #in, .toolbar #out');
 if(zoom.length===2 && Math.abs(zoom[0].getBoundingClientRect().top-zoom[1].getBoundingClientRect().top)>1)
   issues.push('split zoom controls');
 const tools=[...document.querySelectorAll('button, select, input:not([type=file]), .file-button, .lap-title')];
 const visible=e=>e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden';
 for(const e of tools.filter(visible)){
   const r=e.getBoundingClientRect();
   if(r.left < -1 || r.right>vw+1) issues.push('outside '+label(e));
   if(e.matches('button,.file-button') && e.scrollWidth>e.clientWidth+1) issues.push('clipped '+e.innerText);
   if(vw<tablet && e.matches('button,select,.file-button,input[type=search],.lap-title') && Math.min(r.width,r.height)<parseFloat(tokens.getPropertyValue('--size-control'))-.1)
     issues.push('target '+label(e));
 }
 for(const group of document.querySelectorAll('header,.filters,.actions,.tools,.toolbar,.cards,.chart-map,.review-grid,nav')){
   const siblings=[...group.children].filter(e=>visible(e)&&getComputedStyle(e).position!=='absolute');
   const boxes=siblings.map(e=>e.getBoundingClientRect());
   boxes.forEach((a,i)=>boxes.slice(i+1).forEach((b,j)=>{
     if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>1 && Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>1)
       issues.push('overlap '+label(siblings[i])+' / '+label(siblings[i+1+j]));
   }));
 }
 for (const el of document.querySelectorAll('h1,h2,h3,.copy,.chart-head,.lap-card,.heading,section,dialog[open]')){
   if(visible(el)&&el.scrollWidth>el.clientWidth+1) issues.push('content overflow '+label(el));
 }
 for(const img of document.querySelectorAll('img.media')){
   if(visible(img)&&img.getBoundingClientRect().top<innerHeight && !img.naturalWidth) issues.push('image '+img.alt);
 }
 return [...new Set(issues)];
}"""


def web(root, first, capture, *, laps_only=False):
    from playwright.sync_api import sync_playwright
    if laps_only:
        from paths import ASSETS
        from lap_comparison import export_pair
        items = [(first,1), (first.parent / 'fixture-1',1)]
        urls = {'laps': Path(export_pair(root,items,ASSETS/'compare.html')['comparison']).as_uri()}
    else:
        urls = pages(root, first)
    with sync_playwright() as api:
        for channel in ('msedge', 'chrome', None):
            try:
                browser = api.chromium.launch(channel=channel)
                break
            except Exception:
                if not channel:
                    raise
        for size, (w, h) in SIZES.items():
            for name, url in urls.items():
                page = browser.new_page(viewport={'width': w, 'height': h}, offline=True,
                                        reduced_motion='reduce', has_touch=size!='desktop')
                errors = []
                page.on('pageerror', lambda err: errors.append(str(err)))
                page.goto(url)
                page.wait_for_selector({'tracks':'.entry', 'cars':'.entry', 'laps':'.lap-card',
                                        'review':'#meta:not(:empty)', 'evo':'#cards section'}[name], timeout=6000)
                if name in ('laps','evo') and not (laps_only and size!='tablet'):
                    page.locator('#sl-theme').click()
                if name == 'tracks':
                    page.locator('#language').click()
                def snap(key):
                    page.evaluate('document.fonts.ready')
                    page.wait_for_timeout(280)
                    capture(key + '-' + size, page.screenshot(animations='disabled'), errors + page.evaluate(AUDIT))
                snap(name)
                if name in ('laps', 'evo') and (size != 'desktop' or laps_only):
                    if laps_only:
                        page.locator('#chart').focus()
                        page.keyboard.press('PageUp')
                        page.keyboard.press('+')
                    page.locator('#chart' if name=='laps' else '#lines').evaluate(
                        "e=>e.scrollIntoView({block:'center'})")
                    snap(name+'-chart')
                if name == 'cars':
                    page.locator('#toggle-filters').click()
                    page.locator('#class').select_option('GTE')
                    page.wait_for_selector('#cards .entry')
                    if page.locator('#cards .class-tag').all_text_contents() != ['GTE']*4:
                        errors.append('group filter')
                    if size=='mobile':
                        snap('filter')
                    page.locator('#toggle-filters').click()
                    page.locator('#reset').click()
                    page.locator('#search').fill('no-such-model')
                    page.wait_for_selector('#empty')
                    if size=='mobile':
                        snap('empty')
                    page.locator('#reset').click()
                    page.locator('#cards button[data-action=compare]').nth(0).click()
                    page.locator('#cards button[data-action=compare]').nth(1).click()
                    page.locator('#compare').click()
                    page.wait_for_selector('dialog[open]')
                    snap('comparison')
                    page.keyboard.press('Escape')
                page.close()
        browser.close()


def native(capture, *, laps_only=False):
    import tkinter as tk
    from PIL import ImageGrab
    from control_center import ControlCenter
    from control_video_widgets import Action
    errors = []
    with patch.object(ControlCenter, 'repair_windows_entry'):
        app = ControlCenter()
    win = app.root
    win.report_callback_exception = lambda kind, value, tb: errors.append(str(value))
    def pump(seconds):
        until = time.monotonic()+seconds
        while time.monotonic()<until:
            win.update()
            time.sleep(.012)
    def walk(node):
        for child in node.winfo_children():
            if child.winfo_ismapped():
                yield child
                yield from walk(child)
    try:
        for size in ('desktop','tablet'):
            w,h = SIZES[size]
            win.geometry(f'{w}x{h}+10+10')
            win.update()
            app.set_theme('light' if size=='desktop' else 'dark')
            for index, name in ((1,'sessions'),(5,'catalog'),(6,'records'),(4,'circuits'),
                                (3,'library'),(2,'settings'),(0,'run')):
                if index not in app.visible_pages:
                    continue
                if laps_only and index!=1:
                    continue
                if size=='tablet' and name=='catalog':
                    shell = app.shell
                    shell.sidebar_button.command()
                    pump(.25)
                    if not shell.side.winfo_ismapped():
                        errors.append('hidden navigation')
                    capture('navigation-tablet', ImageGrab.grab(window=win.winfo_id()), errors.copy())
                    nav=shell.navigation
                    y,height=nav.boxes[shell.page_ids.index(index)]
                    nav.event_generate('<ButtonPress-1>', x=20, y=int(y+height/2))
                    pump(.15)
                    if app.page!=index or shell.side.winfo_ismapped():
                        errors.append('sidebar selection')
                else:
                    app.show_page(index)
                pump(.65)
                if index == 1 and app.tree.get_children():
                    app.tree.selection_set(app.tree.get_children()[:3 if laps_only else 1])
                pump(.42)
                issues = errors.copy()
                if (win.winfo_width(), win.winfo_height()) != (w,h):
                    issues.append('actual size '+win.geometry())
                for child in walk(app.shell.stage):
                    if isinstance(child, Action):
                        x = child.winfo_rootx()-win.winfo_rootx()
                        if x < 0 or x+child.winfo_width()>win.winfo_width()+1:
                            issues.append('outside '+child.label)
                        if child.font.measure(child.cget('text'))>child.winfo_width():
                            issues.append('clipped '+child.label)
                if sys.platform not in ('win32', 'darwin'):
                    raise RuntimeError('Native screenshots need Windows or macOS')
                image = ImageGrab.grab(window=win.winfo_id())
                capture(name+'-'+size, image, issues)
                if laps_only:
                    app.review_actions['compare'].invoke()
                    pump(.6)
                    pair=app.lap_pair_window
                    controls=pair.pair_controls
                    if size=='tablet':
                        pair.geometry('860x720+10+10')
                    pump(.2)
                    assert len(controls['pool'])==3 and len(controls['state']['by_track'])==1
                    assert not controls['compare'].enabled and not any(v.get() for v in controls['events'].values())
                    capture('choose-'+size,ImageGrab.grab(window=pair.winfo_id()),errors.copy())
                    for i,slot in enumerate(('A','B')):
                        event=next(k for k,v in controls['state']['events'].items() if Path(v['folder']).name==f'fixture-{i}')
                        controls['events'][slot].set(event)
                        controls['event_boxes'][slot].event_generate('<<ComboboxSelected>>')
                    pump(.6)
                    assert controls['compare'].enabled
                    if size=='tablet':
                        app.toggle_language()
                        pump(.3)
                    capture('pair-'+size,ImageGrab.grab(window=pair.winfo_id()),errors.copy())
                    pair.destroy()
                if size == 'desktop' and name == 'catalog':
                    app.set_theme('dark')
                    pump(.35)
                    capture('catalog-dark-desktop', ImageGrab.grab(window=win.winfo_id()), errors.copy())
                    app.set_theme('light')
                    pump(.2)
    finally:
        app.close()
        if app.tasks.busy:
            win.mainloop()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--brief', action='store_true')
    parser.add_argument('--only', choices=('native','web'))
    parser.add_argument('--laps', action='store_true', help='Review the session picker and cross-session LMU lap comparison only')
    args = parser.parse_args()
    if args.brief:
        for rel in ('DESIGN.md', 'src/design_tokens.py', '.agents/skills/stintrix-design/SKILL.md'):
            print((ROOT/rel).read_text('utf-8'))
        return 0
    audit_tokens()
    from PIL import Image
    from io import BytesIO
    OUT.mkdir(parents=True, exist_ok=True)
    run = Path(tempfile.mkdtemp(prefix=time.strftime('%Y%m%d-%H%M%S-'), dir=OUT))
    print(run, flush=True)
    results = {}
    def capture(name, image, issues):
        if isinstance(image, bytes):
            image = Image.open(BytesIO(image))
        lo, hi = image.convert('L').getextrema()
        if hi-lo<25:
            issues.append('blank capture')
        image.save(run/(name+'.png'))
        results[name] = dict(size=image.size, issues=issues)
        print(name, image.size, issues or 'OK', flush=True)
    try:
        with tempfile.TemporaryDirectory(dir=LOCAL) as directory:
            os.environ['LMU_STINTRIX_DATA_DIR'] = directory
            root = Path(directory)
            first = sample(root,laps_only=args.laps)
            if args.only != 'web':
                native(capture,laps_only=args.laps)
            if args.only != 'native':
                web(root, first, capture,laps_only=args.laps)
    finally:
        from html import escape
        gallery = ['<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
                   '<title>Stintrix · Visual review</title>',
                   '<style>body{font:16px system-ui;margin:24px;color-scheme:light dark;background:Canvas;color:CanvasText}',
                   'main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,360px),1fr));gap:24px}',
                   'img{width:100%;height:360px;object-fit:contain;object-position:top}a{color:inherit}</style>',
                   '<h1>Stintrix · Visual review</h1><p><a href="report.json">自动检查结果</a> · 点击图片查看原始尺寸</p><main>']
        for name, result in results.items():
            status = escape(', '.join(result['issues'])) or '✓'
            gallery.append(f'<a href="{name}.png">{name} · {status}<p><img src="{name}.png" alt="{name}"></p></a>')
        (run/'index.html').write_text(''.join(gallery)+'</main>', encoding='utf-8')
        (run/'report.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    return int(not results or any(item['issues'] for item in results.values()))


if __name__ == '__main__':
    sys.exit(main())
