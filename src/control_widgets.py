"""Adaptive surfaces and animated controls, using the lightweight Tk runtime."""
from i18n import tr
import ctypes
import tkinter as tk
from control_theme import T
from design_tokens import FONT, SPACE, RADIUS, SIZE, SHADOW, GRID
from tkinter import font as tkfont
from control_motion import Motion,blend,keyboard_action



def scale(widget):return max(1,float(widget.winfo_fpixels('1i'))/96)


def release(variable):
    """Unset a Tk variable on the GUI thread.

    Widgets form reference cycles, so their variables may otherwise be
    finalised by the garbage collector on a worker thread, where Tcl calls
    stall for a second each before failing.
    """
    try:variable.__del__()
    except (tk.TclError,RuntimeError):pass
    variable._tk=None


def release_with(widget,variable):
    """Release variable once widget is destroyed (after the widget's own clean-up)."""
    widget.bind('<Destroy>',lambda e:release(variable) if e.widget is widget else None,add='+')
def px(widget,value):return round(value*scale(widget))


def rounded(canvas,x,y,w,h,r,**kwargs):
    """Shared rounded outline with stable points for animated Tk canvases."""
    return canvas.create_polygon(*polygon_points(x,y,w,h,r),**kwargs)


def polygon_points(x,y,w,h,r):
    # Five samples per quarter; also works for callers that update an existing polygon.
    w,h=max(0,w),max(0,h)
    r=max(0,min(r,w/2,h/2))
    a,b,c=r*.07612,r*.29289,r*.61732
    right,bottom=x+w,y+h
    return (x+r,y,right-r,y,right-c,y+a,right-b,y+b,right-a,y+c,right,y+r,
            right,bottom-r,right-a,bottom-c,right-b,bottom-b,right-c,bottom-a,right-r,bottom,
            x+r,bottom,x+c,bottom-a,x+b,bottom-b,x+a,bottom-c,x,bottom-r,
            x,y+r,x+a,y+c,x+b,y+b,x+c,y+a)


def glyph(canvas,kind,cx,cy,s,color):
    """Small drawn icons (moon, sun), so no platform needs an icon font."""
    import math
    if kind=='moon':
        # A crescent: the outer disc minus an offset disc of the same radius.
        r=6.5*s;ix,iy=cx+r*.62,cy-r*.42;n=48
        def ring(x,y):return [(x+r*math.cos(2*math.pi*i/n),y+r*math.sin(2*math.pi*i/n)) for i in range(n)]
        def run(points,keep):
            start=next((i for i in range(n) if keep(points[i]) and not keep(points[i-1])),None)
            if start is None:return []
            out=[]
            for k in range(n):
                point=points[(start+k)%n]
                if not keep(point):break
                out.append(point)
            return out
        outer=run(ring(cx,cy),lambda p:math.hypot(p[0]-ix,p[1]-iy)>r)
        inner=run(ring(ix,iy),lambda p:math.hypot(p[0]-cx,p[1]-cy)<r)
        if outer and inner and math.dist(outer[-1],inner[0])>math.dist(outer[-1],inner[-1]):inner.reverse()
        points=[value for point in outer+inner for value in point]
        if len(points)>=6:canvas.create_polygon(*points,fill=color,outline='')
    elif kind=='sun':
        r=3.4*s;canvas.create_oval(cx-r,cy-r,cx+r,cy+r,fill=color,outline='')
        for i in range(8):
            a=math.pi*i/4;inner,outer=5.4*s,7.8*s
            canvas.create_line(cx+inner*math.cos(a),cy+inner*math.sin(a),cx+outer*math.cos(a),cy+outer*math.sin(a),fill=color,width=max(1,1.4*s),capstyle='round')


