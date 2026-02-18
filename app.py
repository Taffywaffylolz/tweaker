#!/usr/bin/env python3
"""PyImGui PC Tweaker

A Windows-focused desktop tool that helps users apply safer, reversible
performance-oriented settings via an ImGui interface.
"""

from __future__ import annotations

import ctypes
import datetime as dt
import os
import platform
import subprocess
import sys
from dataclasses import dataclass, field
from typing import Callable, List

import glfw
import imgui
from imgui.integrations.glfw import GlfwRenderer


@dataclass
class ActionResult:
    name: str
    success: bool
    message: str
    command: str = ""


@dataclass
class TweakAction:
    name: str
    description: str
    command_builder: Callable[[bool], str]
    requires_admin: bool = False

    def build(self, apply_changes: bool) -> str:
        return self.command_builder(apply_changes)


@dataclass
class Profile:
    name: str
    description: str
    actions: List[TweakAction] = field(default_factory=list)


class CommandRunner:
    def __init__(self) -> None:
        self.is_windows = platform.system().lower() == "windows"

    def run(self, command: str, dry_run: bool) -> tuple[bool, str]:
        if dry_run:
            return True, f"[DRY RUN] {command}"

        if not self.is_windows:
            return False, "This command can only run on Windows."

        completed = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
        )
        output = (completed.stdout or "") + (completed.stderr or "")
        output = output.strip() or "Completed with no output."
        return completed.returncode == 0, output


def is_admin() -> bool:
    if platform.system().lower() != "windows":
        return os.geteuid() == 0 if hasattr(os, "geteuid") else False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def cmd_power_plan(high: bool) -> str:
    return "powercfg /S SCHEME_MIN" if high else "powercfg /S SCHEME_BALANCED"


def cmd_game_mode(on: bool) -> str:
    value = "0" if on else "1"
    return (
        "reg add \"HKCU\\Software\\Microsoft\\GameBar\" "
        f"/v AllowAutoGameMode /t REG_DWORD /d {value} /f"
    )


def cmd_hags(on: bool) -> str:
    value = "2" if on else "1"
    return (
        "reg add \"HKLM\\SYSTEM\\CurrentControlSet\\Control\\GraphicsDrivers\" "
        f"/v HwSchMode /t REG_DWORD /d {value} /f"
    )


def cmd_telemetry(off: bool) -> str:
    value = "0" if off else "3"
    return (
        "reg add \"HKLM\\SOFTWARE\\Policies\\Microsoft\\Windows\\DataCollection\" "
        f"/v AllowTelemetry /t REG_DWORD /d {value} /f"
    )


def cmd_network_tuning(on: bool) -> str:
    level = "disabled" if on else "normal"
    return f"netsh interface tcp set global autotuninglevel={level}"


def cmd_temp_cleanup(_: bool) -> str:
    return (
        "powershell -NoProfile -ExecutionPolicy Bypass -Command "
        '"Remove-Item -Path $env:TEMP\\* -Recurse -Force -ErrorAction SilentlyContinue"'
    )


def build_profiles() -> list[Profile]:
    return [
        Profile(
            name="Balanced Boost",
            description="Safe starter profile: power plan + cleanup + game mode.",
            actions=[
                TweakAction("High Performance Plan", "Sets power profile for responsiveness.", cmd_power_plan, True),
                TweakAction("Enable Game Mode", "Turns on Windows game mode behavior.", cmd_game_mode),
                TweakAction("Temporary File Cleanup", "Clears temp cache folders.", cmd_temp_cleanup),
            ],
        ),
        Profile(
            name="Low Latency",
            description="Network and scheduling oriented latency profile.",
            actions=[
                TweakAction("Disable TCP Auto-Tuning", "Can lower input/network jitter for some games.", cmd_network_tuning, True),
                TweakAction("Enable HAGS", "Hardware-accelerated GPU scheduling.", cmd_hags, True),
                TweakAction("High Performance Plan", "Power policy for lower frame-time spikes.", cmd_power_plan, True),
            ],
        ),
        Profile(
            name="FPS Focused",
            description="Applies aggressive but reversible FPS-oriented tweaks.",
            actions=[
                TweakAction("Enable HAGS", "Offloads scheduling to GPU when supported.", cmd_hags, True),
                TweakAction("Reduce Telemetry", "Lowers background diagnostics workload.", cmd_telemetry, True),
                TweakAction("Enable Game Mode", "Prioritizes active game process.", cmd_game_mode),
            ],
        ),
    ]


