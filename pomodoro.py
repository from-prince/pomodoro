"""
Pomodoro Timer - 桌面番茄钟
番茄工作法: 25分钟工作, 5分钟短休息, 15分钟长休息
"""

import tkinter as tk
from tkinter import ttk, messagebox
import time
import math
import threading
import os
import json
from datetime import datetime

# 配置
CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pomodoro_config.json")

DEFAULT_CONFIG = {
    "work_time": 25 * 60,
    "short_break": 5 * 60,
    "long_break": 15 * 60,
    "pomodoro_count": 4,
    "always_on_top": True,
    "opacity": 0.95,
}

# 颜色方案
COLORS = {
    "bg": "#1a1a2e",
    "fg": "#e0e0e0",
    "accent": "#e94560",
    "accent2": "#0f3460",
    "success": "#16c79a",
    "warning": "#f5a623",
    "progress_bg": "#16213e",
    "card": "#222244",
    "card_hover": "#2a2a55",
    "text_dim": "#8888aa",
    "text_bright": "#ffffff",
}

PHASE_WORK = "work"
PHASE_SHORT_BREAK = "short_break"
PHASE_LONG_BREAK = "long_break"


class PomodoroTimer:
    def __init__(self):
        self.load_config()
        self.remaining = self.config["work_time"]
        self.total = self.config["work_time"]
        self.phase = PHASE_WORK
        self.is_running = False
        self.is_paused = False
        self.completed_pomodoros = 0
        self.current_pomodoro = 1
        self.timer_thread = None
        self.stop_flag = threading.Event()

    def load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r") as f:
                    self.config = {**DEFAULT_CONFIG, **json.load(f)}
            except:
                self.config = DEFAULT_CONFIG.copy()
        else:
            self.config = DEFAULT_CONFIG.copy()

    def save_config(self):
        with open(CONFIG_FILE, "w") as f:
            json.dump(self.config, f, indent=2)

    def get_phase_time(self):
        if self.phase == PHASE_WORK:
            return self.config["work_time"]
        elif self.phase == PHASE_SHORT_BREAK:
            return self.config["short_break"]
        else:
            return self.config["long_break"]

    def switch_phase(self, phase):
        self.phase = phase
        self.total = self.get_phase_time()
        self.remaining = self.total
        self.is_running = False
        self.is_paused = False

    def tick_second(self):
        """每秒减少1秒，返回是否归零"""
        if self.remaining > 0:
            self.remaining -= 1
        return self.remaining <= 0


class CircularProgress(tk.Canvas):
    """圆形进度条组件"""

    def __init__(self, parent, size=280, **kwargs):
        super().__init__(parent, width=size, height=size,
                         bg=COLORS["bg"], highlightthickness=0, **kwargs)
        self.size = size
        self.center = size // 2
        self.radius = size // 2 - 20
        self.line_width = 12

        self.bg_arc = None
        self.progress_arc = None
        self.inner_circle = None

        self.draw()

    def draw(self):
        self.delete("all")
        c = self.center
        r = self.radius
        lw = self.line_width

        # 外圈装饰
        self.create_oval(c - r - 4, c - r - 4, c + r + 4, c + r + 4,
                         outline=COLORS["progress_bg"], width=2)

        # 背景弧
        self.bg_arc = self.create_arc(c - r, c - r, c + r, c + r,
                                      start=90, extent=360,
                                      outline=COLORS["progress_bg"],
                                      width=lw, style="arc")

        # 进度弧
        self.progress_arc = self.create_arc(c - r, c - r, c + r, c + r,
                                            start=90, extent=360,
                                            outline=COLORS["accent"],
                                            width=lw, style="arc")

        # 内侧装饰圈
        self.create_oval(c - r // 2, c - r // 2, c + r // 2, c + r // 2,
                         outline=COLORS["progress_bg"], width=1)

    def set_progress(self, percentage, color=None):
        """0~1 百分比"""
        if self.progress_arc:
            color = color or COLORS["accent"]
            extent = -360 * min(max(percentage, 0), 1)
            self.itemconfig(self.progress_arc, extent=extent, outline=color)

    def set_color(self, color):
        if self.progress_arc:
            self.itemconfig(self.progress_arc, outline=color)