class Link(tk.Label):
    """A quiet text action for secondary commands beside a result line.

    It underlines on hover and focus, answers Return and Space, and dims
    while unavailable; ``label`` keeps its untranslated caption.
    """
    def __init__(self,parent,text,command,size=9):
        self.size=size;self.label=text;self.command=command;self.enabled=True;self.hovered=False
        super().__init__(parent,text=tr(text),bg=parent.cget('bg'),fg=T.ACCENT,font=(T.FONT,size),cursor='hand2',takefocus=True,padx=0,pady=0,bd=0,highlightthickness=0)
        self.bind('<Enter>',lambda _:self.mark(True));self.bind('<Leave>',lambda _:self.mark(False))
        self.bind('<FocusIn>',lambda _:self.paint());self.bind('<FocusOut>',lambda _:self.paint())
        self.bind('<Button-1>',lambda _:(self.focus_set(),self.invoke()));self.bind('<Return>',lambda _:keyboard_action(self,self.invoke));self.bind('<space>',lambda _:keyboard_action(self,self.invoke))
    def mark(self,value):self.hovered=value;self.paint()
    def paint(self):
        try:focused=self.focus_get() is self
        except (KeyError,tk.TclError):focused=False
        active=self.enabled and (self.hovered or focused)
        super().configure(fg=(T.FG if active else T.ACCENT) if self.enabled else T.MUTED,font=(T.FONT,self.size,'underline') if active else (T.FONT,self.size),cursor='hand2' if self.enabled else '')
    def invoke(self):
        if self.enabled and self.command:self.command()
    def configure(self,cnf=None,**kwargs):
        if isinstance(cnf,dict):kwargs={**cnf,**kwargs};cnf=None
        # Queries (no options, or one option name) answer like any Label.
        if not kwargs:return super().configure(cnf)
        if 'state' in kwargs:
            self.enabled=kwargs.pop('state')!='disabled';kwargs['takefocus']=self.enabled
        if 'text' in kwargs:self.label=kwargs['text'];kwargs['text']=tr(kwargs['text'])
        result=super().configure(**kwargs)
        self.paint();return result
    config=configure
    def cget(self,key):
        if key=='state':return 'normal' if self.enabled else 'disabled'
        return super().cget(key)


class Pill(tk.Canvas):
    def __init__(self,parent,text,command,width=140,primary=False):
        self.s=scale(parent);self.font=tkfont.Font(parent,family=T.FONT,size=FONT.body,weight='bold')
        width=max(width*self.s,self.font.measure(tr(text))+36*self.s)
        super().__init__(parent,width=round(width),height=px(parent,SIZE.control),bg=parent.cget('bg'),highlightthickness=0,cursor='hand2',takefocus=True)
        self.primary=primary;self.command=command;self.label=text;self.amount=0;self.pressed=False;self.press_amount=0.;self.focused=False;self.motion=Motion(self)
        self.bind('<Configure>',lambda _:self.paint())
        self.bind('<Enter>',lambda _:self.hover(1));self.bind('<Leave>',lambda _:self.hover(0))
        self.bind('<ButtonPress-1>',self.press);self.bind('<ButtonRelease-1>',self.release)
        self.bind('<Return>',lambda _:keyboard_action(self,self.command));self.bind('<space>',lambda _:keyboard_action(self,self.command))
        self.bind('<FocusIn>',lambda _:self.focus(True));self.bind('<FocusOut>',lambda _:self.focus(False))
        self.bind('<Destroy>',self.dispose,add='+')
    def dispose(self,event):
        if event.widget is self:self.font.__del__();self.font.delete_font=False
    def focus(self,value):self.focused=value;self.paint()
    def hover(self,target):
        start=self.amount
        def paint(t):self.amount=start+(target-start)*t;self.paint()
        self.motion.animate('hover',paint,125,curve='hover')
    def press(self,_):
        self.pressed=True;self.focus_set();self.press_to(1,100);self.paint()
    def press_to(self,target,duration):
        start=self.press_amount
        def frame(t):self.press_amount=start+(target-start)*t;self.paint()
        self.motion.animate('press',frame,duration)
    def release(self,event):
        fire=self.pressed and 0<=event.x<self.winfo_width() and 0<=event.y<self.winfo_height()
        self.pressed=False;self.press_to(0,160);self.paint()
        if fire:self.command()
    def paint(self):
        s=self.s;w=self.winfo_width();h=self.winfo_height();shift=self.press_amount*s;inset=w*.015*self.press_amount
        base=T.BUTTON if self.primary else T.FIELD;over=T.BUTTON_HOVER if self.primary else T.HOVER;color=blend(base,over,self.amount)
        if not hasattr(self,'surface'):
            self.shadow=rounded(self,0,0,1,1,1,fill=T.BG,outline='')
            self.surface=rounded(self,0,0,1,1,1,fill=color,outline=T.EDGE)
            self.accent=self.create_line(0,0,1,0,fill=T.ACCENT)
            self.caption=self.create_text(0,0,font=self.font)
        self.itemconfigure(self.shadow,state='hidden')
        self.coords(self.surface,*polygon_points(2*s+inset,2*s+shift,w-4*s-2*inset,h-5*s,RADIUS.control*s))
        self.itemconfigure(self.surface,fill=color,outline=T.ACCENT if self.focused else color if self.primary else T.EDGE,
                           width=2*s if self.focused else 1)
        self.itemconfigure(self.accent,state='hidden')
        self.coords(self.caption,w/2,h/2-s+shift);self.itemconfigure(self.caption,text=tr(self.label),fill=T.INK if self.primary else T.FG,font=self.font)



