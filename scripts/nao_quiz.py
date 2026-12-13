"""NAO 趣味问答主持台，默认打开离线排练模式。"""

from __future__ import annotations

import argparse
import csv
import json
import random
import subprocess
import sys
import tkinter as tk
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from ipaddress import IPv4Address
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from embodied.domain.errors import RobotError
from embodied.service.config import Settings
from embodied.service.fake_robot import FakeRobot
from embodied.service.ports import RobotPort
from embodied.service.qi_robot import QiRobot

DEFAULT_DIR = Path(__file__).resolve().parents[1] / "data" / "nao_quiz"


def list_banks(directory: Path) -> dict[str, Path]:
    return {
        path.name: path
        for path in sorted(directory.iterdir(), key=lambda p: p.name.casefold())
        if path.suffix.lower() == ".csv"
        and path.is_file()
        and not path.name.startswith((".", "~$"))
    }


def discover_nao() -> list[str]:
    try:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "embodied.cli",
                "discover",
                "--robot",
                "nao",
                "--json",
            ],
            capture_output=True,
            encoding="utf-8",
            timeout=30,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("探测超时，请检查网络或手动填写 IP。") from exc
    if result.returncode == 1:
        return []
    if result.returncode:
        raise RuntimeError(result.stderr.strip()[-300:] or "NAO 探测失败")
    try:
        rows = json.loads(result.stdout)["groups"]["nao"]
        return list(dict.fromkeys(str(IPv4Address(row["ip"])) for row in rows))
    except (KeyError, TypeError, ValueError) as exc:
        raise RuntimeError("无法解析 NAO 探测结果。") from exc


def load_questions(path: Path) -> list[tuple[str, str]]:
    questions = []
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = csv.reader(file, strict=True)
        if next(rows, None) != ["题目", "答案"]:
            raise ValueError("CSV 首行应为「题目,答案」")
        for row in rows:
            if not any(field.strip() for field in row):
                continue
            if len(row) != 2 or not all(field.strip() for field in row):
                raise ValueError(f"CSV 第 {rows.line_num} 行需要完整的题目和答案两列")
            questions.append((row[0].strip(), row[1].strip()))
    if not questions:
        raise ValueError("题库中没有题目")
    return questions


def speak(robot: RobotPort, text: str, motion: bool) -> bool:
    if motion:
        try:
            robot.say(text, language="Chinese", animated=True)
            return True
        except RobotError:
            pass
    robot.say(text, language="Chinese")
    return False


