"""Progress display with spinners and inline activity.

Inspired by Claude Code's clean terminal UI:
- Clear visual hierarchy with box-drawing characters
- Compact but informative tool call display
- Collapsible content hints for long outputs
- Consistent iconography
"""

import sys
import threading
import time
from enum import Enum
from typing import Optional


class StageStatus(Enum):
    PENDING = "pending"
    ACTIVE = "active"
    COMPLETED = "completed"
    FAILED = "failed"


# Video Editor pipeline stages
PIPELINE_STAGES = [
    ("music_generation", "Music generation"),
    ("music_analysis", "Music analysis"),
    ("music_editing", "Music editing"),
    ("shot_planning", "Shot planning"),
    ("footage_generation", "Footage generation"),
    ("assembly", "Final assembly"),
]

STAGE_NAMES = {stage[0]: stage[1] for stage in PIPELINE_STAGES}

# Spinner frames
SPINNER_FRAMES = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]

# Icons
ICON_ACTION = "⏺"
ICON_RESULT = "│"
ICON_SUCCESS = "✓"
ICON_FAILURE = "✗"
ICON_ARROW = "→"
ICON_BULLET = "•"
ICON_CORNER = "└"


class Colors:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    ITALIC = "\033[3m"
    # Foreground
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"
    # Bright
    BRIGHT_BLACK = "\033[90m"
    BRIGHT_GREEN = "\033[92m"
    BRIGHT_CYAN = "\033[96m"
    # 256 colors
    PURPLE = "\033[38;5;141m"
    LIGHT_BLUE = "\033[38;5;75m"
    ORANGE = "\033[38;5;208m"