class GlassCard(tk.Canvas):
    def __init__(self,parent,compact=False):
        self.s=scale(parent);self.margin=round((SPACE.md if compact else SPACE.xl)*self.s);self.vertical=2*(SPACE.md if compact else SPACE.xl)+SPACE.xs
        super().__init__(parent,bg=parent.cget('bg'),highlightthickness=0,height=100)
        self.body=tk.Frame(self,bg=T.CARD);self.item=self.create_window(self.margin,self.margin,anchor='nw',window=self.body)
        self.floor=0;self.on_natural=None
        self.bind('<Configure>',self.layout);self.body.bind('<Configure>',self.resize)
    def natural(self):return self.body.winfo_reqheight()+round(self.vertical*self.s)
    def resize(self,_=None):
        natural=self.natural();h=max(natural,self.floor)
        # A card stretched to its row hands the extra room to its body, so an
        # expanding child (a preview) fills it instead of leaving a gap.
        self.itemconfigure(self.item,height=h-round(self.vertical*self.s) if self.floor>natural else 0)
        if int(self.cget('height'))!=h:self.configure(height=h)
        if self.on_natural:self.on_natural()
    def stretch(self,height):
        if self.floor!=height:self.floor=height;self.resize()
    def layout(self,_):
        s=self.s;w=self.winfo_width();h=self.winfo_height();self.itemconfigure(self.item,width=max(30,w-2*self.margin))
        self.delete('glass')
        rounded(self,1,1+SHADOW.depth*s,w-3,h-SPACE.xs*s-1,RADIUS.card*s,fill=T.SHADOW,outline='',tags='glass')
        rounded(self,1,1,w-3,h-SPACE.xs*s-1,RADIUS.card*s,fill=T.CARD,outline=T.EDGE,tags='glass')
        self.tag_lower('glass')


