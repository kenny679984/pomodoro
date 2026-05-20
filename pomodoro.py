# -*- coding: utf-8 -*-
import tkinter as tk
from tkinter import messagebox
import winsound

WORK_COLOR = '#e74c3c'
BREAK_COLOR = '#2ecc71'
LONG_BREAK_COLOR = '#3498db'
BG = '#1a1a2e'
SURFACE = '#16213e'
TEXT = '#eeeeee'
MUTED = '#888888'
RING_BG = '#2a2a4a'

MODE_NAMES = {'work': '专注', 'shortBreak': '短休息', 'longBreak': '长休息'}


class PomodoroApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title('番茄钟')
        self.root.configure(bg=BG)
        self.root.resizable(False, False)

        self.mode = 'work'
        self.running = False
        self.remaining = 25 * 60
        self.total = 25 * 60
        self.session_count = 0
        self.durations = {'work': 25, 'shortBreak': 5, 'longBreak': 15}
        self._after_id = None

        self._build_ui()
        self._update_display()
        self._update_dots()
        self._update_mode_ui()
        self._center_window()

        self.root.bind('<space>', self._on_space)
        self.root.protocol('WM_DELETE_WINDOW', self._on_close)

    # ── UI construction ──────────────────────────────────────────────

    def _build_ui(self):
        # Canvas: progress ring + time text
        self.canvas = tk.Canvas(
            self.root, width=300, height=300,
            bg=BG, highlightthickness=0
        )
        self.canvas.pack(pady=(30, 10))

        # Background ring
        self.canvas.create_arc(
            25, 25, 275, 275,
            start=0, extent=359.99,
            outline=RING_BG, width=10, style='arc'
        )
        # Progress ring
        self.progress_arc = self.canvas.create_arc(
            25, 25, 275, 275,
            start=90, extent=-359.99,
            outline=WORK_COLOR, width=10, style='arc'
        )
        # Time text
        self.time_text = self.canvas.create_text(
            150, 137,
            text='25:00',
            font=('Segoe UI', 42),
            fill=TEXT
        )
        # Mode label
        self.mode_text = self.canvas.create_text(
            150, 178,
            text='专注',
            font=('Microsoft YaHei', 11),
            fill=MUTED
        )

        # Session dots
        dot_frame = tk.Frame(self.root, bg=BG)
        dot_frame.pack(pady=(0, 12))
        self.dot_canvases = []
        for _ in range(4):
            c = tk.Canvas(dot_frame, width=14, height=14,
                          bg=BG, highlightthickness=0)
            c.pack(side='left', padx=4)
            c.create_oval(2, 2, 12, 12, fill=RING_BG,
                          outline='', tags='dot')
            self.dot_canvases.append(c)

        # Buttons
        btn_frame = tk.Frame(self.root, bg=BG)
        btn_frame.pack(pady=(6, 12))

        # Start/Pause button
        self.btn_start = tk.Button(
            btn_frame, text='开始', font=('Microsoft YaHei', 11, 'bold'),
            bg=WORK_COLOR, fg='white', activebackground='#c0392b',
            activeforeground='white', relief='flat',
            padx=30, pady=8, cursor='hand2',
            command=self._toggle
        )
        self.btn_start.pack(side='left', padx=6)

        # Reset button
        btn_reset = tk.Button(
            btn_frame, text='重置', font=('Microsoft YaHei', 11),
            bg=SURFACE, fg=MUTED, activebackground='#2a2a5a',
            activeforeground=TEXT, relief='flat',
            padx=30, pady=8, cursor='hand2',
            command=self._reset
        )
        btn_reset.pack(side='left', padx=6)

        # Settings
        settings_frame = tk.Frame(self.root, bg=BG)
        settings_frame.pack(pady=(4, 6))

        self._add_spin(settings_frame, '专注', 'work', 0)
        self._add_spin(settings_frame, '短休息', 'shortBreak', 1)
        self._add_spin(settings_frame, '长休息', 'longBreak', 2)

        # Always on top
        self.top_var = tk.BooleanVar(value=False)
        top_cb = tk.Checkbutton(
            self.root, text='窗口置顶', variable=self.top_var,
            bg=BG, fg=MUTED, selectcolor=SURFACE,
            activebackground=BG, activeforeground=TEXT,
            font=('Microsoft YaHei', 9),
            command=self._toggle_top
        )
        top_cb.pack(pady=(0, 20))

    def _add_spin(self, parent, label, key, col):
        frame = tk.Frame(parent, bg=BG)
        frame.pack(side='left', padx=12)

        tk.Label(frame, text=label, font=('Microsoft YaHei', 9),
                 bg=BG, fg=MUTED).pack()

        sb = tk.Spinbox(
            frame, from_=1, to=120, width=5,
            font=('Segoe UI', 12),
            bg=SURFACE, fg=TEXT,
            buttonbackground=SURFACE,
            relief='flat', justify='center',
            textvariable=tk.StringVar(value=str(self.durations[key]))
        )
        sb.pack(pady=(2, 0))
        sb.bind('<FocusOut>', lambda e, k=key: self._on_duration_change(k))
        sb.bind('<Return>', lambda e, k=key: self._on_duration_change(k))

        # store refs
        if not hasattr(self, '_spins'):
            self._spins = {}
        self._spins[key] = sb

    # ── Timer logic ──────────────────────────────────────────────────

    def _toggle(self):
        if self.running:
            self._pause()
        else:
            self._start()

    def _start(self):
        self.running = True
        self.btn_start.config(text='暂停')
        self._tick()

    def _pause(self):
        self.running = False
        self.btn_start.config(text='开始')
        if self._after_id:
            self.root.after_cancel(self._after_id)
            self._after_id = None

    def _reset(self):
        self._pause()
        self.remaining = self._duration_for(self.mode) * 60
        self.total = self.remaining
        self._update_display()
        self._update_dots()

    def _tick(self):
        self.remaining -= 1
        self._update_display()

        if self.remaining <= 0:
            self._finish()
        else:
            self._after_id = self.root.after(1000, self._tick)

    def _finish(self):
        self.running = False
        self._after_id = None
        self.btn_start.config(text='开始')

        self._beep()
        prev_mode = self.mode

        if self.mode == 'work':
            self.session_count += 1
            self._update_dots()
            if self.session_count >= 4:
                self.mode = 'longBreak'
                self.total = self.durations['longBreak'] * 60
                self.session_count = 0
            else:
                self.mode = 'shortBreak'
                self.total = self.durations['shortBreak'] * 60
        else:
            self.mode = 'work'
            self.total = self.durations['work'] * 60

        self.remaining = self.total
        self._update_mode_ui()
        self._update_display()
        self._update_dots()

        # Show notification after UI update
        self.root.after(100, lambda: self._notify(prev_mode))

    def _notify(self, prev_mode):
        msgs = {
            'work': '休息一下吧！',
            'shortBreak': '休息结束，开始专注！',
            'longBreak': '长休息结束，开始专注！',
        }
        messagebox.showinfo('番茄钟', msgs.get(prev_mode, '时间到！'))

    def _beep(self):
        try:
            for _ in range(3):
                winsound.Beep(880, 120)
        except Exception:
            pass

    # ── Helpers ──────────────────────────────────────────────────────

    def _duration_for(self, mode):
        if mode == 'shortBreak':
            return self.durations['shortBreak']
        if mode == 'longBreak':
            return self.durations['longBreak']
        return self.durations['work']

    def _fmt(self, seconds):
        m = seconds // 60
        s = seconds % 60
        return f'{m:02d}:{s:02d}'

    def _update_display(self):
        progress = self.remaining / max(self.total, 1)
        extent = -359.99 * progress
        self.canvas.itemconfig(self.progress_arc, extent=extent)
        self.canvas.itemconfig(self.time_text, text=self._fmt(self.remaining))
        self.root.title(
            f'{self._fmt(self.remaining)} - {MODE_NAMES[self.mode]}')

    def _update_dots(self):
        for i, c in enumerate(self.dot_canvases):
            color = WORK_COLOR if i < self.session_count else RING_BG
            c.itemconfig('dot', fill=color)

    def _update_mode_ui(self):
        self.canvas.itemconfig(self.mode_text, text=MODE_NAMES[self.mode])
        if self.mode == 'shortBreak':
            color = BREAK_COLOR
        elif self.mode == 'longBreak':
            color = LONG_BREAK_COLOR
        else:
            color = WORK_COLOR
        self.canvas.itemconfig(self.progress_arc, outline=color)
        self.btn_start.config(bg=color)

    def _on_duration_change(self, key):
        sb = self._spins[key]
        try:
            val = int(sb.get())
            if val < 1:
                val = 1
            self.durations[key] = val
        except ValueError:
            pass
        sb.delete(0, 'end')
        sb.insert(0, str(self.durations[key]))

        # If not running and the changed duration matches current mode, reset timer
        is_current = (
            (self.mode == 'work' and key == 'work')
            or (self.mode == 'shortBreak' and key == 'shortBreak')
            or (self.mode == 'longBreak' and key == 'longBreak')
        )
        if not self.running and is_current:
            self.remaining = self.durations[key] * 60
            self.total = self.remaining
            self._update_display()

    def _toggle_top(self):
        self.root.attributes('-topmost', self.top_var.get())

    def _on_space(self, event):
        self._toggle()

    def _on_close(self):
        if self._after_id:
            self.root.after_cancel(self._after_id)
        self.root.destroy()

    def _center_window(self):
        self.root.update_idletasks()
        w = self.root.winfo_width()
        h = self.root.winfo_height()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - w) // 2
        y = (sh - h) // 2
        self.root.geometry(f'+{x}+{y}')

    def run(self):
        self.root.mainloop()


if __name__ == '__main__':
    PomodoroApp().run()
