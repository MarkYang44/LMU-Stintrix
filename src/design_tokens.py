"""Stintrix UI tokens. Logical pixels for Tk, relative text sizes for the web."""
import sys
from types import SimpleNamespace

FONT = SimpleNamespace(
    ui='PingFang SC' if sys.platform == 'darwin' else 'Microsoft YaHei UI',
    latin='Helvetica Neue' if sys.platform == 'darwin' else 'Segoe UI',
    mono='Menlo' if sys.platform == 'darwin' else 'Consolas',
    title=21, section=14, body=10, caption=9,
    web='-apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei UI", system-ui, sans-serif',
)
SPACE = SimpleNamespace(xs=4, sm=8, md=12, lg=16, xl=20, xxl=24, section=32)
RADIUS = SimpleNamespace(control=10, card=16, sheet=20)
SIZE = SimpleNamespace(compact=38, control=44, rail=232, row=44, sidebar_min=760)
GRID = SimpleNamespace(tablet=600, desktop=1024, split=720, dual=900, max_width=1320)
SHADOW = SimpleNamespace(card='0 2px 5px #00000006, 0 6px 24px #00000005',
                         sheet='0 16px 64px #00000030', depth=2)
# Keep colour values distinct within a theme. Tk recolours existing items by value.
# The original Endfield yellow is also the light theme's solid action fill.
# Separate dark fill and text so Tk can recolor them independently when switching.
BRAND_YELLOW = '#c6ca4c'
PALETTES = {
    'light': dict(BG='#e9e7e4', RAIL='#ddded6', CARD='#f6f5ef', FIELD='#e1e1d8',
                  EDGE='#c1c2b4', FG='#262425', MUTED='#606153', ACCENT='#5b600c',
                  HOVER='#e7e8da', SELECT='#e4e7ba', STRIPE='#efefe6', BUTTON=BRAND_YELLOW,
                  INK='#252324', BUTTON_HOVER='#d9de60', MARK='#959952', SHADOW='#dad9d3',
                  GREEN='#107448', RED='#b72236', BLUE='#1464a5'),
    'dark': dict(BG='#1a1a1c', RAIL='#171719', CARD='#262628', FIELD='#303032',
                 EDGE='#414143', FG='#eeede8', MUTED='#a4a49e', ACCENT=BRAND_YELLOW,
                 HOVER='#38383a', SELECT='#37392a', STRIPE='#29292b', BUTTON='#c7cb4c',
                 INK='#19191b', BUTTON_HOVER='#e1e574', MARK='#55583a', SHADOW='#101012',
                 GREEN='#34e59a', RED='#ff868f', BLUE='#52b5ff'),
}


def tokens_css(source):
    """Compile media boundaries at export time. CSS variables cannot drive @media."""
    values = {f'--{group}-{key.replace("_", "-")}': f'{value}px'
              for group, tokens in (('space', SPACE), ('radius', RADIUS), ('size', SIZE), ('grid', GRID))
              for key, value in vars(tokens).items()}
    values.update({'--font-ui': FONT.web, '--shadow-card': SHADOW.card, '--shadow-sheet': SHADOW.sheet})
    for role, size in (('title', 32), ('section', 21), ('body', 15), ('caption', 13)):
        values['--font-' + role] = f'{size / 16}rem'
    css = ':root{' + ''.join(f'{key}:{value};' for key, value in values.items()) + '}'
    for name in ('tablet', 'desktop'):
        css += ('@media(min-width:' + str(getattr(GRID, name)) + 'px){:root{'
                + ('--columns:8;--margin:var(--space-xl);--gutter:var(--space-lg)' if name == 'tablet'
                   else '--columns:12;--margin:var(--space-section);--gutter:var(--space-xxl)') + '}}')
        source = source.replace('@' + name + '-min', str(getattr(GRID, name)) + 'px')
    return source.replace('/*DESIGN_TOKENS*/', ':root{--columns:4;--margin:var(--space-lg);--gutter:var(--space-md)}' + css)