class Switch(tk.Canvas):
    """Pointer feedback, velocity-preserving thumb travel, and retained artwork."""
    def __init__(self,parent,text,variable,command,compact=False):
        self.s=scale(parent);self.variable=variable;self.command=command;self.text=text;self.enabled=True
        self.value=float(variable.get());self.press_amount=0.;self.amount=0.;self.pressed=False;self.motion=None
        options={}
        if compact:
            from tkinter import font as tkfont
            measure=tkfont.Font(parent,font=(T.FONT,10));options['width']=measure.measure(tr(text))+px(parent,80);measure.__del__();measure.delete_font=False
        super().__init__(parent,height=px(parent,38 if compact else 48),bg=parent.cget('bg'),highlightthickness=0,takefocus=True,cursor='hand2',**options)
        self.motion=Motion(self);self.bind('<Configure>',lambda _:self.paint())
        self.bind('<ButtonPress-1>',self.press);self.bind('<ButtonRelease-1>',self.release)
        self.bind('<Return>',lambda _:keyboard_action(self,self.toggle));self.bind('<space>',lambda _:keyboard_action(self,self.toggle))
        self.bind('<Enter>',lambda _:self.hover(1));self.bind('<Leave>',lambda _:self.hover(0))
        self.bind('<FocusIn>',lambda _:self.paint());self.bind('<FocusOut>',lambda _:self.paint())
        self.trace=variable.trace_add('write',self.changed);self.bind('<Destroy>',self.cleanup,add='+')
    def cleanup(self,event):
        if event.widget is self:
            try:self.variable.trace_remove('write',self.trace)
            except (tk.TclError,AttributeError):pass
            self.variable=None;self.command=None
    def hover(self,target):
        if not self.enabled:return
        start=self.amount
        def frame(t):self.amount=start+(target-start)*t;self.paint()
        self.motion.animate('hover',frame,125,curve='hover')
    def pressure(self,target):
        start=self.press_amount
        def frame(t):self.press_amount=start+(target-start)*t;self.paint()
        self.motion.animate('press',frame,100 if target else 160)
    def press(self,_):
        if not self.enabled:return 'break'
        self.winfo_toplevel()._motion_keyboard_until=0
        self.pressed=True;self.focus_set();self.pressure(1);self.paint()
    def release(self,event):
        commit=self.enabled and self.pressed and 0<=event.x<self.winfo_width() and 0<=event.y<self.winfo_height()
        self.pressed=False;self.pressure(0)
        if commit:self.toggle()
    def toggle(self):
        if self.enabled:self.focus_set();self.variable.set(not self.variable.get());self.command()
    def configure(self,cnf=None,**kwargs):
        if isinstance(cnf,dict):kwargs={**cnf,**kwargs};cnf=None
        if 'state' in kwargs:
            self.enabled=kwargs.pop('state')!='disabled';self.pressed=False
            kwargs.update(takefocus=self.enabled,cursor='hand2' if self.enabled else 'arrow')
        result=super().configure(cnf,**kwargs)
        if hasattr(self,'motion') and self.motion is not None:self.paint()
        return result
    config=configure
    def cget(self,key):
        if key=='state':return 'normal' if self.enabled else 'disabled'
        return super().cget(key)
    def changed(self,*_):
        def paint(value):self.value=value;self.paint()
        self.motion.spring('toggle',paint,self.value,float(self.variable.get()),response=.28)
    def paint(self):
        s=self.s;w=self.winfo_width();h=self.winfo_height();x=w-56*s;y=(h-28*s)/2
        if not hasattr(self,'track'):
            self.caption=self.create_text(0,0,anchor='w',font=(T.FONT,10))
            self.track=rounded(self,0,0,1,1,1,outline=T.EDGE)
            self.thumb=rounded(self,0,0,1,1,1,outline='')
        self.coords(self.caption,0,h/2);self.itemconfigure(self.caption,text=tr(self.text),fill=T.FG if self.enabled else T.MUTED)
        self.coords(self.track,*polygon_points(x,y,52*s,28*s,5*s))
        rail=blend(T.FIELD,T.SELECT,self.value)
        self.itemconfigure(self.track,fill=blend(rail,T.HOVER,self.amount*.18),outline=T.ACCENT if self.focus_get() is self else blend(T.EDGE,T.MUTED,self.amount*.35))
        cx=x+(14+24*self.value)*s;half=(9+1.5*self.press_amount)*s
        self.coords(self.thumb,*polygon_points(cx-half,y+4*s,half*2,20*s,3*s))
        self.itemconfigure(self.thumb,fill=blend(T.MUTED,T.ACCENT,self.value) if self.enabled else T.EDGE)