class SettingsDialog(tk.Toplevel):
    """设置对话框"""

    def __init__(self, parent, config, callback):
        super().__init__(parent)
        self.config = config
        self.callback = callback
        self.title("番茄钟设置")
        self.configure(bg=COLORS["bg"])
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self.setup_ui()
        self.center_window()

    def center_window(self):
        self.update_idletasks()
        w, h = 380, 320
        pw = self.master.winfo_width()
        ph = self.master.winfo_height()
        px = self.master.winfo_x()
        py = self.master.winfo_y()
        x = px + (pw - w) // 2
        y = py + (ph - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")

    def setup_ui(self):
        main = tk.Frame(self, bg=COLORS["bg"], padx=25, pady=20)
        main.pack(fill="both", expand=True)

        fields = [
            ("工作时间(分钟)", "work_time", self.config["work_time"] // 60),
            ("短休息(分钟)", "short_break", self.config["short_break"] // 60),
            ("长休息(分钟)", "long_break", self.config["long_break"] // 60),
            ("番茄数后长休息", "pomodoro_count", self.config["pomodoro_count"]),
        ]

        self.entries = {}
        for i, (label, key, val) in enumerate(fields):
            f = tk.Frame(main, bg=COLORS["bg"])
            f.pack(fill="x", pady=5)
            tk.Label(f, text=label, bg=COLORS["bg"], fg=COLORS["fg"],
                     font=("Microsoft YaHei", 11), width=16, anchor="w").pack(side="left")

            is_int = key == "pomodoro_count"
            vcmd = (self.register(self._validate_int), "%P") if is_int else None
            e = tk.Entry(f, bg=COLORS["card"], fg=COLORS["text_bright"],
                         font=("Microsoft YaHei", 11), width=8,
                         justify="center", relief="flat", bd=8,
                         validate="key" if is_int else None,
                         validatecommand=vcmd)
            e.insert(0, str(val))
            e.pack(side="right")
            self.entries[key] = e

        # 置顶选项
        top_frame = tk.Frame(main, bg=COLORS["bg"])
        top_frame.pack(fill="x", pady=(15, 5))
        self.always_on_top_var = tk.BooleanVar(value=self.config.get("always_on_top", True))
        tk.Checkbutton(top_frame, text="窗口置顶", variable=self.always_on_top_var,
                       bg=COLORS["bg"], fg=COLORS["fg"],
                       selectcolor=COLORS["card"],
                       font=("Microsoft YaHei", 10)).pack(side="left")

        # 按钮
        btn_frame = tk.Frame(main, bg=COLORS["bg"])
        btn_frame.pack(fill="x", pady=(15, 0))

        tk.Button(btn_frame, text="保存", command=self.save,
                  bg=COLORS["accent"], fg="white",
                  font=("Microsoft YaHei", 11, "bold"),
                  relief="flat", bd=0, padx=20, pady=6, cursor="hand2").pack(side="left", expand=True)

        tk.Button(btn_frame, text="取消", command=self.destroy,
                  bg=COLORS["card"], fg=COLORS["fg"],
                  font=("Microsoft YaHei", 11),
                  relief="flat", bd=0, padx=20, pady=6, cursor="hand2").pack(side="right", expand=True)

    def _validate_int(self, value):
        if value == "":
            return True
        try:
            int(value)
            return True
        except:
            return False

    def save(self):
        try:
            new_config = self.config.copy()
            new_config["work_time"] = int(self.entries["work_time"].get()) * 60
            new_config["short_break"] = int(self.entries["short_break"].get()) * 60
            new_config["long_break"] = int(self.entries["long_break"].get()) * 60
            new_config["pomodoro_count"] = int(self.entries["pomodoro_count"].get())
            new_config["always_on_top"] = self.always_on_top_var.get()

            if new_config["work_time"] < 60 or new_config["short_break"] < 60 or new_config["long_break"] < 60:
                messagebox.showwarning("提示", "时间不能少于1分钟", parent=self)
                return
            if new_config["pomodoro_count"] < 1:
                messagebox.showwarning("提示", "番茄数不能少于1", parent=self)
                return

            self.callback(new_config)
            self.destroy()
        except:
            messagebox.showerror("错误", "输入无效", parent=self)


class PomodoroApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("番茄钟")
        self.root.configure(bg=COLORS["bg"])
        self.root.minsize(400, 520)

        self.timer = PomodoroTimer()
        self.setup_window()
        self.setup_ui()
        self.update_display()

        # 绑定快捷键
        self.root.bind("<space>", lambda e: self.toggle_timer())
        self.root.bind("<Escape>", lambda e: self.reset_timer())
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def setup_window(self):
        w, h = 420, 560
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - w) // 2
        y = (sh - h) // 2
        self.root.geometry(f"{w}x{h}+{x}+{y}")
        self.root.attributes("-topmost", self.timer.config.get("always_on_top", True))
        self.root.attributes("-alpha", self.timer.config.get("opacity", 0.95))

    def setup_ui(self):
        # 主容器
        self.main = tk.Frame(self.root, bg=COLORS["bg"])
        self.main.pack(fill="both", expand=True, padx=20, pady=20)

        # 标题栏
        title_frame = tk.Frame(self.main, bg=COLORS["bg"])
        title_frame.pack(fill="x", pady=(0, 10))

        self.title_label = tk.Label(title_frame, text="🍅 专注时间",
                                    bg=COLORS["bg"], fg=COLORS["text_bright"],
                                    font=("Microsoft YaHei", 18, "bold"))
        self.title_label.pack(side="left")

        # 设置按钮
        self.settings_btn = tk.Button(title_frame, text="⚙", command=self.open_settings,
                                      bg=COLORS["bg"], fg=COLORS["text_dim"],
                                      font=("Microsoft YaHei", 16),
                                      relief="flat", bd=0, cursor="hand2",
                                      activebackground=COLORS["card"])
        self.settings_btn.pack(side="right")

        # 进度指示区
        progress_frame = tk.Frame(self.main, bg=COLORS["bg"])
        progress_frame.pack(expand=True, pady=10)

        # 圆形进度
        self.canvas = CircularProgress(progress_frame, size=280)
        self.canvas.pack()

        # 时间显示 (叠加在圆形上)
        self.time_label = tk.Label(progress_frame, text="25:00",
                                   bg=COLORS["bg"], fg=COLORS["text_bright"],
                                   font=("Microsoft YaHei", 48, "bold"))
        self.time_label.place(relx=0.5, rely=0.5, anchor="center",
                              in_=self.canvas)

        # 阶段标签
        self.phase_label = tk.Label(progress_frame, text="正在专注",
                                    bg=COLORS["bg"], fg=COLORS["accent"],
                                    font=("Microsoft YaHei", 12))
        self.phase_label.place(relx=0.5, rely=0.38, anchor="center",
                               in_=self.canvas)

        # 番茄计数
        self.count_label = tk.Label(progress_frame, text="第 0 / 4 个番茄",
                                    bg=COLORS["bg"], fg=COLORS["text_dim"],
                                    font=("Microsoft YaHei", 10))
        self.count_label.place(relx=0.5, rely=0.65, anchor="center",
                               in_=self.canvas)

        # 按钮区
        btn_frame = tk.Frame(self.main, bg=COLORS["bg"])
        btn_frame.pack(pady=15)

        self.start_btn = self._make_button(btn_frame, "▶ 开始", COLORS["success"],
                                           self.toggle_timer, 0, 0)
        self.reset_btn = self._make_button(btn_frame, "↺ 重置", COLORS["warning"],
                                           self.reset_timer, 0, 1)

        # 状态栏
        status_frame = tk.Frame(self.main, bg=COLORS["bg"])
        status_frame.pack(fill="x", pady=(5, 0))

        self.status_label = tk.Label(status_frame,
                                     text="按 空格键 开始/暂停  |  ESC 重置",
                                     bg=COLORS["bg"], fg=COLORS["text_dim"],
                                     font=("Microsoft YaHei", 9))
        self.status_label.pack()

        # 桌面通知
        try:
            from plyer import notification
            self.notifier = notification
        except ImportError:
            self.notifier = None

    def _make_button(self, parent, text, color, command, row, col):
        btn = tk.Button(parent, text=text, command=command,
                        bg=color, fg="white",
                        font=("Microsoft YaHei", 12, "bold"),
                        relief="flat", bd=0, padx=25, pady=10,
                        cursor="hand2", activebackground=color)
        btn.grid(row=row, column=col, padx=8)
        return btn

    def toggle_timer(self):
        if self.timer.is_running:
            self.timer.is_running = False
            self.timer.is_paused = True
            self.start_btn.config(text="▶ 继续", bg=COLORS["success"])
        else:
            if self.timer.remaining <= 0:
                return
            self.timer.is_running = True
            self.timer.is_paused = False
            self.start_btn.config(text="⏸ 暂停", bg=COLORS["warning"])
            self.timer.stop_flag.clear()
            if not self.timer.timer_thread or not self.timer.timer_thread.is_alive():
                self.timer.timer_thread = threading.Thread(target=self._run_timer, daemon=True)
                self.timer.timer_thread.start()

    def _run_timer(self):
        while self.timer.is_running and not self.timer.stop_flag.is_set():
            time.sleep(0.1)
            if self.timer.is_paused or self.timer.stop_flag.is_set():
                break
            time.sleep(0.9)

            if self.timer.remaining <= 0:
                self.root.after(0, self._on_timer_complete)
                return

            self.timer.tick_second()
            self.root.after(0, self.update_display)

    def _on_timer_complete(self):
        self.timer.is_running = False
        self.start_btn.config(text="▶ 开始", bg=COLORS["success"])

        if self.timer.phase == PHASE_WORK:
            self.timer.completed_pomodoros += 1
            msg = f"第 {self.timer.completed_pomodoros} 个番茄完成！休息一下吧~"
            self._show_notification("番茄完成！", msg)

            if self.timer.completed_pomodoros % self.timer.config["pomodoro_count"] == 0:
                self.timer.switch_phase(PHASE_LONG_BREAK)
                msg2 = "长休息时间到了！放松一下~"
            else:
                self.timer.switch_phase(PHASE_SHORT_BREAK)
                msg2 = "短休息时间~"
            self._show_notification("休息时间", msg2)

        else:
            self.timer.switch_phase(PHASE_WORK)
            self.timer.current_pomodoro = self.timer.completed_pomodoros + 1
            self._show_notification("休息结束", "开始下一个番茄吧！")

        self.update_display()

    def _show_notification(self, title, message):
        """显示系统通知(带声音)"""
        print(f"\a")  # 系统提示音
        try:
            self.root.bell()
        except:
            pass

        if self.notifier:
            try:
                self.notifier.notify(title=title, message=message, timeout=5)
                return
            except:
                pass

        # 回退：使用弹窗
        self.root.after(100, lambda: messagebox.showinfo(title, message))

    def reset_timer(self):
        self.timer.is_running = False
        self.timer.is_paused = False
        self.timer.stop_flag.set()
        self.timer.remaining = self.timer.get_phase_time()
        self.timer.total = self.timer.get_phase_time()
        self.start_btn.config(text="▶ 开始", bg=COLORS["success"])
        self.update_display()

    def update_display(self):
        """更新所有显示"""
        mins, secs = divmod(self.timer.remaining, 60)
        self.time_label.config(text=f"{mins:02d}:{secs:02d}")

        # 进度
        progress = 1 - (self.timer.remaining / self.timer.total) if self.timer.total > 0 else 0
        color = COLORS["accent"]

        if self.timer.phase == PHASE_WORK:
            phase_text = "🍅 专注中"
            color = COLORS["accent"]
            self.phase_label.config(fg=color)
            self.title_label.config(text="🍅 专注时间")
        elif self.timer.phase == PHASE_SHORT_BREAK:
            phase_text = "☕ 短休息"
            color = COLORS["success"]
            self.phase_label.config(fg=color)
            self.title_label.config(text="☕ 休息一下")
        else:
            phase_text = "🌿 长休息"
            color = COLORS["success"]
            self.phase_label.config(fg=color)
            self.title_label.config(text="🌿 休息一下")

        self.phase_label.config(text=phase_text)
        self.canvas.set_progress(progress, color)
        self.canvas.set_color(color)

        self.count_label.config(
            text=f"🍅 第 {self.timer.completed_pomodoros} / {self.timer.config['pomodoro_count']} 个"
        )

        # 更新标题栏
        if self.timer.is_running:
            icon = "▶" if self.timer.is_paused else "⏳"
            self.root.title(f"{icon} {mins:02d}:{secs:02d} - 番茄钟")
        else:
            self.root.title("番茄钟")

    def open_settings(self):
        was_running = self.timer.is_running
        if was_running:
            self.timer.is_running = False
            self.timer.is_paused = True
            self.timer.stop_flag.set()
            self.start_btn.config(text="▶ 继续", bg=COLORS["success"])

        def on_save(new_config):
            config = new_config
            self.timer.config.update(config)
            self.timer.save_config()

            # 更新当前阶段的总时间
            self.timer.total = self.timer.get_phase_time()
            if not self.timer.is_paused and not self.timer.is_running:
                self.timer.remaining = self.timer.total

            self.root.attributes("-topmost", config.get("always_on_top", True))
            self.update_display()

        SettingsDialog(self.root, self.timer.config, on_save)

    def on_closing(self):
        if self.timer.is_running:
            if not messagebox.askokcancel("退出", "计时器正在运行，确定退出吗？"):
                return
        self.timer.stop_flag.set()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    app = PomodoroApp()
    app.run()
