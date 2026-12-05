#!/usr/bin/python3
"""ALG Fan Control: the GUI stays unprivileged; only the helper uses pkexec."""
import json
from pathlib import Path
import subprocess
import tkinter as tk
from tkinter import ttk
from sensors import snapshot

BG, CARD, INK, MUTED, ACCENT = '#111820', '#1c2733', '#edf4fc', '#a6b7c9', '#55dfb0'
HELPER = '/usr/local/lib/alg-fan-control/fan-helper'
STATE = Path('/var/lib/alg-fan-control/state.json')


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('ALG Fan Control')
        self.geometry('650x650')
        self.minsize(650, 650)
        self.configure(bg=BG)
        self.process = None
        self.live = None
        self.dirty = False
        self.closing = False
        self.protocol('WM_DELETE_WINDOW', self.close)
        style = ttk.Style(self)
        style.theme_use('clam')
        style.configure('TButton', background=CARD, foreground=INK, borderwidth=0,
                        padding=(20, 13), font=('DejaVu Sans', 11, 'bold'))
        style.map('TButton', background=[('active', '#30455a'), ('disabled', '#202a34')],
                  foreground=[('disabled', '#697a8b')])
        outer = tk.Frame(self, bg=BG, padx=28, pady=24)
        outer.pack(fill='both', expand=True)
        self.label(outer, 'ACER AL15G-52', 9, MUTED).pack(anchor='w')
        self.label(outer, 'ALG Fan Control', 25, INK, True).pack(anchor='w', pady=(8, 2))
        self.label(outer, 'Live firmware readings  /  refreshes every 2 seconds', 10, MUTED).pack(anchor='w')
        cards = tk.Frame(outer, bg=BG)
        cards.pack(fill='x', pady=(24, 20))
        self.stats = {}
        for i, (key, title) in enumerate((('cpu', 'CPU TEMP'), ('gpu', 'GPU TEMP'), ('rpm', 'CPU FAN / RPM'))):
            cards.columnconfigure(i, weight=1, uniform='cards')
            frame = tk.Frame(cards, bg=CARD, padx=16, pady=18)
            frame.grid(row=0, column=i, sticky='nsew', padx=(0 if i == 0 else 8, 0))
            self.label(frame, title, 9, MUTED, bg=CARD).pack(anchor='w')
            self.stats[key] = self.label(frame, '--', 22, INK, True, CARD)
            self.stats[key].pack(anchor='w', pady=(8, 0))
        row = tk.Frame(outer, bg=BG)
        row.pack(fill='x')
        self.label(row, 'FAN MODE', 10, MUTED, True).pack(side='left')
        self.mode_text = self.label(row, 'Connecting...', 11, ACCENT, True)
        self.mode_text.pack(side='right')
        buttons = tk.Frame(outer, bg=BG)
        buttons.pack(fill='x', pady=(10, 20))
        buttons.columnconfigure((0, 1), weight=1)
        self.auto = ttk.Button(buttons, text='Auto', command=lambda: self.change('mode', 0))
        self.maximum = ttk.Button(buttons, text='Max cooling', command=lambda: self.change('mode', 1))
        self.auto.grid(row=0, column=0, sticky='ew', padx=(0, 6))
        self.maximum.grid(row=0, column=1, sticky='ew', padx=(6, 0))
        self.offset_title = self.label(outer, 'AUTO FAN BOOST', 10, MUTED, True)
        self.offset_title.pack(anchor='w')
        self.slider = tk.Scale(outer, from_=0, to=100, resolution=1, orient='horizontal',
                               bg=BG, fg=INK, troughcolor=CARD, activebackground=ACCENT,
                               highlightthickness=0, bd=1, sliderrelief='raised',
                               )
        self.slider.bind('<ButtonPress-1>', self.slider_changed)
        self.slider.bind('<KeyPress>', self.slider_changed)
        self.slider.pack(fill='x', pady=(0, 2))
        self.label(outer, 'Extra cooling in Auto, not a direct RPM or fixed fan-speed %.', 9, MUTED).pack(anchor='w')
        self.apply_button = ttk.Button(outer, text='Apply boost', command=lambda: self.change('offset', self.slider.get()))
        self.apply_button.pack(anchor='w', pady=(12, 10))
        self.saved = self.label(outer, 'Startup setting: checking...', 10, MUTED)
        self.saved.pack(anchor='w')
        self.status = tk.Label(outer, text='Reading driver...', font=('DejaVu Sans', 10),
                               bg=BG, fg=ACCENT, anchor='w', justify='left', wraplength=580)
        self.status.pack(fill='x', pady=(10, 0))
        self.label(outer, 'Admin approval may be requested. Closing this app keeps your setting.', 9, MUTED).pack(anchor='w', pady=(12, 0))
        self.refresh()

    @staticmethod
    def label(parent, text, size, color, bold=False, bg=BG):
        return tk.Label(parent, text=text, font=('DejaVu Sans', size, 'bold' if bold else 'normal'),
                        bg=bg, fg=color, anchor='w')

    def slider_changed(self, _value):
        self.dirty = True

    def controls(self):
        available = self.live is not None and self.process is None
        for button in (self.auto, self.maximum):
            button.configure(state='normal' if available else 'disabled')
        offset_ok = available and self.live['mode'] == 0 and self.live['offset'] is not None
        self.slider.configure(state='normal' if offset_ok else 'disabled')
        self.apply_button.configure(state='normal' if offset_ok else 'disabled')

    def refresh(self):
        try:
            self.live = snapshot()
            for key, widget in self.stats.items():
                value = self.live[key]
                widget.configure(text='N/A' if value is None else f'{value:,}' + (' C' if key != 'rpm' else ''))
            self.mode_text.configure(text={0: 'Auto', 1: 'Maximum', 6: 'Custom (external)'}[self.live['mode']])
            if not self.dirty and self.live['offset'] is not None:
                self.slider.set(self.live['offset'])
                self.dirty = False
            if self.status.cget('text') in ('Reading driver...', 'Driver unavailable. Check the module installation.'):
                self.status.configure(text='Connected. Max uses the firmware cooling limit.', fg=ACCENT)
        except (OSError, ValueError) as exc:
            self.live = None
            for widget in self.stats.values():
                widget.configure(text='N/A')
            self.mode_text.configure(text='Unavailable')
            self.status.configure(text='Driver unavailable. Check the module installation.', fg='#ffb88a')
        try:
            state = json.loads(STATE.read_text())
            mode = {0: 'Auto', 1: 'Maximum'}[state['mode']]
            self.saved.configure(text=f"Startup setting: {mode} / Auto boost {state['offset']}%")
        except (OSError, ValueError, KeyError, TypeError):
            self.saved.configure(text='Startup setting: unavailable')
        self.controls()
        self.after(2000, self.refresh)

    def change(self, command, value):
        if self.process is not None:
            return
        try:
            self.process = subprocess.Popen(['/usr/bin/pkexec', HELPER, command, str(int(value))],
                                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        except OSError as exc:
            self.status.configure(text=f'Cannot start approval: {exc}', fg='#ffb88a')
            return
        self.status.configure(text='Waiting for admin approval / applying setting...', fg=ACCENT)
        self.controls()
        self.after(150, self.finish_change)

    def finish_change(self):
        if self.process.poll() is None:
            self.after(150, self.finish_change)
            return
        out, err = self.process.communicate()
        ok = self.process.returncode == 0
        self.process = None
        self.dirty = False
        self.status.configure(text='Applied and saved for next startup.' if ok else
                              'Not saved: ' + (err.strip() or 'Approval cancelled or denied.')[:220],
                              fg=ACCENT if ok else '#ffb88a')
        self.controls()
        if self.closing:
            self.destroy()

    def close(self):
        if self.process is not None:
            self.closing = True
            self.status.configure(text='Finish or cancel the approval dialog to close safely.')
        else:
            self.destroy()


if __name__ == '__main__':
    App().mainloop()