class Segmented(tk.Canvas):
    """Every option of a small choice visible at once, the current one marked.

    One click replaces open-scan-pick of a dropdown. Clicks slide the marker
    briefly (ease-out); keyboard changes and reduced motion apply at once.
    The variable keeps stored option values; captions are display only. A
    caption shortened on purpose (titles) or clipped by width names its full
    text on hover.
    """
    def __init__(self,parent,variable,values,command=None,captions=None,titles=None,icons=None):
        self.s=scale(parent);self.variable=variable;self.values=list(values);self.command=command;self.captions=dict(captions or {});self.titles=dict(titles or {});self.clipped=set()
        # Values drawn as an icon (see glyph) instead of text; titles name them on hover.
        self.icons=dict(icons or {})
        self.font=tkfont.Font(parent,family=T.FONT,size=10);self.bold=tkfont.Font(parent,family=T.FONT,size=FONT.body,weight='bold')
        super().__init__(parent,height=px(parent,40),bg=parent.cget('bg'),highlightthickness=0,takefocus=True,cursor='hand2')
        self.hovered=-1;self.focused=False;self.enabled=True;self.spans=[];self.position=float(self.index());self.motion=Motion(self);self.setting=False
        self.trace=variable.trace_add('write',self.changed)
        from control_tooltip import Tooltip
        self.tip=Tooltip(self)
        self.bind('<Configure>',lambda _:self.paint());self.bind('<Motion>',self.hover);self.bind('<Leave>',self.leave);self.bind('<Button-1>',self.click)
        for key,step in (('<Left>',-1),('<Right>',1)):self.bind(key,lambda _,d=step:(keyboard_action(self,lambda:self.select(self.index()+d)),'break')[1])
        self.bind('<Home>',lambda _:(keyboard_action(self,lambda:self.select(0)),'break')[1]);self.bind('<End>',lambda _:(keyboard_action(self,lambda:self.select(len(self.values)-1)),'break')[1])
        self.bind('<FocusIn>',lambda _:self.focus(True));self.bind('<FocusOut>',lambda _:self.focus(False));self.bind('<Destroy>',self.dispose,add='+')
    def dispose(self,event):
        if event.widget is not self:return
        self.tip.hide()
        try:self.variable.trace_remove('write',self.trace)
        except (tk.TclError,AttributeError):pass  # already retired by its owner
        for font in (self.font,self.bold):font.__del__();font.delete_font=False
    def index(self):
        try:return self.values.index(self.variable.get())
        except ValueError:return 0
    def caption(self,value):return tr(self.captions.get(value,value))
    def focus(self,value):self.focused=value;self.paint()
    def set_enabled(self,value):
        self.enabled=bool(value);self.configure(cursor='hand2' if value else '',takefocus=bool(value));self.paint()
    def changed(self,*_):
        # Values restored from files or other controls redraw at once.
        if self.setting:return
        self.motion.cancel('select');self.position=float(self.index());self.paint()
    def select(self,index):
        if not self.enabled or not self.values:return
        index=max(0,min(len(self.values)-1,index));value=self.values[index]
        if value==self.variable.get():return
        start=self.position;self.setting=True
        try:self.variable.set(value)
        finally:self.setting=False
        def frame(t):self.position=start+(index-start)*t;self.paint()
        self.motion.animate('select',frame,160)
        if self.command:self.command()
    def segment(self,x):
        return next((i for i,(left,right) in enumerate(self.spans) if left<=x<right),-1)
    def click(self,event):
        if not self.enabled:return
        self.focus_set();self.tip.hide();self.select(self.segment(event.x))
    def hover(self,event):
        index=self.segment(event.x)
        if index!=self.hovered:self.hovered=index;self.paint()
        if 0<=index<len(self.values):
            value=self.values[index];full=tr(self.titles[value]) if value in self.titles else self.caption(value) if index in self.clipped else None
            if full and full!=self.caption(value) or index in self.clipped:self.tip.request(value,full,self.winfo_rootx()+event.x,self.winfo_rooty()+self.winfo_height())
            else:self.tip.hide()
    def leave(self,_):self.hovered=-1;self.tip.hide();self.paint()
    def layout(self,width):
        """Equal segments when every caption fits, otherwise widths follow the captions."""
        s=self.s;inner=max(1,width-6*s);count=max(1,len(self.values))
        natural=[34*s if v in self.icons else self.bold.measure(self.caption(v))+30*s for v in self.values]
        if max(natural)*count<=inner:sizes=[inner/count]*count
        else:
            spare=inner-sum(natural);sizes=[n+spare/count for n in natural] if spare>=0 else [n*inner/sum(natural) for n in natural]
        x=3*s;self.spans=[]
        for size in sizes:self.spans.append((x,x+size));x+=size
    def clip(self,font,text,room):
        if font.measure(text)<=room:return text
        while text and font.measure(text+'…')>room:text=text[:-1]
        return text+'…'
    def paint(self):
        s=self.s;w=self.winfo_width();h=self.winfo_height()
        if w<=1:return
        self.delete('all');self.layout(w)
        rounded(self,0,0,w-1,h-1,RADIUS.control*s,fill=T.FIELD,outline=T.ACCENT if self.focused else T.EDGE)
        if not self.spans:return
        # The marker interpolates between neighbouring segments while it slides.
        low=max(0,min(len(self.spans)-1,int(self.position)));high=min(len(self.spans)-1,low+1);t=self.position-low
        left=self.spans[low][0]+(self.spans[high][0]-self.spans[low][0])*t;right=self.spans[low][1]+(self.spans[high][1]-self.spans[low][1])*t
        selected=self.index()
        for i,(x0,x1) in enumerate(self.spans):
            if i==self.hovered and i!=selected and self.enabled:rounded(self,x0+2*s,4*s,x1-x0-4*s,h-9*s,5*s,fill=T.HOVER,outline='')
            if 0<i and selected not in (i-1,i):self.create_line(x0,11*s,x0,h-12*s,fill=T.EDGE)
        rounded(self,left+3*s,3*s,right-left-6*s,h-7*s,(RADIUS.control-3)*s,fill=T.CARD,outline=T.EDGE)
        self.clipped=set()
        for i,((x0,x1),value) in enumerate(zip(self.spans,self.values)):
            font=self.bold if i==selected else self.font
            color=(T.FG if i in (selected,self.hovered) else T.MUTED) if self.enabled else T.MUTED
            if value in self.icons:
                glyph(self,self.icons[value],(x0+x1)/2,h/2,s,T.ACCENT if i==selected and self.enabled else color);continue
            text=self.clip(font,self.caption(value),x1-x0-16*s)
            if text!=self.caption(value):self.clipped.add(i)
            self.create_text((x0+x1)/2,h/2,text=text,font=font,fill=T.ACCENT if i==selected and self.enabled else color)
    def retranslate(self):self.paint()


