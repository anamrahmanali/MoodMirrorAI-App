# ──────────────────────────────────────────────────────────────────
#  MoodMirror AI  —  Enhanced Edition
# ──────────────────────────────────────────────────────────────────

from tkinter import *
from tkinter import ttk, messagebox, filedialog
from PIL import Image, ImageTk
import cv2, json, os, datetime, calendar, csv

try:
    from textblob import TextBlob
    HAS_TEXTBLOB = True
except ImportError:
    HAS_TEXTBLOB = False

try:
    from plyer import notification
    HAS_PLYER = True
except ImportError:
    HAS_PLYER = False

try:
    from fpdf import FPDF
    HAS_FPDF = True
except ImportError:
    HAS_FPDF = False

try:
    from deepface import DeepFace
    HAS_DEEPFACE = True
except ImportError:
    HAS_DEEPFACE = False

# ─── Palette ──────────────────────────────────────────────────────
BG          = "#f5f3ff"
BG_CARD     = "#ffffff"
BG_INPUT    = "#f9f8ff"
SIDEBAR_BG  = "#1e1b3a"
SIDEBAR_SEL = "#2d2855"
SIDEBAR_HOV = "#252245"
BORDER      = "#e2dff5"
TEXT_PRI    = "#1e1b3a"
TEXT_MUT    = "#9490b0"
ACCENT      = "#7c6ff7"
ACCENT_LITE = "#ede9ff"
GREEN       = "#3ecf8e"
PINK        = "#f76fb0"
BLUE        = "#4a9fff"
AMBER       = "#ffb300"
RED         = "#ff5252"

MOOD_STYLE = {
    "Happy":   ("#fff8e0","#ffd93d","#b37700","#ffeaa0"),
    "Sad":     ("#e8f3ff","#74b9ff","#1a5fa8","#c0dcff"),
    "Angry":   ("#ffe8e8","#ff7675","#b02020","#ffbdbd"),
    "Neutral": ("#f0eeff","#a29bfe","#4a3fa0","#d8d3ff"),
    "Excited": ("#fce8ff","#e056fd","#8a0aaf","#f0b8ff"),
    "Calm":    ("#e8fff5","#00cec9","#007a75","#b0f0ec"),
}
MOOD_COLORS = {
    "Happy":"#ffb300","Sad":"#4a9fff","Angry":"#ff5252",
    "Neutral":"#7c6ff7","Excited":"#e040fb","Calm":"#00cec9",
}
MOOD_EMOJI = {
    "Happy":"😊","Sad":"😢","Angry":"😤",
    "Neutral":"😐","Excited":"🤩","Calm":"😌",
}
TAGS_LIST  = ["Work","Social","Sleep","Exercise","Food","Health"]
TAG_COLORS = ["#7c6ff7","#f76fb0","#4a9fff","#3ecf8e","#ffb300","#ff7675"]
LOG_FILE     = "mood_log.json"
PROFILE_FILE = "mood_profile.json"

AI_TIPS = {
    "sad_streak":   {"icon":"💙","title":"You've seemed down lately",
                     "tips":["Try a 10-minute walk outside — sunlight genuinely helps.",
                             "Write down 3 small things you're grateful for today.",
                             "Reach out to a friend, even just a quick message."]},
    "angry_streak": {"icon":"🌬️","title":"Stress seems high this week",
                     "tips":["Try box breathing: inhale 4s, hold 4s, exhale 4s.",
                             "A short exercise session can burn off tension quickly.",
                             "Write out what's frustrating you — don't hold it in."]},
    "happy_streak": {"icon":"✨","title":"You're on a great streak!",
                     "tips":["Note what's been going well — keep doing it!",
                             "This is a good time to tackle something challenging.",
                             "Share your energy with someone who might need it."]},
    "low_intensity":{"icon":"🌱","title":"Things feeling a bit flat?",
                     "tips":["Try something new today, even something small.",
                             "Physical activity often breaks a low-energy slump.",
                             "Reflect on what usually energizes you."]},
}

# ─── Helpers ──────────────────────────────────────────────────────
def hex_to_rgb(h):
    h=h.lstrip("#")
    return tuple(int(h[i:i+2],16) for i in (0,2,4))

def blend_color(c,alpha,base="#ffffff"):
    r1,g1,b1=hex_to_rgb(c); r2,g2,b2=hex_to_rgb(base); a=alpha/255
    return "#{:02x}{:02x}{:02x}".format(int(r1*a+r2*(1-a)),int(g1*a+g2*(1-a)),int(b1*a+b2*(1-a)))

def draw_pill(cv,x1,y1,x2,y2,r,**kw):
    pts=[x1+r,y1,x2-r,y1,x2,y1,x2,y1+r,x2,y2-r,x2,y2,
         x2-r,y2,x1+r,y2,x1,y2,x1,y2-r,x1,y1+r,x1,y1]
    return cv.create_polygon(pts,smooth=True,**kw)

def load_log():
    if os.path.exists(LOG_FILE):
        try:
            with open(LOG_FILE) as f: return json.load(f)
        except: pass
    return []

def save_log(entries):
    with open(LOG_FILE,"w") as f: json.dump(entries,f,indent=2)

def load_profile():
    if os.path.exists(PROFILE_FILE):
        try:
            with open(PROFILE_FILE) as f: return json.load(f)
        except: pass
    return None

def save_profile(profile):
    with open(PROFILE_FILE,"w") as f: json.dump(profile,f,indent=2)

def streak_count(entries):
    if not entries: return 0
    days=sorted({e["date"] for e in entries},reverse=True)
    today=datetime.date.today().isoformat()
    if days[0]!=today: return 0
    n=1
    for i in range(1,len(days)):
        p=(datetime.date.fromisoformat(days[i-1])-datetime.timedelta(days=1)).isoformat()
        if days[i]==p: n+=1
        else: break
    return n

def get_ai_recommendation(entries):
    if len(entries)<3: return None
    recent=sorted(entries,key=lambda e:e["date"]+e.get("time","00:00"),reverse=True)[:5]
    moods=[e["manual_mood"] for e in recent if e.get("manual_mood")]
    sad=sum(1 for m in moods if m=="Sad")
    angry=sum(1 for m in moods if m=="Angry")
    happy=sum(1 for m in moods if m in("Happy","Excited","Calm"))
    avg_int=sum(e.get("intensity",3) for e in recent)/len(recent)
    if sad>=3:    return AI_TIPS["sad_streak"]
    if angry>=3:  return AI_TIPS["angry_streak"]
    if happy>=4:  return AI_TIPS["happy_streak"]
    if avg_int<=2.0: return AI_TIPS["low_intensity"]
    return None