class ProgressDisplay:
    """Displays pipeline progress with spinners and inline activity."""

    def __init__(self, enabled: bool = True, debug_mode: bool = False):
        self.enabled = enabled
        self.debug_mode = debug_mode  # Show full output without truncation
        self.stages: dict[str, StageStatus] = {
            stage[0]: StageStatus.PENDING for stage in PIPELINE_STAGES
        }
        self.current_stage: Optional[str] = None
        self.current_action: Optional[str] = None
        self._action_start_time: Optional[float] = None
        self._spinner_thread: Optional[threading.Thread] = None
        self._stop_spinner = threading.Event()
        self._lock = threading.Lock()
        self._last_tool_name: Optional[str] = None
        self._tool_repeat_count: int = 0
        self._tool_repeat_results: list[str] = []

    def start(self) -> None:
        """Start the progress display."""
        if not self.enabled:
            return
        self._stop_spinner.clear()
        self._spinner_thread = threading.Thread(target=self._spin, daemon=True)
        self._spinner_thread.start()

    def stop(self, show_summary: bool = False) -> None:
        """Stop the progress display."""
        if not self.enabled:
            return
        self._stop_spinner.set()
        if self._spinner_thread:
            self._spinner_thread.join(timeout=1)
        sys.stdout.write("\r\033[K")

        if show_summary:
            completed = sum(1 for s in self.stages.values() if s == StageStatus.COMPLETED)
            failed = sum(1 for s in self.stages.values() if s == StageStatus.FAILED)
            total = len(PIPELINE_STAGES)

            if failed == 0:
                sys.stdout.write(f"\n  {Colors.GREEN}{ICON_SUCCESS} Completed {completed}/{total} stages{Colors.RESET}\n\n")
            else:
                sys.stdout.write(f"\n  {Colors.YELLOW}{ICON_SUCCESS} Completed {completed}/{total} stages ({failed} failed){Colors.RESET}\n\n")

        sys.stdout.flush()

    def log_thinking(self, text: str) -> None:
        """Log agent's thinking/reasoning."""
        if not self.enabled or not text.strip():
            return

        with self._lock:
            sys.stdout.write("\r\033[K")
            sys.stdout.write("\n")
            sys.stdout.write(f"  {Colors.PURPLE}{ICON_ACTION} Thinking{Colors.RESET}\n")

            lines = text.strip().split('\n')
            line_count = len(lines)

            # In debug mode, show all lines; otherwise truncate
            if self.debug_mode or line_count <= 6:
                for line in lines:
                    wrapped = self._wrap_text(line, 76)
                    for wrapped_line in wrapped:
                        sys.stdout.write(f"  {Colors.BRIGHT_BLACK}{ICON_RESULT}{Colors.RESET} {Colors.DIM}{wrapped_line}{Colors.RESET}\n")
            else:
                for line in lines[:4]:
                    wrapped = self._wrap_text(line, 76)
                    for wrapped_line in wrapped:
                        sys.stdout.write(f"  {Colors.BRIGHT_BLACK}{ICON_RESULT}{Colors.RESET} {Colors.DIM}{wrapped_line}{Colors.RESET}\n")
                sys.stdout.write(f"  {Colors.BRIGHT_BLACK}  ... {line_count - 4} more lines{Colors.RESET}\n")

            sys.stdout.write("\n")
            sys.stdout.flush()

    def _wrap_text(self, text: str, width: int) -> list[str]:
        """Wrap text to specified width."""
        if len(text) <= width:
            return [text] if text else []

        words = text.split(' ')
        lines = []
        current_line = []
        current_len = 0

        for word in words:
            if current_len + len(word) + 1 <= width:
                current_line.append(word)
                current_len += len(word) + 1
            else:
                if current_line:
                    lines.append(' '.join(current_line))
                current_line = [word]
                current_len = len(word)

        if current_line:
            lines.append(' '.join(current_line))

        return lines if lines else ['']

    def log_tool_call(self, tool_name: str, inputs: dict) -> None:
        """Log a tool being called."""
        if not self.enabled:
            return

        self._action_start_time = time.time()

        # Color by tool category
        if "music" in tool_name:
            color = Colors.MAGENTA
        elif "video" in tool_name or "assemble" in tool_name:
            color = Colors.ORANGE
        elif "footage" in tool_name:
            color = Colors.CYAN
        else:
            color = Colors.LIGHT_BLUE

        # Format tool name
        display_name = tool_name.replace("_", " ").replace("music ", "").title()

        with self._lock:
            sys.stdout.write("\r\033[K")

            # Handle repeated calls
            if tool_name == self._last_tool_name:
                self._tool_repeat_count += 1
                self.current_action = f"{display_name} ({self._tool_repeat_count + 1}x)"
                return
            else:
                if self._tool_repeat_count > 0 and self._tool_repeat_results:
                    self._flush_repeated_results()
                self._last_tool_name = tool_name
                self._tool_repeat_count = 0
                self._tool_repeat_results = []

            sys.stdout.write(f"  {color}{ICON_ACTION} {display_name}{Colors.RESET}\n")

            # Display relevant inputs
            display_keys = [
                "mood", "genre", "duration_seconds", "duration_ms",
                "audio_path", "source_path", "output_path",
                "start_time", "end_time", "target_duration",
                "prompt", "description", "scene_id",
            ]

            shown_count = 0
            max_to_show = 4
            # Show prompt/description in full (wrapped), truncate other values
            full_display_keys = {"prompt", "description", "lyrics"}

            for key in display_keys:
                if key in inputs and shown_count < max_to_show:
                    val = str(inputs[key])
                    if key in full_display_keys and len(val) > 60:
                        # Show full value, wrapped
                        sys.stdout.write(f"  {Colors.BRIGHT_BLACK}{ICON_RESULT}{Colors.RESET} {Colors.DIM}{key}:{Colors.RESET}\n")
                        for wrapped_line in self._wrap_text(val, 76):
                            sys.stdout.write(f"  {Colors.BRIGHT_BLACK}{ICON_RESULT}{Colors.RESET}   {Colors.DIM}{wrapped_line}{Colors.RESET}\n")
                    else:
                        if len(val) > 60:
                            val = val[:57] + "..."
                        sys.stdout.write(f"  {Colors.BRIGHT_BLACK}{ICON_RESULT}{Colors.RESET} {Colors.DIM}{key}:{Colors.RESET} {val}\n")
                    shown_count += 1

            sys.stdout.flush()

    def _flush_repeated_results(self) -> None:
        """Flush accumulated repeated results."""
        if not self._tool_repeat_results:
            return

        count = len(self._tool_repeat_results)
        if count <= 3:
            for result_str in self._tool_repeat_results:
                sys.stdout.write(f"  {Colors.GREEN}{ICON_CORNER} {ICON_SUCCESS}{Colors.RESET} {Colors.DIM}{result_str}{Colors.RESET}\n")
        else:
            for result_str in self._tool_repeat_results[:2]:
                sys.stdout.write(f"  {Colors.GREEN}{ICON_CORNER} {ICON_SUCCESS}{Colors.RESET} {Colors.DIM}{result_str}{Colors.RESET}\n")
            sys.stdout.write(f"  {Colors.BRIGHT_BLACK}    ... and {count - 2} more{Colors.RESET}\n")
        sys.stdout.write("\n")
        self._tool_repeat_results = []

    def log_tool_result(self, tool_name: str, result: dict) -> None:
        """Log a tool result."""
        if not self.enabled:
            return

        success = result.get("success", True)

        with self._lock:
            sys.stdout.write("\r\033[K")

            # Accumulate repeated results
            if self._tool_repeat_count > 0 and tool_name == self._last_tool_name:
                if success:
                    result_str = self._build_result_summary(result)
                    self._tool_repeat_results.append(result_str)
                return

            # Fallback warnings (before success/failure line)
            if "fallback_log" in result:
                for entry in result["fallback_log"]:
                    sys.stdout.write(f"  {Colors.YELLOW}{ICON_RESULT} {entry}{Colors.RESET}\n")

            if success:
                sys.stdout.write(f"  {Colors.GREEN}{ICON_CORNER} {ICON_SUCCESS}{Colors.RESET}")

                # Build result summary
                result_parts = []

                # Backend info (for fallback transparency)
                if "backend_used" in result:
                    result_parts.append(f"via {result['backend_used']}")

                # File outputs
                for key in ["file_path", "output_path", "audio_path"]:
                    if key in result and result[key]:
                        val = str(result[key])
                        if len(val) > 40:
                            val = "..." + val[-37:]
                        result_parts.append(val)
                        break

                # Durations
                if "duration" in result:
                    result_parts.append(f"{result['duration']:.1f}s")

                # Counts
                for key in ["beat_count", "segment_count", "clip_count"]:
                    if key in result:
                        result_parts.append(f"{result[key]} {key.replace('_count', 's')}")

                # Tempo
                if "tempo" in result:
                    result_parts.append(f"{result['tempo']:.0f} BPM")

                if result_parts:
                    display = f" {ICON_ARROW} ".join(result_parts[:3])
                    sys.stdout.write(f" {Colors.DIM}{display}{Colors.RESET}")

                sys.stdout.write("\n\n")
            else:
                error = str(result.get("error", "unknown"))[:60]
                sys.stdout.write(f"  {Colors.RED}{ICON_RESULT} {ICON_FAILURE} {error}{Colors.RESET}\n\n")

            sys.stdout.flush()

    def _build_result_summary(self, result: dict) -> str:
        """Build compact summary of result."""
        parts = []
        for key in ["file_path", "output_path"]:
            if key in result:
                val = str(result[key])
                if len(val) > 30:
                    val = "..." + val[-27:]
                parts.append(val)
                break
        return " → ".join(parts) if parts else "done"

    def log_substep(self, message: str) -> None:
        """Log a substep."""
        if not self.enabled:
            return
        with self._lock:
            sys.stdout.write("\r\033[K")
            sys.stdout.write(f"  {Colors.BRIGHT_BLACK}{ICON_BULLET}{Colors.RESET} {Colors.DIM}{message}{Colors.RESET}\n")
            sys.stdout.flush()
            self.current_action = message
            self._action_start_time = time.time()

    def log_info(self, message: str) -> None:
        """Log an info message."""
        if not self.enabled:
            return
        with self._lock:
            sys.stdout.write("\r\033[K")
            sys.stdout.write(f"  {Colors.BRIGHT_BLACK}{ICON_BULLET}{Colors.RESET} {message}\n")
            sys.stdout.flush()

    def log_error(self, message: str) -> None:
        """Log an error message."""
        if not self.enabled:
            return
        with self._lock:
            sys.stdout.write("\r\033[K")
            sys.stdout.write(f"  {Colors.RED}{ICON_FAILURE}{Colors.RESET} {message}\n")
            sys.stdout.flush()

    def set_action(self, action: str) -> None:
        """Set the current action text."""
        if not self.enabled:
            return
        with self._lock:
            self.current_action = action
            self._action_start_time = time.time()

    def _spin(self) -> None:
        """Spinner thread."""
        frame_idx = 0
        while not self._stop_spinner.is_set():
            with self._lock:
                self._render_status(SPINNER_FRAMES[frame_idx])
            frame_idx = (frame_idx + 1) % len(SPINNER_FRAMES)
            time.sleep(0.1)

    def _render_status(self, spinner: str) -> None:
        """Render status line."""
        action = self.current_action or "Working..."

        elapsed_str = ""
        if self._action_start_time:
            elapsed = time.time() - self._action_start_time
            if elapsed >= 5:
                if elapsed < 60:
                    elapsed_str = f" {Colors.BRIGHT_BLACK}({int(elapsed)}s){Colors.RESET}"
                else:
                    mins = int(elapsed // 60)
                    secs = int(elapsed % 60)
                    elapsed_str = f" {Colors.BRIGHT_BLACK}({mins}m {secs}s){Colors.RESET}"

        status = f"{Colors.CYAN}{spinner}{Colors.RESET} {Colors.BOLD}{action}{Colors.RESET}{elapsed_str}"
        sys.stdout.write(f"\r\033[K{status}")
        sys.stdout.flush()