class Quiz:
    def __init__(self, root: tk.Tk, args: argparse.Namespace):
        self.root = root
        root.title("NAO  ·  趣味问答主持台")
        root.minsize(800, 600)
        root.geometry("920x680")
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.robot: RobotPort | None = None
        self.busy = self.asked = self.closing = False
        self.questions: list[tuple[str, str]] = []
        self.index = 0
        self.demo = tk.BooleanVar(value=not args.ip)
        self.ip = tk.StringVar(value=args.ip or Settings().nao_ip)
        self.motion = tk.BooleanVar(value=not args.no_motion)
        self.shuffle = tk.BooleanVar(value=args.shuffle)
        self.status = tk.StringVar(
            value="选择题库后开始。排练只显示台词，不连接机器人。"
        )
        self.progress = tk.StringVar(value="等待开始")
        self.directory = args.csv.parent if args.csv else args.bank_dir
        self.bank = tk.StringVar(value=args.csv.name if args.csv else "")
        self.paths: dict[str, Path] = {}
        page = ttk.Frame(root, padding=22)
        page.pack(fill="both", expand=True)
        top = ttk.Frame(page)
        top.pack(fill="x")
        ttk.Label(
            top, text="NAO  /  趣味问答", font=("TkDefaultFont", 20, "bold")
        ).pack(side="left")
        self.start = ttk.Button(top, command=self.toggle)
        self.start.pack(side="right")
        self.scan = ttk.Button(top, text="探测 IP", command=self.discover)
        self.scan.pack(side="right", padx=4)
        self.entry = ttk.Combobox(top, textvariable=self.ip, width=16)
        self.entry.pack(side="right", padx=8)

        self.mode = ttk.Checkbutton(
            top, text="离线排练", variable=self.demo, command=self.refresh
        )
        self.mode.pack(side="right", padx=14)
        bar = ttk.Frame(page)
        bar.pack(fill="x", pady=16)
        ttk.Label(bar, text="题库").pack(side="left")
        self.combo = ttk.Combobox(
            bar, textvariable=self.bank, width=26, postcommand=self.reload_banks
        )
        self.combo.pack(side="left", padx=8, expand=True, fill="x")
        self.reload_banks()
        self.browse = ttk.Button(bar, text="选择目录…", command=self.choose)
        self.browse.pack(side="left")
        self.order = ttk.Checkbutton(bar, text="随机顺序", variable=self.shuffle)
        self.order.pack(side="left", padx=12)
        self.animate = ttk.Checkbutton(bar, text="伴随动作", variable=self.motion)
        self.animate.pack(side="left")
        ttk.Label(
            page, textvariable=self.progress, font=("TkDefaultFont", 14, "bold")
        ).pack(anchor="w")
        self.meter = ttk.Progressbar(page)
        self.meter.pack(fill="x", pady=(4, 10))
        self.card = tk.Text(
            page,
            wrap="char",
            height=6,
            width=40,
            bg="#ffffff",
            fg="#152941",
            relief="flat",
            padx=20,
            pady=16,
            highlightthickness=0,
        )
        self.card.pack(fill="both", expand=True)
        self.card.tag_configure(
            "question", font=("TkDefaultFont", 22, "bold"), spacing3=5
        )
        self.card.tag_configure(
            "hint", font=("TkDefaultFont", 13), foreground="#526982", spacing1=18
        )
        self.card.tag_configure(
            "answer", font=("TkDefaultFont", 18), foreground="#00685e", spacing1=5
        )
        self.show("准备好了吗？", "开始后先预览题目，点击「读题」才会朗读。")
        controls = ttk.Frame(page)
        controls.pack(fill="x", pady=16)
        self.buttons = []
        for i, (label, action) in enumerate(
            [
                ("读题", self.read),
                ("答对了", self.correct),
                ("再试一次", self.retry),
                ("公布答案", self.reveal),
                ("跳过", self.advance),
            ]
        ):
            controls.columnconfigure(i, weight=1, uniform="actions")
            button = ttk.Button(controls, text=label, command=action)
            button.grid(row=0, column=i, sticky="ew", ipady=10, padx=3)
            self.buttons.append(button)
        status = ttk.Label(
            page,
            textvariable=self.status,
            wraplength=740,
            anchor="nw",
            justify="left",
        )
        status.pack(fill="x")
        self.refresh()

    def reload_banks(self):
        try:
            self.paths = list_banks(self.directory)
        except OSError as exc:
            self.paths = {}
            self.status.set(f"无法读取题库目录，请重新选择。{exc}")
        else:
            if not self.paths:
                self.status.set(
                    f"目录内没有 CSV 题库，请选择其他目录。{self.directory}"
                )
            elif self.bank.get() not in self.paths:
                self.bank.set(
                    "demo.csv" if "demo.csv" in self.paths else next(iter(self.paths))
                )
                self.status.set(f"已读取 {len(self.paths)} 份题库 · {self.directory}")
        if not self.paths:
            self.bank.set("")
        self.combo.configure(values=list(self.paths))

    def choose(self):
        path = filedialog.askdirectory(
            initialdir=self.directory, title="选择 CSV 题库目录"
        )
        if path:
            self.directory = Path(path)
            self.bank.set("")
            self.reload_banks()

    def discover(self):
        self.status.set("正在探测局域网中的 NAO，请稍候…")
        self.entry.configure(values=[])

        def found(ips: list[str]):
            self.entry.configure(values=ips)
            if not ips:
                self.status.set("未发现 NAO，请检查是否在同一网络，或手动输入 IP。")
            elif len(ips) == 1:
                self.ip.set(ips[0])
                self.status.set(f"发现 NAO 候选地址 {ips[0]}，确认后点击连接。")
            else:
                self.ip.set("")
                self.status.set(f"发现 {len(ips)} 个候选地址，请从 IP 下拉框选择目标。")

        self.run(discover_nao, found)

    def show(self, question: str, answer: str):
        self.card.configure(state="normal")
        self.card.delete("1.0", "end")
        self.card.insert("end", question + "\n", "question")
        if self.robot is not None:
            self.card.insert("end", "主持人参考答案\n", "hint")
        self.card.insert("end", answer, "answer")
        self.card.yview_moveto(0)
        self.card.configure(state="disabled")

    def refresh(self):
        active = self.robot is not None
        locked = active or self.busy
        for widget in (self.mode, self.order, self.browse):
            widget.configure(state="disabled" if locked else "normal")
        self.combo.configure(state="disabled" if locked else "readonly")
        self.entry.configure(
            state="disabled" if locked or self.demo.get() else "normal"
        )
        self.scan.configure(state="disabled" if locked or self.demo.get() else "normal")
        self.animate.configure(state="disabled" if self.busy else "normal")
        self.start.configure(
            text="结束本轮"
            if active
            else ("开始排练" if self.demo.get() else "连接并开始"),
            state="disabled" if self.busy else "normal",
        )
        self.buttons[0].configure(text="重读题目" if self.asked else "读题")
        for i, b in enumerate(self.buttons):
            enabled = active and not self.busy and (self.asked or i in (0, 4))
            b.configure(state="normal" if enabled else "disabled")

    def run(self, work: Callable, done: Callable):
        self.busy = True
        self.refresh()
        future = self.pool.submit(work)

        def poll():
            if not future.done():
                self.root.after(50, poll)
                return
            self.busy = False
            try:
                result = future.result()
            except (RobotError, RuntimeError, OSError, ValueError) as exc:
                self.status.set(f"操作失败，可重试或结束本轮。{exc}")
            else:
                done(result)
            if self.closing:
                self.close()
            else:
                self.refresh()

        self.root.after(30, poll)

    def toggle(self):
        if self.robot is not None:
            if messagebox.askyesno("结束本轮", "结束后将清空本轮进度，确定结束吗？"):
                self.finish()
            return
        try:
            if self.bank.get() not in self.paths:
                raise ValueError("请先选择包含 CSV 文件的题库目录。")
            self.questions = load_questions(self.paths[self.bank.get()])
            if self.shuffle.get():
                random.shuffle(self.questions)
            ip = self.ip.get().strip()
            if not self.demo.get() and not ip:
                raise ValueError("请输入 NAO 的 IP 地址")
            robot = FakeRobot() if self.demo.get() else QiRobot(Settings(NAO_IP=ip))
        except (OSError, ValueError, csv.Error) as exc:
            messagebox.showerror("无法开始", str(exc))
            return
        self.status.set("正在准备…")

        def ready(_):
            self.robot = robot
            self.index = 0
            self.preview()
            self.status.set(
                "排练中 · 仅显示台词"
                if self.demo.get()
                else f"已连接 {ip}，点击读题开始。"
            )

        self.run(robot.connect, ready)

    def preview(self):
        self.asked = False
        self.progress.set(f"第 {self.index + 1} 题  /  共 {len(self.questions)} 题")
        self.meter.configure(value=self.index, maximum=len(self.questions))
        self.show(*self.questions[self.index])
        self.refresh()

    def advance(self):
        self.index += 1
        if self.index == len(self.questions):
            self.finish()
        else:
            self.preview()

    def finish(self):
        robot = self.robot
        self.robot = None
        self.asked = False
        self.progress.set(f"本轮结束  ·  已过 {self.index} / {len(self.questions)} 题")
        self.meter.configure(value=self.index)
        self.show("本轮结束", "可更换题库或重新开始。")
        if robot:
            self.run(robot.disconnect, lambda _: None)

    def say(self, text: str, advance: bool = False):
        robot = self.robot
        if robot is None or self.busy:
            return
        motion = self.motion.get()
        self.status.set(f"正在朗读 · {text}")

        def spoken(animated):
            prefix = "排练" if self.demo.get() else "NAO"
            if motion and not animated:
                self.motion.set(False)
                prefix += "（动作失败，已切换纯语音）"
            self.status.set(f"{prefix} · {text}")
            self.asked = True
            if advance:
                self.advance()

        self.run(lambda: speak(robot, text, motion), spoken)

    def read(self):
        self.say(self.questions[self.index][0])

    def correct(self):
        self.say(random.choice(("答对啦！给你鼓鼓掌！", "太棒了！你答对了！")), True)

    def retry(self):
        self.say("差一点点！再想一想，谁想来试试？")

    def reveal(self):
        self.say(f"我们来揭晓答案。答案是，{self.questions[self.index][1]}。", True)

    def close(self):
        self.closing = True
        if self.busy:
            self.status.set("等待当前操作结束后关闭…")
            return
        if self.robot:
            self.finish()
            return
        self.pool.shutdown(wait=False)
        self.root.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--ip", help="预填 NAO 地址并选择真机模式")
    target.add_argument("--dry-run", action="store_true", help="离线排练（默认）")
    banks = parser.add_mutually_exclusive_group()
    banks.add_argument(
        "--bank-dir", type=Path, default=DEFAULT_DIR, help="CSV 题库目录"
    )
    banks.add_argument("--csv", type=Path, help="指定初始题库，自动读取同目录 CSV")
    parser.add_argument("--shuffle", action="store_true", help="打乱题目顺序")
    parser.add_argument("--no-motion", action="store_true", help="关闭伴随动作")
    args = parser.parse_args()
    if args.csv and (not args.csv.is_file() or args.csv.suffix.lower() != ".csv"):
        parser.error("指定题库必须为存在的 CSV 文件")
    root = tk.Tk()
    Quiz(root, args)
    root.mainloop()


if __name__ == "__main__":
    main()