def segmented_row(parent,caption,variable,values,command=None,captions=None,titles=None):
    """Caption and segments share a row; they stack only when the row is too narrow."""
    from i18n import Label
    background=parent.cget('bg');row=tk.Frame(parent,bg=background);row.pack(fill='x',pady=px(parent,3))
    label=Label(row,text=caption,bg=background,fg=T.MUTED,font=(T.FONT,10),anchor='w')
    control=Segmented(row,variable,values,command,captions,titles)
    width=max(control.bold.measure(control.caption(v)) for v in values)*len(values)+px(row,34)*len(values)+px(row,6)
    control.configure(width=max(px(row,180),width));row.stacked=None
    def arrange(event=None):
        available=event.width if event is not None else row.winfo_width()
        stacked=available>1 and available<label.winfo_reqwidth()+int(control.cget('width'))+px(row,24)
        if stacked==row.stacked:return
        row.stacked=stacked;label.pack_forget();control.pack_forget()
        if stacked:label.pack(anchor='w',pady=(0,px(row,5)));control.pack(fill='x')
        else:label.pack(side='left');control.pack(side='right',padx=px(row,4))
    row.bind('<Configure>',arrange);arrange()
    row.segmented=control;row.caption=label
    return control


class CardGrid(tk.Frame):
    """Two balanced columns on wide displays; stack before forms become cramped."""
    def __init__(self,parent):
        super().__init__(parent,bg=T.BG);self.cards=[];self.wide=None;self.balancing=False;self.bind('<Configure>',self.layout)
        self.columnconfigure(0,weight=1,uniform='cards');self.columnconfigure(1,weight=1,uniform='cards')
    def add(self,card):
        self.cards.append(card)
        if hasattr(card,'stretch'):card.on_natural=self.balance
        self.layout()
    def balance(self):
        """Side-by-side cards end on one line; stacked cards keep their own height."""
        if self.balancing:return
        self.balancing=True
        try:
            cards=[card for card in self.cards if hasattr(card,'stretch') and card.winfo_exists()]
            target=max((card.natural() for card in cards),default=0) if self.wide and len(cards)>1 else 0
            for card in cards:card.stretch(target)
        finally:self.balancing=False
    def layout(self,_=None):
        wide=self.winfo_width()>=px(self,GRID.dual)
        if self.wide==wide and all(c.winfo_manager() for c in self.cards):return
        self.wide=wide
        for i,card in enumerate(self.cards):
            card.grid(row=0 if wide else i,column=i if wide else 0,columnspan=1 if wide else 2,
                sticky='new',padx=(0,px(self,9)) if wide and i==0 else ((px(self,9),0) if wide else 0),pady=(0,px(self,18)))
        self.balance()


