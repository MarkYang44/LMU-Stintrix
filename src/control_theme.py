"""Live Tk themes and their standalone offline HTML counterparts."""
from types import SimpleNamespace
from design_tokens import PALETTES, FONT, tokens_css

T=SimpleNamespace(**PALETTES['dark'], FONT=FONT.ui, LATIN=FONT.latin, MONO=FONT.mono, mode='dark')


def set_mode(mode):
    if not isinstance(mode,str):mode='dark'
    T.__dict__.update(PALETTES.get(mode,PALETTES['dark']))
    T.mode=mode if mode in PALETTES else 'dark'


def signal_colors(original,clean=False):
    # Keep the pure HUD's bright signals on black, even with a light desktop.
    return original if clean or T.mode=='dark' else (T.GREEN,T.RED,T.BLUE)


def load(path):
    import json
    try:
        value=json.loads(path.read_text(encoding='utf-8-sig'))
        mode=value.get('theme','dark') if isinstance(value,dict) else 'dark'
    except (OSError,ValueError):mode='dark'
    set_mode(mode)


def save(path,mode):
    from storage import atomic_json
    if mode not in PALETTES:raise ValueError('Unknown interface theme')
    from race_model import read_json
    value=read_json(path,{})
    if not isinstance(value,dict):value={}
    value.update(version=2,theme=mode)
    atomic_json(path,value)


def recolor(widget,previous):
    """Retint open auxiliary windows without recreating their controls or state."""
    mapping={color:PALETTES[T.mode][key] for key,color in PALETTES[previous].items()}
    options=widget.configure()
    for key in ('background','foreground','activebackground','activeforeground','selectcolor',
                'insertbackground','disabledbackground','disabledforeground','readonlybackground','selectbackground','selectforeground'):
        if key in options:
            current=str(widget.cget(key))
            color=mapping.get(current)
            if 'background' in key and current==PALETTES[previous]['BG']:color=T.BG
            if 'foreground' in key and current==PALETTES[previous]['ACCENT']:color=T.ACCENT
            if 'foreground' in key and current==PALETTES[previous]['INK']:color=T.INK
            if 'foreground' in key and current==PALETTES[previous]['FG']==PALETTES[previous]['INK']:
                background=str(widget.cget('background')) if 'background' in options else ''
                color=T.INK if background in (T.BUTTON,T.BUTTON_HOVER) else T.FG
            if color:widget.configure(**{key:color})
    import tkinter as tk
    if isinstance(widget,tk.Canvas):
        for item in widget.find_all():
            for key in ('fill','outline'):
                try:current=widget.itemcget(item,key)
                except tk.TclError:continue
                if current in mapping:
                    color=mapping[current]
                    if current==PALETTES[previous]['ACCENT']:color=T.ACCENT
                    if widget.type(item)=='text' and current==PALETTES[previous]['INK']:color=T.INK
                    if widget.type(item)=='text' and current==PALETTES[previous]['FG']==PALETTES[previous]['INK']:color=T.INK if getattr(widget,'primary',False) else T.FG
                    widget.itemconfigure(item,**{key:color})
    for child in widget.winfo_children():recolor(child,previous)
    if widget.__class__.__name__ in ('Field','SearchField','Select','Switch','Pill','Action','Result','Danger','Navigation','LaunchArtwork','SessionList','Segmented'):
        widget.paint()



def web_script(assets):
    """Embed both palettes so exported HTML remains completely standalone."""
    import json
    from paths import data_directory
    mode=T.mode
    try:
        value=json.loads((data_directory()/'interface_settings.json').read_text(encoding='utf-8-sig'))
        candidate=value.get('theme') if isinstance(value,dict) else None
        if isinstance(candidate,str) and candidate in PALETTES:mode=candidate
    except (OSError,ValueError):pass
    return tokens_css((assets/'interface_theme.js').read_text(encoding='utf-8')).replace('/*UI_PALETTES*/null',json.dumps(PALETTES)).replace("/*UI_MODE*/'dark'",json.dumps(mode))
