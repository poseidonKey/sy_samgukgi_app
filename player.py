# 삼국지 음원 전용 재생기 (AVFoundation 기반, 안정 최우선)
import os
import json
import tkinter as tk
from tkinter import ttk, messagebox

from AVFoundation import AVPlayer, AVPlayerItem, AVURLAsset
from Foundation import NSURL, NSRunLoop, NSDefaultRunLoopMode, NSDate
from CoreMedia import CMTimeMakeWithSeconds

CONFIG_FILE = "player_state.json"
ASSETS_DIR = "./assets"


class ThreeKingdomsPlayer:
    def __init__(self, root):
        self.root = root
        self.root.title("삼국지 음원 전용 재생기 (이어재생)")
        self.root.geometry("980x620")
        self.root.minsize(850, 500)

        # 다크/골드 삼국지풍 테마
        self.style = ttk.Style()
        self.style.theme_use("clam")
        self.bg_dark = "#1e1b18"
        self.panel_bg = "#27231f"
        self.gold = "#d4af37"
        self.gold_hover = "#e6c553"
        self.text_light = "#f5f2eb"
        self.text_dim = "#a8a29e"
        self.root.configure(bg=self.bg_dark)

        # 상태 변수
        self.music_files = []
        self.current_index = 0
        self.player = None
        self.player_item = None
        self.is_playing = False
        self.is_paused = False

        self.elapsed_sec = 0.0
        self.total_sec = 0.0
        self._scrubbing = False

        self.load_music_list()
        self.create_widgets()
        self.load_state()

        # 단축키 및 종료 이벤트
        self.root.bind("<space>", self.toggle_play_pause)
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

        # 실시간 타이머 시작
        self._schedule_timer()

    def load_music_list(self):
        if os.path.exists(ASSETS_DIR):
            self.music_files = sorted([f for f in os.listdir(ASSETS_DIR) if f.lower().endswith(".mp3")])
        else:
            self.music_files = []

    # ---------------- 오디오 제어 (AVFoundation) ----------------
    def load_track(self, index, start_sec=0.0):
        """지정 인덱스 트랙 로드 및 start_sec부터 재생"""
        self.stop_player()
        if not (0 <= index < len(self.music_files)):
            return

        self.current_index = index
        filename = self.music_files[index]
        filepath = os.path.join(ASSETS_DIR, filename)
        url = NSURL.fileURLWithPath_(os.path.abspath(filepath))

        asset = AVURLAsset.URLAssetWithURL_options_(url, None)
        self.player_item = AVPlayerItem.playerItemWithAsset_(asset)
        self.player = AVPlayer.playerWithPlayerItem_(self.player_item)

        # 총 길이
        dur = asset.duration()
        self.total_sec = dur.value / dur.timescale if dur.timescale > 0 else 0.0

        start_sec = max(0.0, start_sec)
        if self.total_sec > 0 and start_sec >= self.total_sec:
            start_sec = 0.0
        self.elapsed_sec = start_sec

        # 재생 시작
        if start_sec > 0:
            cm = CMTimeMakeWithSeconds(start_sec, 600)
            self.player.seekToTime_(cm)

        self.player.play()
        self.is_playing = True
        self.is_paused = False

        display_name = filename.replace(".mp3", "")
        self.current_label.config(text=display_name)
        self.status_label.config(text="상태: 재생 중 🎵", fg="#4ade80")
        self.play_btn.config(text="⏸ 일시정지")

        self.update_progress_bar()
        self.update_time_label()

    def pause(self):
        """일시정지"""
        if not self.player:
            return
        self.player.pause()
        self.is_playing = False
        self.is_paused = True
        self.play_btn.config(text="▶ 재생")
        self.status_label.config(text="상태: 일시정지", fg=self.text_dim)

    def stop(self):
        """완전 정지 (처음부터 리셋)"""
        self.stop_player()
        self.is_playing = False
        self.is_paused = False
        self.elapsed_sec = 0.0
        self.play_btn.config(text="▶ 재생")
        self.status_label.config(text="상태: 정지됨", fg=self.text_light)
        self.update_progress_bar()
        self.update_time_label()

    def stop_player(self):
        if self.player:
            try:
                self.player.pause()
                self.player.replaceCurrentItemWithPlayerItem_(None)
            except Exception:
                pass
            self.player = None
            self.player_item = None

    def seek(self, target_sec):
        """특정 위치로 이동"""
        if not self.player_item or self.total_sec <= 0:
            return
        target_sec = max(0.0, min(target_sec, self.total_sec))
        cm = CMTimeMakeWithSeconds(target_sec, 600)
        self.player.seekToTime_(cm)
        self.elapsed_sec = target_sec
        if self.is_playing:
            self.player.play()
        self.update_progress_bar()
        self.update_time_label()

    def auto_next_track(self):
        """곡이 끝나면 다음 곡으로 자동 전환"""
        if not self.music_files:
            return
        self.current_index = (self.current_index + 1) % len(self.music_files)
        self.listbox.selection_clear(0, tk.END)
        self.listbox.selection_set(self.current_index)
        self.listbox.see(self.current_index)
        self.load_track(self.current_index, 0.0)

    # ---------------- UI 구성 ----------------
    def create_widgets(self):
        # 상단 타이틀
        title_frame = tk.Frame(self.root, bg=self.panel_bg, height=60)
        title_frame.pack(fill=tk.X, padx=10, pady=10)
        title_frame.pack_propagate(False)
        tk.Label(
            title_frame,
            text=" ⚔️ 三國志 歷代 韻文 專用 再生器 ⚔️ ",
            font=("AppleGothic", 18, "bold"),
            fg=self.gold,
            bg=self.panel_bg,
        ).pack(expand=True)

        # 메인 컨테이너
        main_container = tk.Frame(self.root, bg=self.bg_dark)
        main_container.pack(fill=tk.BOTH, expand=True, padx=15, pady=15)

        # --- 왼쪽 창: 파일 리스트 ---
        left_frame = tk.Frame(main_container, bg=self.panel_bg, bd=2, relief=tk.GROOVE)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 8))

        tk.Label(
            left_frame,
            text="음원 목록 (총 {}곡)".format(len(self.music_files)),
            font=("AppleGothic", 12, "bold"),
            fg=self.gold,
            bg=self.panel_bg,
        ).pack(anchor=tk.W, padx=10, pady=8)

        list_scroll = tk.Frame(left_frame, bg=self.panel_bg)
        list_scroll.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))

        self.listbox = tk.Listbox(
            list_scroll,
            bg="#141210",
            fg=self.text_light,
            selectbackground=self.gold,
            selectforeground="#141210",
            font=("AppleGothic", 13),
            bd=0,
            highlightthickness=0,
        )
        self.listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb = ttk.Scrollbar(list_scroll, orient=tk.VERTICAL, command=self.listbox.yview)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.listbox.config(yscrollcommand=sb.set)

        self.listbox.bind("<<ListboxSelect>>", self.on_select_item)
        self.listbox.bind("<Double-Button-1>", lambda e: self.play_double_click())

        for f in self.music_files:
            self.listbox.insert(tk.END, f"  {f.replace('.mp3', '')}")

        # --- 오른쪽 창: 심플 제어판 ---
        right_frame = tk.Frame(main_container, bg=self.panel_bg, bd=2, relief=tk.GROOVE, width=400)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, padx=(8, 0))
        right_frame.pack_propagate(False)

        tk.Label(
            right_frame,
            text="재생 제어판",
            font=("AppleGothic", 14, "bold"),
            fg=self.gold,
            bg=self.panel_bg,
        ).pack(pady=20)

        now_playing = tk.Frame(right_frame, bg="#141210", bd=1, relief=tk.SOLID)
        now_playing.pack(fill=tk.X, padx=20, pady=10, ipady=15)
        tk.Label(now_playing, text="현재 선택된 곡", font=("AppleGothic", 10),
                 fg=self.text_dim, bg="#141210").pack()
        self.current_label = tk.Label(
            now_playing, text="선택된 곡 없음", font=("AppleGothic", 13, "bold"),
            fg=self.gold, bg="#141210", wraplength=340, justify=tk.CENTER
        )
        self.current_label.pack(pady=10, padx=5)
        self.status_label = tk.Label(
            now_playing, text="상태: 정지됨", font=("AppleGothic", 11),
            fg=self.text_light, bg="#141210"
        )
        self.status_label.pack(pady=5)

        self.time_label = tk.Label(
            right_frame, text="0:00 / 0:00", font=("AppleGothic", 11),
            fg=self.text_dim, bg=self.panel_bg
        )
        self.time_label.pack(pady=(12, 4))

        # 재생 바
        bar_frame = tk.Frame(right_frame, bg=self.panel_bg)
        bar_frame.pack(fill=tk.X, padx=25, pady=8)
        self.progress_canvas = tk.Canvas(bar_frame, height=16, bg="#141210", highlightthickness=0)
        self.progress_canvas.pack(fill=tk.X)
        self.progress_canvas.bind("<Button-1>", self.on_progress_click)
        self.progress_canvas.bind("<B1-Motion>", self.on_progress_drag)
        self._draw_progress_bar()

        # 버튼 영역
        btn_frame = tk.Frame(right_frame, bg=self.panel_bg)
        btn_frame.pack(pady=25)

        self.play_btn = tk.Button(
            btn_frame, text="▶ 재생", font=("AppleGothic", 13, "bold"),
            bg=self.gold, fg="#1e1b18", activebackground=self.gold_hover,
            activeforeground="#1e1b18", relief=tk.FLAT, padx=24, pady=10,
            command=self.toggle_play_pause_btn
        )
        self.play_btn.grid(row=0, column=0, padx=10)

        self.stop_btn = tk.Button(
            btn_frame, text="⏹ 정지", font=("AppleGothic", 13, "bold"),
            bg="#d97706", fg="#1e1b18", activebackground="#b45309",
            activeforeground="#1e1b18", relief=tk.FLAT, padx=24, pady=10,
            command=self.stop
        )
        self.stop_btn.grid(row=0, column=1, padx=10)

        tip_frame = tk.Frame(right_frame, bg=self.panel_bg)
        tip_frame.pack(side=tk.BOTTOM, pady=30)
        tk.Label(
            tip_frame,
            text="💡 팁: 스페이스바 또는 재생 버튼으로 이어서 재생\n"
                 "재생 바를 클릭하여 원하는 위치로 이동하세요.",
            font=("AppleGothic", 10),
            fg=self.text_dim,
            bg=self.panel_bg,
            justify=tk.CENTER,
        ).pack()

    # ---------------- 이벤트 핸들러 ----------------
    def on_select_item(self, event):
        sel = self.listbox.curselection()
        if sel:
            idx = sel[0]
            if idx != self.current_index and not self.is_playing:
                self.current_index = idx
                filename = self.music_files[idx]
                filepath = os.path.join(ASSETS_DIR, filename)
                self.current_label.config(text=filename.replace(".mp3", ""))
                self.load_track(idx, 0.0)

    def play_double_click(self):
        sel = self.listbox.curselection()
        if sel:
            self.current_index = sel[0]
            self.load_track(self.current_index, 0.0)

    def toggle_play_pause_btn(self):
        self.toggle_play_pause()

    def toggle_play_pause(self, event=None):
        if not self.music_files:
            return

        if self.is_playing:
            self.pause()
        else:
            # 일시정지 또는 대기 중 -> 이어재생
            if self.player_item and self.is_paused:
                # 같은 트랙, 일시정지 상태 -> 저장된 위치부터 이어재생
                self.player.play()
                self.is_playing = True
                self.is_paused = False
                self.play_btn.config(text="⏸ 일시정지")
                self.status_label.config(text="상태: 재생 중 🎵", fg="#4ade80")
            else:
                # 새 트랙 또는 완전 대기 -> 저장된 위치(elapsed_sec)부터 이어재생
                # (앱 종료 후 재실행 시 이전 위치부터 시작)
                sel = self.listbox.curselection()
                if sel:
                    self.current_index = sel[0]
                else:
                    self.listbox.selection_set(self.current_index)
                    self.listbox.see(self.current_index)
                start_sec = self.elapsed_sec if self.elapsed_sec > 0 else 0.0
                self.load_track(self.current_index, start_sec)

    # ---------------- 재생 바 ----------------
    def _draw_progress_bar(self):
        self.progress_canvas.delete("all")
        w = self.progress_canvas.winfo_width()
        h = self.progress_canvas.winfo_height()
        if w <= 1:
            w = 340
        self.progress_canvas.create_rectangle(0, 0, w, h, fill="#141210", outline="")
        self.progress_canvas.create_rectangle(0, 0, w, h, fill="#3a352f", outline="")
        if self.total_sec > 0:
            pct = min(self.elapsed_sec / self.total_sec, 1.0)
            bar_w = w * pct
            self.progress_canvas.create_rectangle(0, 0, bar_w, h, fill=self.gold, outline="")

    def update_progress_bar(self):
        self._draw_progress_bar()

    def update_time_label(self):
        def fmt(s):
            m = int(s // 60)
            sec = int(s % 60)
            return f"{m}:{sec:02d}"
        self.time_label.config(text=f"{fmt(self.elapsed_sec)} / {fmt(self.total_sec)}")

    def _schedule_timer(self):
        self._tick()
        self.root.after(200, self._schedule_timer)

    def _tick(self):
        # AVFoundation 이벤트 처리 (런루프 실행)
        try:
            NSRunLoop.currentRunLoop().runMode_beforeDate_(
                NSDefaultRunLoopMode, NSDate.dateWithTimeIntervalSinceNow_(0.01)
            )
        except Exception:
            pass

        if self._scrubbing or not self.player:
            return

        try:
            ct = self.player.currentTime()
            cur = ct.value / ct.timescale if ct.timescale > 0 else 0.0

            if cur > 0:
                self.elapsed_sec = cur

                if self.is_playing:
                    self.update_progress_bar()
                    self.update_time_label()

                    # 곡 종료 감지: 총 길이의 0.2초 이내 도달
                    if self.total_sec > 0 and cur >= self.total_sec - 0.2:
                        self.is_playing = False
                        self.root.after(100, self.auto_next_track)
        except Exception:
            pass

    def on_progress_click(self, event):
        self._scrubbing = True
        self.seek_from_canvas(event.x)
        self._scrubbing = False

    def on_progress_drag(self, event):
        self._scrubbing = True
        self.seek_from_canvas(event.x)

    def seek_from_canvas(self, x):
        if self.total_sec <= 0:
            return
        w = self.progress_canvas.winfo_width()
        if w <= 1:
            return
        pct = max(0.0, min(1.0, x / w))
        target = self.total_sec * pct
        self.seek(target)

    # ---------------- 상태 저장 및 복원 ----------------
    def load_state(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                idx = data.get("current_index", 0)
                elapsed = data.get("elapsed_sec", 0.0)
                if 0 <= idx < len(self.music_files):
                    self.current_index = idx
                    self.listbox.selection_set(idx)
                    self.listbox.see(idx)
                    filename = self.music_files[idx]
                    filepath = os.path.join(ASSETS_DIR, filename)
                    self.current_label.config(text=filename.replace(".mp3", ""))
                    # 길이 미리 로드
                    url = NSURL.fileURLWithPath_(os.path.abspath(filepath))
                    asset = AVURLAsset.URLAssetWithURL_options_(url, None)
                    dur = asset.duration()
                    self.total_sec = dur.value / dur.timescale if dur.timescale > 0 else 0.0
                    self.elapsed_sec = elapsed
                    self.update_progress_bar()
                    self.update_time_label()
                    self.status_label.config(text="상태: 이전 위치 복원됨", fg=self.gold)
            except Exception:
                pass
        elif self.music_files:
            self.listbox.selection_set(0)
            self.current_index = 0
            filename = self.music_files[0]
            self.current_label.config(text=filename.replace(".mp3", ""))

    def save_state(self):
        data = {
            "current_index": self.current_index,
            "elapsed_sec": self.elapsed_sec,
        }
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def on_closing(self):
        self.stop_player()
        self.save_state()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = ThreeKingdomsPlayer(root)
    root.mainloop()