class LaunchArtwork(tk.Canvas):
    """Static racing-line motif, so decoration adds no idle rendering load."""
    def __init__(self,parent):
        super().__init__(parent,bg=T.CARD,height=px(parent,78),highlightthickness=0);self.bind('<Configure>',self.paint)
    def paint(self,_=None):
        self.delete('all');s=scale(self);w=self.winfo_width()
        self.create_text(0,20*s,text='LE MANS ULTIMATE',anchor='w',fill=T.FG,font=(T.LATIN,15,'bold'))
        self.create_text(1*s,48*s,text='DRIVE  /  RECORD  /  REFLECT',anchor='w',fill=T.ACCENT,font=(T.LATIN,8,'bold'))
        if w>=px(self,500):
            from lmu_mark import draw
            draw(self,285*s,20*s,80*s,'#FFFFFF' if T.mode=='dark' else '#FF1D43')
        if w<px(self,610):return
        x=w-270*s
        for offset,color in ((0,T.EDGE),(7,T.MUTED),(14,T.ACCENT)):
            points=(x,56*s+offset,x+42*s,56*s+offset,x+77*s,12*s+offset,x+134*s,12*s+offset,x+166*s,46*s+offset,x+239*s,46*s+offset)
            self.create_line(*points,fill=color,width=2*s)
        self.create_rectangle(x+173*s,47*s,x+181*s,55*s,fill=T.ACCENT,outline='')


def backdrop(root):
    """Opaque readable content, with native dark chrome and rounded corners."""
    root.attributes('-alpha',1.0)
    if not hasattr(ctypes,'WinDLL'):return
    try:
        root.update_idletasks();user=ctypes.WinDLL('user32');user.GetParent.argtypes=[ctypes.c_void_p];user.GetParent.restype=ctypes.c_void_p
        hwnd=user.GetParent(root.winfo_id()) or root.winfo_id();dwm=ctypes.WinDLL('dwmapi')
        dwm.DwmSetWindowAttribute.argtypes=[ctypes.c_void_p,ctypes.c_uint,ctypes.c_void_p,ctypes.c_uint]
        for key,value in ((20,1 if T.mode=='dark' else 0),(33,2)):
            data=ctypes.c_int(value);dwm.DwmSetWindowAttribute(hwnd,key,ctypes.byref(data),ctypes.sizeof(data))
    except (OSError,AttributeError):pass
