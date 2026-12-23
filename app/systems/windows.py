import os
import queue
import threading

from winpty import PtyProcess


class PTYManager:
    def __init__(self):
        self.process = None
        self.output_queue = queue.Queue()
        self.reader_thread = None
        self.exit_status = None
        self._stop_reader = threading.Event()

    def start(self):
        # Don't start another process if one is already running.
        if self.process is not None:
            return

        # Remove leftover output/EOF markers from the previous session.
        while not self.output_queue.empty():
            try:
                self.output_queue.get_nowait()
            except queue.Empty:
                break

        self.exit_status = None

        child_env = os.environ.copy()
        child_env["TERM"] = "xterm-256color"
        child_env["COLORTERM"] = "truecolor"

        self.process = PtyProcess.spawn(
            "cmd.exe",
            cwd=os.getcwd(),
            env=child_env,
            dimensions=(24, 80)
        )

        self._stop_reader.clear()

        self.reader_thread = threading.Thread(
            target=self._reader,
            daemon=True
        )
        self.reader_thread.start()

    def _reader(self):
        # Keep a local reference because self.process may become None.
        process = self.process

        try:
            while not self._stop_reader.is_set():
                try:
                    data = process.read(1024)

                    if data:
                        self.output_queue.put(data.encode("utf-8"))

                except (EOFError, OSError):
                    break

        finally:
            # Save the exit status before releasing the process reference.
            self.exit_status = process.exitstatus

            # Notify the session that the terminal has ended.
            self.output_queue.put(b"")

            # Clear only if this is still the active process.
            if self.process is process:
                self.process = None

    def write(self, data):
        if self.process is None:
            return

        if isinstance(data, bytes):
            data = data.decode("utf-8", errors="replace")

        self.process.write(data)

    def resize(self, rows, columns):
        if self.process is None:
            return

        self.process.setwinsize(rows, columns)

    def read(self):
        if self.process is None and self.output_queue.empty():
            return None

        return self.output_queue.get()

    def read_available(self, timeout=0.1):
        if self.process is None and self.output_queue.empty():
            return None

        try:
            return self.output_queue.get(timeout=timeout)
        except queue.Empty:
            return None

    def close(self):
        process = self.process

        if process is None:
            return

        self.process = None
        self._stop_reader.set()

        try:
            process.close(force=True)
        except (OSError, EOFError):
            pass
        finally:
            if self.reader_thread is not None:
                self.reader_thread.join(timeout=1.0)
                self.reader_thread = None

        self.exit_status = process.exitstatus