# ─── Mood Button ──────────────────────────────────────────────────
# FIX: W=104 (extra 8px) so right border never clips in the row
class MoodButton(Canvas):
    W,H,R = 104,96,16

    def __init__(self,parent,mood,variable):
        super().__init__(parent,width=self.W,height=self.H,
                         bg=BG_CARD,highlightthickness=0,cursor="hand2")
        self.mood=mood; self.variable=variable
        s=MOOD_STYLE.get(mood,("#f0eeff","#a29bfe","#4a3fa0","#d8d3ff"))
        self.chip_bg,self.chip_border,self.text_col,self.circle_col=s
        self._active=self._hovered=False
        self._draw()
        self.bind("<Button-1>",self._click)
        self.bind("<Enter>",   lambda _:self._hover(True))
        self.bind("<Leave>",   lambda _:self._hover(False))
        variable.trace_add("write",self._var_chg)

    def _var_chg(self,*_):
        a=(self.variable.get()==self.mood)
        if a!=self._active: self._active=a; self._draw()
    def _click(self,_=None): self.variable.set(self.mood)
    def _hover(self,v):      self._hovered=v; self._draw()

    def _draw(self):
        self.delete("all")
        W,H,R=self.W,self.H,self.R
        lit=self._active or self._hovered
        # 4px inset on all sides — border fully visible, never clips
        pad=4
        x1,y1,x2,y2=pad,pad,W-pad,H-pad
        bw=2 if lit else 1
        bc=self.chip_border if lit else BORDER
        draw_pill(self,x1,y1,x2,y2,R,fill=self.chip_bg,outline=bc,width=bw)
        cx,cy=W//2,H//2-10
        cr=22 if lit else 18
        self.create_oval(cx-cr,cy-cr,cx+cr,cy+cr,fill=self.circle_col,outline="")
        esz=20 if lit else 17
        self.create_text(cx,cy,text=MOOD_EMOJI[self.mood],font=("Segoe UI Emoji",esz))
        lc=self.text_col if lit else TEXT_MUT
        self.create_text(W//2,H-14,text=self.mood,font=("Helvetica",8,"bold"),fill=lc)

# ─── Pill Button ──────────────────────────────────────────────────
class PillButton(Canvas):
    def __init__(self,parent,text,command,bg,fg="#ffffff",h=42,r=12):
        super().__init__(parent,height=h,bg=BG,highlightthickness=0,cursor="hand2")
        self._text=text; self._cmd=command
        self._bg=bg; self._hbg=self._bright(bg,18)
        self._fg=fg; self._cur=bg; self._h=h; self._r=r
        self.bind("<Configure>",self._draw)
        self.bind("<Button-1>", lambda _:command())
        self.bind("<Enter>",    lambda _:self._set(self._hbg))
        self.bind("<Leave>",    lambda _:self._set(self._bg))
    def _bright(self,c,a):
        r,g,b=hex_to_rgb(c)
        return "#{:02x}{:02x}{:02x}".format(min(255,r+a),min(255,g+a),min(255,b+a))
    def _set(self,c): self._cur=c; self._draw()
    def _draw(self,_=None):
        self.delete("all")
        w=self.winfo_width() or 200; h,r=self._h,self._r
        pts=[r,0,w-r,0,w,0,w,r,w,h-r,w,h,w-r,h,r,h,0,h,0,h-r,0,r,0,0]
        self.create_polygon(pts,smooth=True,fill=self._cur,outline="")
        self.create_text(w//2,h//2,text=self._text,font=("Helvetica",10,"bold"),fill=self._fg)
    def set_text(self,t): self._text=t; self._draw()

# ─── Tag Chip ─────────────────────────────────────────────────────
class TagChip(Canvas):
    def __init__(self,parent,tag,var,color):
        super().__init__(parent,width=76,height=28,bg=BG_CARD,highlightthickness=0,cursor="hand2")
        self.tag=tag; self.var=var; self.color=color
        self._draw()
        self.bind("<Button-1>",lambda _:var.set(not var.get()))
        var.trace_add("write",lambda *_:self._draw())
    def _draw(self):
        self.delete("all"); on=self.var.get()
        bg=blend_color(self.color,50) if on else "#f5f5ff"
        bc=self.color if on else BORDER
        draw_pill(self,1,1,75,27,12,fill=bg,outline=bc,width=2 if on else 1)
        self.create_text(38,14,text=self.tag,font=("Helvetica",8,"bold"),
                         fill=self.color if on else TEXT_MUT)

# ══════════════════════════════════════════════════════════════════
#  ONBOARDING
# ══════════════════════════════════════════════════════════════════
class OnboardingWindow(Toplevel):
    def __init__(self,parent,on_complete):
        super().__init__(parent)
        self.on_complete=on_complete
        self.title("Welcome to MoodMirror")
        self.geometry("520x600")
        self.configure(bg=BG)
        self.resizable(False,False)
        self.grab_set()
        self.update_idletasks()
        x=(self.winfo_screenwidth()//2)-260
        y=(self.winfo_screenheight()//2)-300
        self.geometry(f"+{x}+{y}")
        self._step=0
        self.reminder_hour=IntVar(value=9)
        self.reminder_min=IntVar(value=0)
        self.reminder_ampm=StringVar(value="AM")
        self.name_var=StringVar()
        self.theme_var=StringVar(value=ACCENT)
        self._build()

    def _build(self):
        banner=Frame(self,bg=SIDEBAR_BG,height=160)
        banner.pack(fill=X); banner.pack_propagate(False)
        Label(banner,text="🌸",font=("Segoe UI Emoji",48),bg=SIDEBAR_BG).pack(pady=(24,0))
        Label(banner,text="MoodMirror AI",font=("Georgia",18,"bold"),
              bg=SIDEBAR_BG,fg="#ffffff").pack()
        self.steps_frame=Frame(self,bg=BG)
        self.steps_frame.pack(fill=BOTH,expand=True,padx=32,pady=24)
        self._show_step()

    def _show_step(self):
        for w in self.steps_frame.winfo_children(): w.destroy()
        if self._step==0:
            Label(self.steps_frame,text="What's your name?",
                  font=("Georgia",16,"bold"),bg=BG,fg=TEXT_PRI).pack(pady=(0,6))
            Label(self.steps_frame,text="MoodMirror will personalise your experience.",
                  font=("Helvetica",10),bg=BG,fg=TEXT_MUT,wraplength=380).pack(pady=(0,20))
            e=Entry(self.steps_frame,textvariable=self.name_var,
                    font=("Helvetica",14),bg=BG_INPUT,fg=TEXT_PRI,
                    relief=FLAT,insertbackground=ACCENT,
                    highlightthickness=2,highlightbackground=BORDER,
                    highlightcolor=ACCENT,justify=CENTER)
            e.pack(fill=X,ipady=10); e.focus()

        elif self._step==1:
            Label(self.steps_frame,text="Set a daily reminder",
                  font=("Georgia",16,"bold"),bg=BG,fg=TEXT_PRI).pack(pady=(0,6))
            Label(self.steps_frame,text="When should MoodMirror remind you to check in?",
                  font=("Helvetica",10),bg=BG,fg=TEXT_MUT,wraplength=380).pack(pady=(0,20))
            tf=Frame(self.steps_frame,bg=BG); tf.pack(pady=15)
            cb=Frame(tf,bg=BG); cb.pack(anchor="center",fill="x")
            for col,text in enumerate(["Hour","Minute","AM/PM"]):
                Label(cb,text=text,font=("Helvetica",10),bg=BG,fg=TEXT_MUT
                      ).grid(row=0,column=col,padx=12,pady=(0,5))
            spin_cfg=dict(font=("Helvetica",14,"bold"),justify="center",
                          bg=BG_INPUT,relief="flat",
                          highlightthickness=1,highlightbackground=BORDER,highlightcolor=ACCENT)
            Spinbox(cb,from_=1,to=12,width=4,textvariable=self.reminder_hour,
                    **spin_cfg).grid(row=1,column=0,padx=12)
            Spinbox(cb,from_=0,to=59,width=4,textvariable=self.reminder_min,
                    format="%02.0f",**spin_cfg).grid(row=1,column=1,padx=12)
            Spinbox(cb,values=("AM","PM"),width=4,textvariable=self.reminder_ampm,
                    **spin_cfg).grid(row=1,column=2,padx=12)

        elif self._step==2:
            Label(self.steps_frame,text="Choose your accent colour",
                  font=("Georgia",16,"bold"),bg=BG,fg=TEXT_PRI).pack(pady=(0,6))
            Label(self.steps_frame,text="Pick a theme that feels like you.",
                  font=("Helvetica",10),bg=BG,fg=TEXT_MUT).pack(pady=(0,20))
            themes=[("Violet","#7c6ff7"),("Rose","#f76fb0"),("Sky","#4a9fff"),
                    ("Mint","#3ecf8e"),("Amber","#ffb300"),("Coral","#ff7675")]
            tf=Frame(self.steps_frame,bg=BG); tf.pack()
            for name,col in themes:
                f=Frame(tf,bg=BG,cursor="hand2"); f.pack(side=LEFT,padx=8)
                c=Canvas(f,width=44,height=44,bg=BG,highlightthickness=0); c.pack()
                c.create_oval(2,2,42,42,fill=col,outline="")
                c.bind("<Button-1>",lambda e,col=col:self.theme_var.set(col))
                Label(f,text=name,font=("Helvetica",8),bg=BG,fg=TEXT_MUT).pack()

        elif self._step==3:
            name=self.name_var.get().strip() or "there"
            Label(self.steps_frame,text=f"You're all set, {name}! 🎉",
                  font=("Georgia",16,"bold"),bg=BG,fg=TEXT_PRI).pack(pady=(0,10))
            Label(self.steps_frame,
                  text="MoodMirror is ready. Log your first mood to start your streak.",
                  font=("Helvetica",11),bg=BG,fg=TEXT_MUT,wraplength=380,justify=CENTER
                  ).pack(pady=(0,20))
            Label(self.steps_frame,text="🔥 Streak\n0 days",
                  font=("Helvetica",14,"bold"),bg=ACCENT_LITE,fg=ACCENT,padx=24,pady=16).pack()

        # Nav buttons
        nav=Frame(self.steps_frame,bg=BG); nav.pack(side=BOTTOM,fill=X,pady=(24,0))
        if self._step>0:
            PillButton(nav,"← Back",self._back,bg=BORDER,fg=TEXT_PRI,h=40
                       ).pack(side=LEFT,fill=X,expand=True,padx=(0,6))
        label="Finish →" if self._step==3 else "Continue →"
        PillButton(nav,label,self._next,bg=ACCENT,fg="#ffffff",h=40
                   ).pack(side=LEFT,fill=X,expand=True)

        dots=Frame(self.steps_frame,bg=BG); dots.pack(pady=(12,0))
        for i in range(4):
            c=Canvas(dots,width=10,height=10,bg=BG,highlightthickness=0)
            c.pack(side=LEFT,padx=3)
            c.create_oval(0,0,10,10,fill=ACCENT if i==self._step else BORDER,outline="")

    def _next(self):
        if self._step==3:
            name=self.name_var.get().strip() or "Friend"
            h=self.reminder_hour.get(); m=self.reminder_min.get()
            ampm=self.reminder_ampm.get()
            if ampm=="PM" and h!=12: h+=12
            if ampm=="AM" and h==12: h=0
            profile={"name":name,"reminder":f"{h:02d}:{m:02d}",
                     "accent":self.theme_var.get() or ACCENT}
            save_profile(profile)
            self.destroy()
            self.on_complete(profile)
        else:
            self._step+=1; self._show_step()

    def _back(self):
        if self._step>0: self._step-=1; self._show_step()

# ══════════════════════════════════════════════════════════════════
#  EDIT ENTRY DIALOG
# ══════════════════════════════════════════════════════════════════
class EditEntryDialog(Toplevel):
    def __init__(self,parent,entry,on_save):
        super().__init__(parent)
        self.entry=entry.copy(); self.on_save=on_save
        self.title("Edit Entry")
        self.geometry("480x520")
        self.configure(bg=BG); self.resizable(False,False); self.grab_set()
        self.update_idletasks()
        x=(self.winfo_screenwidth()//2)-240; y=(self.winfo_screenheight()//2)-260
        self.geometry(f"+{x}+{y}")
        self._build()

    def _build(self):
        Label(self,text="Edit Entry",font=("Georgia",15,"bold"),bg=BG,fg=TEXT_PRI
              ).pack(anchor=W,padx=24,pady=(18,4))
        Label(self,text=f"{self.entry.get('date','')}  ·  {self.entry.get('time','')}",
              font=("Helvetica",9),bg=BG,fg=TEXT_MUT).pack(anchor=W,padx=24,pady=(0,12))

        def card(): return Frame(self,bg=BG_CARD,highlightbackground=BORDER,highlightthickness=1)

        mc=card(); mc.pack(fill=X,padx=24,pady=(0,8))
        Label(mc,text="Mood",font=("Helvetica",9,"bold"),bg=BG_CARD,fg=TEXT_PRI
              ).pack(anchor=W,padx=12,pady=(8,4))
        row=Frame(mc,bg=BG_CARD); row.pack(padx=8,pady=(0,8))
        self.mood_var=StringVar(value=self.entry.get("manual_mood","Neutral"))
        for m in ["Happy","Sad","Angry","Neutral","Excited","Calm"]:
            MoodButton(row,m,self.mood_var).pack(side=LEFT,padx=1)

        ic=card(); ic.pack(fill=X,padx=24,pady=(0,8))
        ih=Frame(ic,bg=BG_CARD); ih.pack(fill=X,padx=12,pady=(8,4))
        Label(ih,text="Intensity",font=("Helvetica",9,"bold"),bg=BG_CARD,fg=TEXT_PRI).pack(side=LEFT)
        self.int_lbl=Label(ih,text=f"{self.entry.get('intensity',3)} / 5",
                            font=("Helvetica",9,"bold"),bg=ACCENT_LITE,fg=ACCENT,padx=6,pady=1)
        self.int_lbl.pack(side=RIGHT)
        self.intensity=IntVar(value=self.entry.get("intensity",3))
        Scale(ic,from_=1,to=5,orient=HORIZONTAL,variable=self.intensity,
              bg=BG_CARD,fg=TEXT_PRI,troughcolor=ACCENT_LITE,
              highlightthickness=0,activebackground=ACCENT,showvalue=False,
              command=lambda v:self.int_lbl.config(text=f"{int(float(v))} / 5")
              ).pack(fill=X,padx=12,pady=(0,10))

        nc=card(); nc.pack(fill=X,padx=24,pady=(0,12))
        Label(nc,text="Note",font=("Helvetica",9,"bold"),bg=BG_CARD,fg=TEXT_PRI
              ).pack(anchor=W,padx=12,pady=(8,4))
        self.note=Text(nc,height=4,bg=BG_INPUT,fg=TEXT_PRI,relief=FLAT,
                       padx=10,pady=8,font=("Helvetica",10),wrap=WORD,
                       highlightthickness=1,highlightbackground=BORDER,
                       highlightcolor=ACCENT,insertbackground=ACCENT)
        self.note.pack(fill=X,padx=12,pady=(0,10))
        self.note.insert("1.0",self.entry.get("note",""))

        btn_row=Frame(self,bg=BG); btn_row.pack(fill=X,padx=24,pady=(0,16))
        PillButton(btn_row,"Cancel",self.destroy,bg=BORDER,fg=TEXT_PRI,h=40
                   ).pack(side=LEFT,fill=X,expand=True,padx=(0,8))
        PillButton(btn_row,"💾  Save Changes",self._save,bg=ACCENT,fg="#ffffff",h=40
                   ).pack(side=LEFT,fill=X,expand=True)

    def _save(self):
        self.entry["manual_mood"]=self.mood_var.get()
        self.entry["intensity"]=self.intensity.get()
        self.entry["note"]=self.note.get("1.0",END).strip()
        self.on_save(self.entry); self.destroy()

# ══════════════════════════════════════════════════════════════════
#  MAIN APPLICATION
# ══════════════════════════════════════════════════════════════════
class MoodMirrorApp:
    def __init__(self,root):
        self.root=root
        self.root.title("MoodMirror AI")
        self.root.geometry("1220x800")
        self.root.configure(bg=BG)
        self.root.resizable(True,True)
        self.root.minsize(1000,700)
        self.cap=None; self.running=False
        self.current_emotion="None"
        self._placeholder="What's on your mind today…"
        self.entries=load_log()
        self.profile=load_profile()
        self._current_page=None

        if self.profile is None:
            self.root.withdraw()
            self.root.after(200,self._show_onboarding)
        else:
            self._launch_app()

    def _show_onboarding(self):
        OnboardingWindow(self.root,self._on_onboarding_complete)

    def _on_onboarding_complete(self,profile):
        self.profile=profile; self.root.deiconify(); self._launch_app()

    def _launch_app(self):
        self._build_layout()
        self._navigate("log")
        self._schedule_reminder()

    # ── Layout ────────────────────────────────────────────────────
    def _build_layout(self):
        main=Frame(self.root,bg=BG); main.pack(fill=BOTH,expand=True)

        # ── SIDEBAR (dark, fixed 210px) ───────────────────────────
        self.sidebar=Frame(main,bg=SIDEBAR_BG,width=210)
        self.sidebar.pack(side=LEFT,fill=Y)
        self.sidebar.pack_propagate(False)

        # Logo block — TOP ONLY, no repeat
        logo=Frame(self.sidebar,bg=SIDEBAR_BG,pady=22)
        logo.pack(fill=X)
        Label(logo,text="🌸",font=("Segoe UI Emoji",28),bg=SIDEBAR_BG).pack()
        Label(logo,text="MoodMirror",font=("Georgia",14,"bold"),
              bg=SIDEBAR_BG,fg="#ffffff").pack()
        name=self.profile.get("name","") if self.profile else ""
        if name:
            Label(logo,text=f"Hi, {name} 👋",font=("Helvetica",9),
                  bg=SIDEBAR_BG,fg="#a09cc8").pack(pady=(2,0))

        # Streak badge
        s=streak_count(self.entries)
        self.sidebar_streak=Label(self.sidebar,
            text=f"🔥 {s} day streak" if s else "Start your streak!",
            font=("Helvetica",8,"bold"),bg="#2d2855",fg=AMBER,padx=10,pady=4)
        self.sidebar_streak.pack(fill=X)

        Frame(self.sidebar,bg="#2d2855",height=1).pack(fill=X,pady=10)

        # Nav items — NO second logo block here
        nav_items=[
            ("log",    "📝","Log Mood"),
            ("records","🗂️","Records"),
            ("insight","💡","Insights"),
            ("export", "📤","Export"),
        ]
        self.nav_buttons={}
        for key,icon,label in nav_items:
            self.nav_buttons[key]=self._make_nav_btn(key,icon,label)

        # Version label pinned to bottom — no logo repeat
        Frame(self.sidebar,bg=SIDEBAR_BG).pack(fill=Y,expand=True)
        Label(self.sidebar,text="v2.0 Enhanced",font=("Helvetica",7),
              bg=SIDEBAR_BG,fg="#4a4570",pady=10).pack()

        # Content area
        self.content=Frame(main,bg=BG)
        self.content.pack(side=LEFT,fill=BOTH,expand=True)

        # Pre-build all pages
        self._page_log    =Frame(self.content,bg=BG)
        self._page_records=Frame(self.content,bg=BG)
        self._page_insight=Frame(self.content,bg=BG)
        self._page_export =Frame(self.content,bg=BG)
        self.pages={
            "log":    self._page_log,
            "records":self._page_records,
            "insight":self._page_insight,
            "export": self._page_export,
        }
        self._build_log_page()
        self._build_records_page()
        self._build_insight_page()
        self._build_export_page()

    def _make_nav_btn(self,key,icon,label):
        f=Frame(self.sidebar,bg=SIDEBAR_BG,cursor="hand2"); f.pack(fill=X)
        inner=Frame(f,bg=SIDEBAR_BG,padx=18,pady=12); inner.pack(fill=X)
        il=Label(inner,text=icon,font=("Segoe UI Emoji",14),bg=SIDEBAR_BG,fg="#c8c4e8")
        il.pack(side=LEFT,padx=(0,10))
        tl=Label(inner,text=label,font=("Helvetica",10,"bold"),bg=SIDEBAR_BG,fg="#c8c4e8")
        tl.pack(side=LEFT)
        def click(_=None): self._navigate(key)
        def enter(_=None):
            if self._current_page!=key:
                for w in (inner,il,tl): w.config(bg=SIDEBAR_HOV)
        def leave(_=None):
            if self._current_page!=key:
                for w in (inner,il,tl): w.config(bg=SIDEBAR_BG)
        for w in (f,inner,il,tl):
            w.bind("<Button-1>",click)
            w.bind("<Enter>",enter)
            w.bind("<Leave>",leave)
        return (f,inner,il,tl)

    def _set_nav_active(self,key):
        for k,(f,inner,il,tl) in self.nav_buttons.items():
            if k==key:
                for w in (inner,il,tl): w.config(bg=SIDEBAR_SEL)
                il.config(fg="#ffffff"); tl.config(fg="#ffffff")
                # left accent bar
                for child in f.winfo_children():
                    if getattr(child,"_is_accent_bar",False): child.destroy()
                bar=Frame(f,bg=ACCENT,width=4); bar._is_accent_bar=True
                bar.place(x=0,y=0,relheight=1)
            else:
                for w in (inner,il,tl): w.config(bg=SIDEBAR_BG)
                il.config(fg="#c8c4e8"); tl.config(fg="#c8c4e8")

    def _navigate(self,page_key):
        if self._current_page==page_key: return
        self._set_nav_active(page_key)
        # Overlay flash transition
        if not hasattr(self,"_overlay"):
            self._overlay=Frame(self.content,bg=BG)
        self._overlay.place(relx=0,rely=0,relwidth=1,relheight=1)
        self.root.update_idletasks()
        self.root.after(55,lambda:self._swap_page(page_key))

    def _swap_page(self,page_key):
        for p in self.pages.values(): p.pack_forget()
        self._current_page=page_key
        self.pages[page_key].pack(fill=BOTH,expand=True)
        self._overlay.place_forget()
        if page_key=="records": self._refresh_records()
        if page_key=="insight": self._refresh_insights()
        if page_key=="export":  self._refresh_export()

    # ── Helper card ───────────────────────────────────────────────
    def _card(self,parent,**kw):
        return Frame(parent,bg=BG_CARD,highlightbackground=BORDER,highlightthickness=1,**kw)

    def _scrollable(self,parent):
        cv=Canvas(parent,bg=BG,highlightthickness=0)
        sb=Scrollbar(parent,orient=VERTICAL,command=cv.yview)
        cv.configure(yscrollcommand=sb.set)
        sb.pack(side=RIGHT,fill=Y); cv.pack(side=LEFT,fill=BOTH,expand=True)
        inner=Frame(cv,bg=BG)
        win=cv.create_window((0,0),window=inner,anchor=NW)
        def _rs(e):
            cv.configure(scrollregion=cv.bbox("all"))
            cv.itemconfig(win,width=e.width)
        inner.bind("<Configure>",_rs)
        cv.bind("<Configure>",lambda e:cv.itemconfig(win,width=e.width))
        cv.bind_all("<MouseWheel>",lambda e:cv.yview_scroll(int(-1*(e.delta/120)),"units"))
        return cv,inner

    # ══════════════════════════════════════════════════════════════
    #  LOG MOOD PAGE
    # ══════════════════════════════════════════════════════════════
    def _build_log_page(self):
        p=self._page_log
        outer=Frame(p,bg=BG); outer.pack(fill=BOTH,expand=True,padx=8,pady=8)
        hdr=Frame(outer,bg=BG); hdr.pack(fill=X,padx=12,pady=(10,8))
        name=self.profile.get("name","") if self.profile else ""
        Label(hdr,text=f"{self._time_greeting()}{', '+name if name else ''}",
              font=("Georgia",20,"bold"),bg=BG,fg=TEXT_PRI).pack(side=LEFT)
        self.ai_banner=Frame(outer,bg=BG)
        self.ai_banner.pack(fill=X,padx=12,pady=(0,8))
        self._refresh_ai_banner()
        body=Frame(outer,bg=BG); body.pack(fill=BOTH,expand=True)
        self._build_camera_col(body)
        self._build_controls_col(body)

    def _time_greeting(self):
        h=datetime.datetime.now().hour
        if h<12: return "Good morning ☀️"
        if h<17: return "Good afternoon 🌤️"
        return "Good evening 🌙"

    def _refresh_ai_banner(self):
        for w in self.ai_banner.winfo_children(): w.destroy()
        rec=get_ai_recommendation(self.entries)
        if not rec: return
        import random; tip=random.choice(rec["tips"])
        card=Frame(self.ai_banner,bg="#fff8e0",highlightbackground=AMBER,highlightthickness=1)
        card.pack(fill=X)
        Frame(card,bg=AMBER,width=5).pack(side=LEFT,fill=Y)
        inner=Frame(card,bg="#fff8e0",padx=14,pady=10); inner.pack(side=LEFT,fill=X,expand=True)
        Label(inner,text=f"{rec['icon']}  {rec['title']}",font=("Helvetica",10,"bold"),
              bg="#fff8e0",fg="#7a5800").pack(anchor=W)
        Label(inner,text=f"💡 {tip}",font=("Helvetica",9),bg="#fff8e0",fg=TEXT_PRI,
              wraplength=700,justify=LEFT).pack(anchor=W,pady=(2,0))

    def _build_camera_col(self,parent):
        col=Frame(parent,bg=BG); col.pack(side=LEFT,fill=Y,padx=(0,12))
        Label(col,text="● LIVE VIEW",font=("Helvetica",9,"bold"),bg=BG,fg=PINK
              ).pack(anchor=W,pady=(0,6))
        cam_card=self._card(col); cam_card.pack()
        self.cam_inner=Frame(cam_card,bg="#f0eeff",width=480,height=360)
        self.cam_inner.pack_propagate(False); self.cam_inner.pack(padx=2,pady=2)
        self.video_label=Label(self.cam_inner,bg="#f0eeff",
                                text="📷\n\nCamera inactive",
                                fg=TEXT_MUT,font=("Helvetica",12),justify=CENTER)
        self.video_label.pack(expand=True)
        btn_cam=Frame(col,bg=BG); btn_cam.pack(fill=X,pady=(8,0))
        self.start_btn=PillButton(btn_cam,"📸  Start MoodMirror Lenses",
                                   self.start_camera,bg=BLUE,fg="#ffffff",h=40)
        self.start_btn.pack(fill=X)
        self.stop_btn=PillButton(btn_cam,"⏹  Stop Camera",
                                  self.stop_camera,bg=PINK,fg="#ffffff",h=40)

    def _build_controls_col(self,parent):
        col=Frame(parent,bg=BG); col.pack(side=LEFT,fill=BOTH,expand=True)
        _,inner=self._scrollable(col)
        self._build_controls_inner(inner)

    def _build_controls_inner(self,panel):
        # Mood chips
        mc=self._card(panel); mc.pack(fill=X,pady=(0,8))
        Label(mc,text="How are you feeling?",font=("Georgia",12,"bold"),
              bg=BG_CARD,fg=TEXT_PRI).pack(anchor=W,padx=14,pady=(10,6))
        mood_row=Frame(mc,bg=BG_CARD); mood_row.pack(padx=6,pady=(0,8))
        self.manual_mood=StringVar(value="Neutral")
        for m in ["Happy","Sad","Angry","Neutral","Excited","Calm"]:
            MoodButton(mood_row,m,self.manual_mood).pack(side=LEFT,padx=0)

        # Intensity
        ic=self._card(panel); ic.pack(fill=X,pady=(0,8))
        ih=Frame(ic,bg=BG_CARD); ih.pack(fill=X,padx=14,pady=(10,4))
        Label(ih,text="Intensity",font=("Helvetica",10,"bold"),bg=BG_CARD,fg=TEXT_PRI).pack(side=LEFT)
        self.int_lbl=Label(ih,text="3 / 5",font=("Helvetica",10,"bold"),
                            bg=ACCENT_LITE,fg=ACCENT,padx=8,pady=2)
        self.int_lbl.pack(side=RIGHT)
        self.intensity=IntVar(value=3)
        Scale(ic,from_=1,to=5,orient=HORIZONTAL,variable=self.intensity,
              bg=BG_CARD,fg=TEXT_PRI,troughcolor=ACCENT_LITE,
              highlightthickness=0,activebackground=ACCENT,showvalue=False,
              command=lambda v:self.int_lbl.config(text=f"{int(float(v))} / 5")
              ).pack(fill=X,padx=14,pady=(0,10))

        # Tags
        tc=self._card(panel); tc.pack(fill=X,pady=(0,8))
        Label(tc,text="What's influencing it?",font=("Helvetica",10,"bold"),
              bg=BG_CARD,fg=TEXT_PRI).pack(anchor=W,padx=14,pady=(8,6))
        tr=Frame(tc,bg=BG_CARD); tr.pack(padx=10,pady=(0,8))
        self.tag_vars={}
        for i,tag in enumerate(TAGS_LIST):
            v=BooleanVar(value=False); self.tag_vars[tag]=v
            TagChip(tr,tag,v,TAG_COLORS[i]).pack(side=LEFT,padx=2)

        # Detected mood
        dc=self._card(panel); dc.pack(fill=X,pady=(0,8))
        di=Frame(dc,bg=BG_CARD); di.pack(fill=X,padx=14,pady=10)
        Frame(di,bg=ACCENT,width=3,height=22).pack(side=LEFT,padx=(0,10))
        Label(di,text="Camera detected:",font=("Helvetica",9),bg=BG_CARD,fg=TEXT_MUT).pack(side=LEFT)
        self.emotion_label=Label(di,text="—",font=("Helvetica",12,"bold"),bg=BG_CARD,fg=TEXT_MUT)
        self.emotion_label.pack(side=RIGHT)

        # Note
        nc=self._card(panel); nc.pack(fill=X,pady=(0,8))
        nh=Frame(nc,bg=BG_CARD); nh.pack(fill=X,padx=14,pady=(10,4))
        Label(nh,text="Write about it",font=("Helvetica",10,"bold"),bg=BG_CARD,fg=TEXT_PRI).pack(side=LEFT)
        self.sentiment_lbl=Label(nh,text="",font=("Helvetica",8,"bold"),bg=BG_CARD,fg=TEXT_MUT)
        self.sentiment_lbl.pack(side=RIGHT)
        self.note=Text(nc,height=5,bg=BG_INPUT,fg=TEXT_PRI,insertbackground=ACCENT,
                       relief=FLAT,padx=12,pady=10,font=("Helvetica",10),wrap=WORD,
                       highlightthickness=1,highlightbackground=BORDER,highlightcolor=ACCENT)
        self.note.pack(fill=X,padx=14,pady=(0,12))
        self.note.insert("1.0",self._placeholder)
        self.note.config(fg=TEXT_MUT)
        self.note.bind("<FocusIn>",self._clear_ph)
        self.note.bind("<FocusOut>",self._restore_ph)
        self.note.bind("<KeyRelease>",self._update_sentiment)

        # Save
        self.save_btn=PillButton(panel,"💾  Save Mood",self.save_mood,bg=GREEN,fg="#ffffff",h=44)
        self.save_btn.pack(fill=X,pady=(0,6))

    # ══════════════════════════════════════════════════════════════
    #  RECORDS PAGE
    # ══════════════════════════════════════════════════════════════
    def _build_records_page(self):
        p=self._page_records
        hdr=Frame(p,bg=BG); hdr.pack(fill=X,padx=20,pady=(16,8))
        Label(hdr,text="Records",font=("Georgia",18,"bold"),bg=BG,fg=TEXT_PRI).pack(side=LEFT)
        toggle=Frame(hdr,bg=ACCENT_LITE,highlightbackground=ACCENT,highlightthickness=1)
        toggle.pack(side=RIGHT)
        self._rec_view=StringVar(value="week")
        self._toggle_btns=[]
        for label,val in [("  Week  ","week"),("  Month  ","month")]:
            b=Radiobutton(toggle,text=label,variable=self._rec_view,value=val,
                          font=("Helvetica",9,"bold"),bg=ACCENT_LITE,fg=TEXT_MUT,
                          selectcolor=ACCENT,activebackground=ACCENT,
                          relief=FLAT,indicatoron=False,padx=14,pady=7,
                          command=self._switch_rec_view)
            b.pack(side=LEFT); self._toggle_btns.append((b,val))
        self._update_toggle_colors()
        self.rec_container=Frame(p,bg=BG)
        self.rec_container.pack(fill=BOTH,expand=True,padx=16,pady=(0,10))
        self.rec_week_frame=Frame(self.rec_container,bg=BG)
        self.rec_month_frame=Frame(self.rec_container,bg=BG)
        self.rec_week_frame.pack(fill=BOTH,expand=True)

    def _update_toggle_colors(self):
        v=self._rec_view.get()
        for btn,val in self._toggle_btns:
            btn.config(bg=ACCENT,fg="#000000") if val==v else btn.config(bg=ACCENT_LITE,fg=TEXT_MUT)

    def _switch_rec_view(self):
        self._update_toggle_colors(); v=self._rec_view.get()
        if v=="week":
            self.rec_month_frame.pack_forget()
            self.rec_week_frame.pack(fill=BOTH,expand=True)
            self._refresh_week_view()
        else:
            self.rec_week_frame.pack_forget()
            self.rec_month_frame.pack(fill=BOTH,expand=True)
            self._refresh_month_view()

    def _refresh_records(self): self._switch_rec_view()

    def _build_mood_summary(self,parent,period="month"):
        from collections import Counter
        today=datetime.date.today()
        if period=="month":
            entries=[e for e in self.entries if e["date"].startswith(f"{today.year}-{today.month:02d}")]
        else:
            ws=today-datetime.timedelta(days=6)
            entries=[e for e in self.entries if ws.isoformat()<=e["date"]<=today.isoformat()]
        total=len(entries); streak=streak_count(self.entries)
        moods=[e.get("manual_mood","") for e in entries if e.get("manual_mood")]
        counts=Counter(moods)
        card=self._card(parent); card.pack(fill=X,pady=(12,4))
        hdr=Frame(card,bg=BG_CARD); hdr.pack(fill=X,padx=16,pady=(12,8))
        Label(hdr,text="Mood Summary",font=("Georgia",13,"bold"),bg=BG_CARD,fg=TEXT_PRI).pack(anchor=W)
        stats=Frame(card,bg=BG_CARD); stats.pack(fill=X,padx=16,pady=(0,10))
        for icon,val,lbl in [("✏️",str(total),"entries"),("🔥",str(streak),"streak days")]:
            s=Frame(stats,bg=ACCENT_LITE,highlightbackground=BORDER,highlightthickness=1)
            s.pack(side=LEFT,padx=(0,10),ipadx=14,ipady=8)
            Label(s,text=f"{icon} {val}",font=("Helvetica",16,"bold"),bg=ACCENT_LITE,fg=TEXT_PRI
                  ).pack(anchor=W,padx=10,pady=(6,0))
            Label(s,text=lbl,font=("Helvetica",8),bg=ACCENT_LITE,fg=TEXT_MUT
                  ).pack(anchor=W,padx=10,pady=(0,6))
        if not entries:
            Label(card,text="No entries yet.",font=("Helvetica",9),bg=BG_CARD,fg=TEXT_MUT,pady=10).pack(); return
        bar=Canvas(card,height=14,bg=BG_CARD,highlightthickness=0)
        bar.pack(fill=X,padx=16,pady=(0,10))
        def _db(e=None):
            bar.delete("all"); W=bar.winfo_width() or 400; x=0
            for mood,cnt in counts.most_common():
                w2=int((cnt/total)*W)
                bar.create_rectangle(x,0,x+w2,14,fill=MOOD_COLORS.get(mood,ACCENT),outline=""); x+=w2
            bar.create_rectangle(x,0,W,14,fill=BORDER,outline="")
        bar.bind("<Configure>",_db); bar.after(50,_db)
        for mood,cnt in counts.most_common():
            c=MOOD_COLORS.get(mood,ACCENT); pct=round(cnt/total*100)
            row=Frame(card,bg=BG_CARD); row.pack(fill=X,padx=16,pady=2)
            dot=Canvas(row,width=12,height=12,bg=BG_CARD,highlightthickness=0)
            dot.pack(side=LEFT,padx=(0,8)); dot.create_oval(1,1,11,11,fill=c,outline="")
            Label(row,text=mood,font=("Helvetica",10,"bold"),bg=BG_CARD,fg=TEXT_PRI,
                  width=9,anchor=W).pack(side=LEFT)
            Label(row,text=f"{cnt} {'entry' if cnt==1 else 'entries'}",
                  font=("Helvetica",9),bg=BG_CARD,fg=TEXT_MUT,width=10,anchor=W).pack(side=LEFT)
            Label(row,text=f"{pct}%",font=("Helvetica",9,"bold"),bg=BG_CARD,fg=c
                  ).pack(side=RIGHT,padx=(0,4))
        Frame(card,bg=BG_CARD,height=10).pack()

    def _refresh_week_view(self):
        for w in self.rec_week_frame.winfo_children(): w.destroy()
        _,inner=self._scrollable(self.rec_week_frame)
        self._build_mood_summary(inner,period="week")
        today=datetime.date.today()
        days=[today-datetime.timedelta(days=i) for i in range(6,-1,-1)]
        by_date={}
        for e in self.entries: by_date.setdefault(e["date"],[]).append(e)
        for day in reversed(days):
            ds=day.isoformat(); de=by_date.get(ds,[]); is_today=(day==today)
            dh=Frame(inner,bg=BG); dh.pack(fill=X,pady=(6,3))
            Label(dh,text=f"{'● ' if is_today else '○ '}{day.strftime('%A')}",
                  font=("Helvetica",10,"bold"),bg=BG,fg=ACCENT if is_today else TEXT_PRI).pack(side=LEFT)
            Label(dh,text=day.strftime("%d %b"),font=("Helvetica",9),bg=BG,fg=TEXT_MUT).pack(side=LEFT,padx=6)
            if is_today:
                Label(dh,text="Today",font=("Helvetica",8,"bold"),bg=ACCENT,fg="#fff",padx=6,pady=2).pack(side=LEFT)
            if not de:
                ec=self._card(inner); ec.pack(fill=X,pady=(0,4))
                Label(ec,text="No entry logged",font=("Helvetica",9),bg=BG_CARD,fg=TEXT_MUT,padx=14,pady=10).pack(anchor=W)
            else:
                for e in de: self._week_entry_card(inner,e)

    def _week_entry_card(self,parent,entry):
        mood=entry.get("manual_mood","—"); time_=entry.get("time","—")
        note=entry.get("note","").strip(); tags=entry.get("tags",[])
        inten=entry.get("intensity",3); det=entry.get("detected_mood","—")
        color=MOOD_COLORS.get(mood,ACCENT)
        card=self._card(parent); card.pack(fill=X,pady=(0,6))
        Frame(card,bg=color,width=5).pack(side=LEFT,fill=Y)
        body=Frame(card,bg=BG_CARD,padx=12,pady=10); body.pack(side=LEFT,fill=X,expand=True)
        top=Frame(body,bg=BG_CARD); top.pack(fill=X)
        Label(top,text=MOOD_EMOJI.get(mood,""),font=("Segoe UI Emoji",16),bg=BG_CARD).pack(side=LEFT,padx=(0,6))
        Label(top,text=mood,font=("Helvetica",12,"bold"),bg=BG_CARD,fg=color).pack(side=LEFT)
        Label(top,text="★"*inten+"☆"*(5-inten),font=("Helvetica",9),bg=BG_CARD,fg=AMBER).pack(side=LEFT,padx=8)
        Label(top,text=time_,font=("Helvetica",9),bg=BG_CARD,fg=TEXT_MUT).pack(side=RIGHT)
        ar=Frame(body,bg=BG_CARD); ar.pack(fill=X,pady=(6,0))
        el=Label(ar,text="✏️ Edit",font=("Helvetica",8,"bold"),bg=ACCENT_LITE,fg=ACCENT,padx=8,pady=3,cursor="hand2")
        el.pack(side=LEFT,padx=(0,6))
        dl=Label(ar,text="🗑 Delete",font=("Helvetica",8,"bold"),bg="#ffe8e8",fg=RED,padx=8,pady=3,cursor="hand2")
        dl.pack(side=LEFT)
        el.bind("<Button-1>",lambda _:self._edit_entry(entry))
        dl.bind("<Button-1>",lambda _:self._delete_entry(entry))
        if det and det!="None":
            dr=Frame(body,bg=BG_CARD); dr.pack(fill=X,pady=(3,0))
            Label(dr,text=f"📷 Camera: {MOOD_EMOJI.get(det.capitalize(),'')} {det.capitalize()}",
                  font=("Helvetica",8),bg=BG_CARD,fg=TEXT_MUT).pack(anchor=W)
        if note:
            Label(body,text=f'"{note}"',font=("Helvetica",9,"italic"),
                  bg=BG_CARD,fg=TEXT_PRI,wraplength=500,justify=LEFT).pack(anchor=W,pady=(5,0))
        if tags:
            tr=Frame(body,bg=BG_CARD); tr.pack(anchor=W,pady=(5,0))
            for tag in tags:
                c=TAG_COLORS[TAGS_LIST.index(tag)] if tag in TAGS_LIST else ACCENT
                Label(tr,text=tag,font=("Helvetica",7,"bold"),bg=blend_color(c,40),fg=c,
                      padx=6,pady=2).pack(side=LEFT,padx=(0,4))

    def _edit_entry(self,entry):
        idx=next((i for i,e in enumerate(self.entries)
                   if e.get("date")==entry.get("date") and e.get("time")==entry.get("time")),None)
        if idx is None: return
        def on_save(updated):
            self.entries[idx]=updated; save_log(self.entries); self._refresh_records()
        EditEntryDialog(self.root,entry,on_save)

    def _delete_entry(self,entry):
        if not messagebox.askyesno("Delete Entry","Delete this entry?",icon="warning"): return
        self.entries=[e for e in self.entries
                       if not(e.get("date")==entry.get("date") and e.get("time")==entry.get("time"))]
        save_log(self.entries); self._refresh_records(); self._refresh_ai_banner()

    def _refresh_month_view(self):
        for w in self.rec_month_frame.winfo_children(): w.destroy()
        today=datetime.date.today(); year,month=today.year,today.month
        by_date={}
        for e in self.entries: by_date.setdefault(e["date"],[]).append(e)
        Label(self.rec_month_frame,text=today.strftime("%B %Y"),
              font=("Georgia",13,"bold"),bg=BG,fg=TEXT_PRI).pack(anchor=W,pady=(0,10))
        dow=Frame(self.rec_month_frame,bg=BG); dow.pack(fill=X)
        for d in ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]:
            Label(dow,text=d,font=("Helvetica",8,"bold"),width=6,bg=BG,fg=TEXT_MUT,anchor=CENTER
                  ).pack(side=LEFT,expand=True,fill=X)
        Frame(self.rec_month_frame,bg=BORDER,height=1).pack(fill=X,pady=4)
        grid=Frame(self.rec_month_frame,bg=BG); grid.pack(fill=BOTH,expand=True)
        for week in calendar.monthcalendar(year,month):
            row=Frame(grid,bg=BG); row.pack(fill=X,expand=True)
            for day_num in week:
                cell=Frame(row,bg=BG,width=80,height=72)
                cell.pack_propagate(False); cell.pack(side=LEFT,expand=True,fill=BOTH,padx=2,pady=2)
                if day_num==0: Frame(cell,bg=BG).pack(fill=BOTH,expand=True); continue
                ds=f"{year}-{month:02d}-{day_num:02d}"; de=by_date.get(ds,[])
                is_today=(day_num==today.day)
                bg_c=ACCENT_LITE if is_today else BG_CARD
                bc=ACCENT if is_today else BORDER
                inn=Frame(cell,bg=bg_c,highlightbackground=bc,highlightthickness=1)
                inn.pack(fill=BOTH,expand=True)
                Label(inn,text=str(day_num),font=("Helvetica",9,"bold" if is_today else "normal"),
                      bg=bg_c,fg=ACCENT if is_today else TEXT_MUT).pack(anchor=NW,padx=4,pady=2)
                if de:
                    er=Frame(inn,bg=bg_c); er.pack(expand=True)
                    for e in de[:2]:
                        Label(er,text=MOOD_EMOJI.get(e.get("manual_mood",""),""),
                              font=("Segoe UI Emoji",14),bg=bg_c).pack(side=LEFT,padx=1)
                    if len(de)>2: Label(inn,text=f"+{len(de)-2}",font=("Helvetica",7),bg=bg_c,fg=TEXT_MUT).pack()
                else:
                    Label(inn,text="+",font=("Helvetica",14),bg=bg_c,fg=BORDER).pack(expand=True)
        self._build_mood_summary(self.rec_month_frame,period="month")

    # ══════════════════════════════════════════════════════════════
    #  INSIGHTS PAGE
    # ══════════════════════════════════════════════════════════════
    def _build_insight_page(self):
        p=self._page_insight
        Label(p,text="Patterns & Insights",font=("Georgia",18,"bold"),bg=BG,fg=TEXT_PRI
              ).pack(anchor=W,padx=20,pady=(16,6))
        self.insight_frame=Frame(p,bg=BG)
        self.insight_frame.pack(fill=BOTH,expand=True,padx=20)

    def _refresh_insights(self):
        for w in self.insight_frame.winfo_children(): w.destroy()
        if len(self.entries)<3:
            Label(self.insight_frame,text="✨  Log at least 3 moods to unlock insights!",
                  bg=BG,fg=TEXT_MUT,font=("Helvetica",11),pady=40).pack(); return
        for title,body,color in self._compute_insights():
            card=self._card(self.insight_frame); card.pack(fill=X,pady=5)
            Frame(card,bg=color,width=5).pack(side=LEFT,fill=Y)
            inner=Frame(card,bg=BG_CARD,padx=14,pady=10); inner.pack(side=LEFT,fill=X,expand=True)
            Label(inner,text=title,font=("Helvetica",10,"bold"),bg=BG_CARD,fg=color).pack(anchor=W)
            Label(inner,text=body,font=("Helvetica",9),bg=BG_CARD,fg=TEXT_PRI,
                  wraplength=600,justify=LEFT).pack(anchor=W,pady=(2,0))

    def _compute_insights(self):
        from collections import Counter,defaultdict
        results=[]; entries=self.entries
        moods=[e.get("manual_mood","") for e in entries if e.get("manual_mood")]
        if not moods: return results
        top=Counter(moods).most_common(1)[0]
        results.append((f"{MOOD_EMOJI.get(top[0],'')}  Most frequent: {top[0]}",
                         f"Logged {top[0]} {top[1]}x — {round(top[1]/len(entries)*100)}% of entries.",
                         MOOD_COLORS.get(top[0],ACCENT)))
        sc={"Happy":4,"Excited":5,"Calm":4,"Neutral":3,"Sad":2,"Angry":1}
        dm=defaultdict(list)
        for e in entries:
            try:
                d=datetime.date.fromisoformat(e["date"])
                dm[d.strftime("%A")].append(sc.get(e.get("manual_mood","Neutral"),3))
            except: pass
        if dm:
            best=max(dm,key=lambda d:sum(dm[d])/len(dm[d]))
            worst=min(dm,key=lambda d:sum(dm[d])/len(dm[d]))
            results.append((f"📅  Best: {best}  ·  Toughest: {worst}",
                             f"Energy peaks on {best}s, dips on {worst}s.",BLUE))
        s=streak_count(entries)
        if s>=2: results.append((f"🔥  {s}-day streak!","Keep logging daily!",AMBER))
        if HAS_TEXTBLOB:
            ag,ch=0,0; pos,neg={"Happy","Excited","Calm"},{"Sad","Angry"}
            for e in entries:
                n=e.get("note","").strip()
                if not n: continue
                pol=TextBlob(n).sentiment.polarity; m=e.get("manual_mood","")
                if (pol>0.1 and m in pos) or (pol<-0.1 and m in neg): ag+=1
                ch+=1
            if ch>=3: results.append((f"✍️  Writing matches mood {round(ag/ch*100)}% of the time",
                                       "Journal and mood align well!",GREEN))
        at=[t for e in entries for t in e.get("tags",[])]
        if at:
            tt=Counter(at).most_common(3)
            results.append(("🏷️  Top tags","  ·  ".join(f"{t} ({n}x)" for t,n in tt),PINK))
        return results

    # ══════════════════════════════════════════════════════════════
    #  EXPORT PAGE
    # ══════════════════════════════════════════════════════════════
    def _build_export_page(self):
        p=self._page_export
        Label(p,text="Export Your Data",font=("Georgia",18,"bold"),bg=BG,fg=TEXT_PRI
              ).pack(anchor=W,padx=20,pady=(16,4))
        Label(p,text="Download your mood data in any format.",
              font=("Helvetica",10),bg=BG,fg=TEXT_MUT).pack(anchor=W,padx=20,pady=(0,16))
        self.export_inner=Frame(p,bg=BG)
        self.export_inner.pack(fill=BOTH,expand=True,padx=20)
        btn_row=Frame(p,bg=BG); btn_row.pack(anchor=W,padx=20,pady=(0,10))
        Button(btn_row,text="🗑 Clear History",command=self.clear_history,
               bg=RED,fg="white",font=("Helvetica",10,"bold"),relief=FLAT,padx=10,pady=6
               ).pack(side=LEFT,padx=(0,8))
        Button(btn_row,text="🔄 Reset Setup",command=self.reset_setup,
               bg=BLUE,fg="white",font=("Helvetica",10,"bold"),relief=FLAT,padx=10,pady=6
               ).pack(side=LEFT)

    def _refresh_export(self):
        for w in self.export_inner.winfo_children(): w.destroy()
        card=self._card(self.export_inner); card.pack(fill=X,pady=(0,16))
        inner=Frame(card,bg=BG_CARD,padx=16,pady=14); inner.pack(fill=X)
        Label(inner,text=f"📊  {len(self.entries)} entries ready to export",
              font=("Helvetica",12,"bold"),bg=BG_CARD,fg=TEXT_PRI).pack(anchor=W)
        options=[
            ("📋  Export as JSON","Full data backup — includes all fields.",self._export_json,ACCENT),
            ("📄  Export as CSV","Open in Excel or Google Sheets.",self._export_csv,BLUE),
            ("📑  Export PDF Report","Monthly summary with mood breakdown.",self._export_pdf,GREEN),
        ]
        for label,desc,cmd,color in options:
            row=self._card(self.export_inner); row.pack(fill=X,pady=5)
            Frame(row,bg=color,width=5).pack(side=LEFT,fill=Y)
            body=Frame(row,bg=BG_CARD,padx=16,pady=14); body.pack(side=LEFT,fill=X,expand=True)
            Label(body,text=label,font=("Helvetica",11,"bold"),bg=BG_CARD,fg=TEXT_PRI).pack(anchor=W)
            Label(body,text=desc,font=("Helvetica",9),bg=BG_CARD,fg=TEXT_MUT).pack(anchor=W,pady=(2,0))
            bf=Frame(row,bg=BG_CARD,padx=12); bf.pack(side=RIGHT,fill=Y)
            PillButton(bf,"Download",cmd,bg=color,fg="#ffffff",h=36).pack(expand=True,fill=BOTH,pady=14)
        if not HAS_FPDF:
            Label(self.export_inner,text="ℹ️  PDF export requires fpdf2: pip install fpdf2",
                  font=("Helvetica",8),bg=BG,fg=TEXT_MUT).pack(anchor=W,pady=(8,0))

    def clear_history(self):
        if messagebox.askyesno("Clear History","Delete ALL mood records?",icon="warning"):
            self.entries=[]; save_log(self.entries)
            self._refresh_export(); self._refresh_ai_banner(); self._refresh_streak_sidebar()

    def reset_setup(self):
        if messagebox.askyesno("Reset Setup","Restart onboarding on next launch?"):
            if os.path.exists(PROFILE_FILE): os.remove(PROFILE_FILE)
            messagebox.showinfo("Done","Please restart the app.")

    def _export_json(self):
        path=filedialog.asksaveasfilename(defaultextension=".json",
                                           filetypes=[("JSON","*.json")],
                                           initialfile=f"moodmirror_{datetime.date.today()}.json")
        if not path: return
        with open(path,"w") as f: json.dump(self.entries,f,indent=2)
        messagebox.showinfo("Done",f"Saved {len(self.entries)} entries.")

    def _export_csv(self):
        path=filedialog.asksaveasfilename(defaultextension=".csv",
                                           filetypes=[("CSV","*.csv")],
                                           initialfile=f"moodmirror_{datetime.date.today()}.csv")
        if not path: return
        fields=["date","time","manual_mood","detected_mood","intensity","tags","note","sentiment"]
        with open(path,"w",newline="",encoding="utf-8") as f:
            w=csv.DictWriter(f,fieldnames=fields,extrasaction="ignore")
            w.writeheader()
            for e in self.entries:
                row=e.copy(); row["tags"]=", ".join(e.get("tags",[])); w.writerow(row)
        messagebox.showinfo("Done",f"Saved to {path}")

    def _export_pdf(self):
        if not HAS_FPDF:
            messagebox.showerror("Missing Library","pip install fpdf2"); return
        from collections import Counter
        path=filedialog.asksaveasfilename(defaultextension=".pdf",
                                           filetypes=[("PDF","*.pdf")],
                                           initialfile=f"moodmirror_report_{datetime.date.today()}.pdf")
        if not path: return
        today=datetime.date.today()
        me=[e for e in self.entries if e["date"].startswith(f"{today.year}-{today.month:02d}")]
        pdf=FPDF(); pdf.add_page()
        pdf.set_font("Helvetica","B",22); pdf.set_text_color(30,27,58)
        pdf.cell(0,14,"MoodMirror AI - Monthly Report",ln=True)
        pdf.set_font("Helvetica","",11); pdf.set_text_color(148,144,176)
        pdf.cell(0,8,today.strftime("%B %Y"),ln=True); pdf.ln(6)
        pdf.set_font("Helvetica","B",13); pdf.set_text_color(30,27,58)
        pdf.cell(0,10,f"Total entries: {len(me)}",ln=True)
        pdf.cell(0,10,f"Streak: {streak_count(self.entries)} days",ln=True); pdf.ln(4)
        pdf.set_font("Helvetica","B",12); pdf.cell(0,10,"Mood Breakdown",ln=True)
        counts=Counter(e.get("manual_mood","") for e in me if e.get("manual_mood"))
        pdf.set_font("Helvetica","",11)
        for mood,cnt in counts.most_common():
            pct=round(cnt/len(me)*100) if me else 0
            pdf.cell(0,8,f"  {mood}: {cnt} entries ({pct}%)",ln=True)
        pdf.ln(4); pdf.set_font("Helvetica","B",12); pdf.cell(0,10,"Recent Entries",ln=True)
        pdf.set_font("Helvetica","",10)
        for e in sorted(self.entries,key=lambda x:x["date"]+x.get("time",""),reverse=True)[:15]:
            pdf.cell(0,7,f"  {e.get('date','—')}  {e.get('manual_mood','—')}  {'★'*e.get('intensity',3)}",ln=True)
            note=e.get("note","")
            if note:
                pdf.set_text_color(100,100,120)
                pdf.cell(0,6,f"    \"{note[:80]}{'…' if len(note)>80 else ''}\"",ln=True)
                pdf.set_text_color(30,27,58)
        pdf.output(path)
        messagebox.showinfo("Done",f"PDF saved to {path}")

    # ── Camera ────────────────────────────────────────────────────
    def start_camera(self):
        if not self.running:
            self.cap=cv2.VideoCapture(0); self.running=True
            self.start_btn.pack_forget(); self.stop_btn.pack(fill=X)
            self.video_label.config(text=""); self.update_frame()

    def stop_camera(self):
        self.running=False
        if self.cap: self.cap.release()
        self.stop_btn.pack_forget(); self.start_btn.pack(fill=X)
        self.video_label.config(image="",text="📷\n\nCamera inactive",fg=TEXT_MUT)
        self._clear_detected()

    def update_frame(self):
        if self.running:
            ret,frame=self.cap.read()
            if ret:
                if HAS_DEEPFACE:
                    try:
                        res=DeepFace.analyze(frame,actions=["emotion"],enforce_detection=False)
                        emotion=res[0]["dominant_emotion"] if isinstance(res,list) else res["dominant_emotion"]
                        self._update_detected(emotion)
                    except: pass
                frame=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)
                frame=cv2.resize(frame,(480,360))
                img=Image.fromarray(frame)
                imgtk=ImageTk.PhotoImage(image=img)
                self.video_label.imgtk=imgtk
                self.video_label.configure(image=imgtk)
            self.root.after(30,self.update_frame)

    # ── Save ──────────────────────────────────────────────────────
    def save_mood(self):
        now=datetime.datetime.now()
        raw=self.note.get("1.0",END).strip()
        note="" if raw==self._placeholder else raw
        tags=[t for t,v in self.tag_vars.items() if v.get()]
        sentiment="neutral"
        if HAS_TEXTBLOB and note:
            pol=TextBlob(note).sentiment.polarity
            sentiment="positive" if pol>0.1 else("negative" if pol<-0.1 else "neutral")
        manual=self.manual_mood.get()
        entry={"date":now.date().isoformat(),"time":now.strftime("%H:%M"),
               "manual_mood":manual,"detected_mood":self.current_emotion,
               "intensity":self.intensity.get(),"tags":tags,"note":note,"sentiment":sentiment}
        self.entries.append(entry); save_log(self.entries)
        self._refresh_streak_sidebar(); self._refresh_ai_banner()
        self.save_btn.set_text("✓  Saved!")
        self.root.after(1800,lambda:self.save_btn.set_text("💾  Save Mood"))

    def _refresh_streak_sidebar(self):
        s=streak_count(self.entries)
        self.sidebar_streak.config(text=f"🔥 {s} day streak" if s else "Start your streak!")

    # ── Placeholder ───────────────────────────────────────────────
    def _clear_ph(self,_=None):
        if self.note.get("1.0",END).strip()==self._placeholder:
            self.note.delete("1.0",END); self.note.config(fg=TEXT_PRI)
    def _restore_ph(self,_=None):
        if not self.note.get("1.0",END).strip():
            self.note.insert("1.0",self._placeholder); self.note.config(fg=TEXT_MUT)
    def _update_sentiment(self,_=None):
        if not HAS_TEXTBLOB: return
        raw=self.note.get("1.0",END).strip()
        if not raw or raw==self._placeholder: self.sentiment_lbl.config(text=""); return
        pol=TextBlob(raw).sentiment.polarity
        if pol>0.2:    self.sentiment_lbl.config(text="✦ Positive",fg=GREEN)
        elif pol<-0.2: self.sentiment_lbl.config(text="✦ Negative",fg=PINK)
        else:          self.sentiment_lbl.config(text="✦ Neutral",fg=TEXT_MUT)
    def _update_detected(self,emotion):
        self.current_emotion=emotion; c=MOOD_COLORS.get(emotion.capitalize(),ACCENT)
        self.emotion_label.config(text=f"{MOOD_EMOJI.get(emotion.capitalize(),'')} {emotion.capitalize()}",fg=c)
    def _clear_detected(self):
        self.current_emotion="None"; self.emotion_label.config(text="—",fg=TEXT_MUT)

    def _schedule_reminder(self):
        if not HAS_PLYER: return
        def check():
            now=datetime.datetime.now()
            try:
                p=load_profile(); reminder=p.get("reminder") if p else None
            except: reminder=None
            if reminder:
                th,tm=map(int,reminder.split(":"))
                if now.hour==th and now.minute==tm:
                    if not any(e["date"]==now.date().isoformat() for e in self.entries):
                        try: notification.notify(title="MoodMirror 🌸",
                                                  message="Time to log your mood!",timeout=8)
                        except: pass
            self.root.after(30000,check)
        self.root.after(5000,check)

# ─── Entry point ──────────────────────────────────────────────────
if __name__=="__main__":
    root=Tk()
    app=MoodMirrorApp(root)
    root.mainloop()