class TweakerApp:
    def __init__(self) -> None:
        self.runner = CommandRunner()
        self.admin = is_admin()
        self.profiles = build_profiles()
        self.selected_profile = 0
        self.dry_run = True
        self.log: list[ActionResult] = []
        self.custom_actions = [True, True, True]
        self.analysis = self.build_analysis()

    def build_analysis(self) -> dict[str, str]:
        return {
            "Platform": platform.platform(),
            "Python": sys.version.split()[0],
            "Admin": "Yes" if self.admin else "No",
            "CPU Cores": str(os.cpu_count() or "Unknown"),
            "Timestamp": dt.datetime.now().isoformat(timespec="seconds"),
        }

    @property
    def profile(self) -> Profile:
        return self.profiles[self.selected_profile]

    def apply_profile(self, apply_changes: bool = True) -> None:
        for action in self.profile.actions:
            if action.requires_admin and not self.admin:
                self.log.append(
                    ActionResult(
                        action.name,
                        False,
                        "Skipped: requires administrator privileges.",
                        command=action.build(apply_changes),
                    )
                )
                continue

            command = action.build(apply_changes)
            success, message = self.runner.run(command, self.dry_run or not apply_changes)
            self.log.append(ActionResult(action.name, success, message, command=command))

    def restore_defaults(self) -> None:
        restore_actions = [
            TweakAction("Balanced Power Plan", "Restore balanced power.", lambda _: cmd_power_plan(False), True),
            TweakAction("Game Mode Default", "Restore game mode defaults.", lambda _: cmd_game_mode(False)),
            TweakAction("HAGS Default", "Restore default GPU scheduling.", lambda _: cmd_hags(False), True),
            TweakAction("Telemetry Default", "Restore telemetry defaults.", lambda _: cmd_telemetry(False), True),
            TweakAction("TCP Auto-Tuning Normal", "Restore default tcp autotuning.", lambda _: cmd_network_tuning(False), True),
        ]
        for action in restore_actions:
            if action.requires_admin and not self.admin:
                self.log.append(
                    ActionResult(action.name, False, "Skipped: requires administrator privileges.", action.build(True))
                )
                continue
            command = action.build(True)
            success, message = self.runner.run(command, self.dry_run)
            self.log.append(ActionResult(action.name, success, message, command=command))

    def export_script(self) -> str:
        commands: list[str] = []
        for action in self.profile.actions:
            if action.requires_admin:
                commands.append(":: Requires admin")
            commands.append(action.build(True))

        script_body = "\n".join(commands)
        path = f"tweaker_export_{self.profile.name.lower().replace(' ', '_')}.cmd"
        with open(path, "w", encoding="utf-8") as f:
            f.write("@echo off\n")
            f.write("REM Generated by PyImGui PC Tweaker\n")
            f.write(script_body)
            f.write("\n")
        return os.path.abspath(path)

    def draw(self) -> None:
        imgui.begin("PyImGui PC Tweaker")
        imgui.text_colored("Performance / Latency / FPS Assistant", 0.2, 0.9, 0.4)
        if self.admin:
            imgui.text_colored("Running with administrator privileges", 0.2, 0.9, 0.4)
        else:
            imgui.text_colored("Not running as admin (some tweaks will be skipped)", 0.95, 0.72, 0.2)

        imgui.separator()
        imgui.text("System Snapshot")
        for key, value in self.analysis.items():
            imgui.bullet_text(f"{key}: {value}")

        imgui.separator()
        changed, self.selected_profile = imgui.combo(
            "Optimization Profile",
            self.selected_profile,
            [p.name for p in self.profiles],
        )
        if changed:
            self.log.append(ActionResult("Profile Changed", True, f"Selected {self.profile.name}"))

        imgui.text_wrapped(self.profile.description)
        _, self.dry_run = imgui.checkbox("Dry Run (recommended before apply)", self.dry_run)

        if imgui.button("Analyze / Refresh Snapshot"):
            self.analysis = self.build_analysis()
            self.log.append(ActionResult("Analyze", True, "Refreshed environment snapshot."))
        imgui.same_line()
        if imgui.button("Apply Selected Profile"):
            self.apply_profile(True)
        imgui.same_line()
        if imgui.button("Restore Defaults"):
            self.restore_defaults()

        if imgui.button("Export Profile Script (.cmd)"):
            out_path = self.export_script()
            self.log.append(ActionResult("Export", True, f"Saved script: {out_path}"))

        imgui.separator()
        imgui.text("Planned Actions")
        for action in self.profile.actions:
            req = " (admin)" if action.requires_admin else ""
            imgui.bullet_text(f"{action.name}{req}: {action.description}")

        imgui.separator()
        imgui.text("Execution Log")
        if imgui.button("Clear Log"):
            self.log.clear()

        child_height = 250
        imgui.begin_child("log", 0, child_height, border=True)
        if not self.log:
            imgui.text_disabled("No actions run yet.")
        else:
            for entry in reversed(self.log[-200:]):
                color = (0.4, 0.95, 0.4) if entry.success else (0.95, 0.45, 0.45)
                imgui.text_colored(f"[{entry.name}]", *color)
                imgui.same_line()
                imgui.text_wrapped(entry.message)
                if entry.command:
                    imgui.text_disabled(f"cmd> {entry.command}")
                imgui.separator()
        imgui.end_child()

        imgui.separator()
        disclaimer = (
            "Disclaimer: This tool applies operating-system configuration tweaks that can affect behavior. "
            "Always back up your system / restore point first, and test changes one profile at a time."
        )
        imgui.text_wrapped(disclaimer)

        imgui.end()


def impl_glfw_init(window_title: str = "PyImGui PC Tweaker"):
    width, height = 1200, 780
    if not glfw.init():
        raise RuntimeError("Could not initialize OpenGL context")

    glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
    glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
    glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)

    window = glfw.create_window(width, height, window_title, None, None)
    glfw.make_context_current(window)

    if not window:
        glfw.terminate()
        raise RuntimeError("Could not initialize window")

    return window


def main() -> int:
    window = impl_glfw_init()
    imgui.create_context()
    impl = GlfwRenderer(window)
    app = TweakerApp()

    try:
        while not glfw.window_should_close(window):
            glfw.poll_events()
            impl.process_inputs()

            imgui.new_frame()
            app.draw()

            imgui.render()
            impl.render(imgui.get_draw_data())
            glfw.swap_buffers(window)
    finally:
        impl.shutdown()
        glfw.terminate()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
