import time
import unittest

from app.systems.windows import PTYManager


class WindowsPTYManagerTests(unittest.TestCase):

    def test_terminal_lifecycle(self):
        """Test startup, command execution, resize and shutdown."""

        terminal = PTYManager()

        try:
            terminal.start()
            self.assertIsNotNone(terminal.process)

            time.sleep(0.5)
            terminal.write(b"echo D-CATT_TEST_SUCCESS\r\n")

            output = bytearray()
            deadline = time.monotonic() + 3

            while time.monotonic() < deadline:
                chunk = terminal.read_available(timeout=0.2)

                if chunk:
                    output.extend(chunk)

                if b"D-CATT_TEST_SUCCESS" in output:
                    break

            self.assertIn(b"D-CATT_TEST_SUCCESS", output)
            terminal.resize(30, 100)

        finally:
            terminal.close()

        self.assertIsNone(terminal.process)
        terminal.close()

    def test_terminal_natural_exit(self):
        """Verify that natural process exit sends an EOF signal."""

        terminal = PTYManager()

        try:
            terminal.start()
            terminal.write(b"exit\r\n")

            deadline = time.monotonic() + 3
            eof_received = False

            while time.monotonic() < deadline:
                data = terminal.read_available(timeout=0.2)

                if data == b"":
                    eof_received = True
                    break

            self.assertTrue(eof_received, "Expected an EOF signal.")

        finally:
            terminal.close()

    def test_read_available_timeout(self):
        """Verify read_available returns None when no output is available."""

        terminal = PTYManager()

        try:
            terminal.start()

            while terminal.read_available(timeout=0.5) is not None:
                pass

            start_time = time.monotonic()
            result = terminal.read_available(timeout=0.3)
            elapsed = time.monotonic() - start_time

            self.assertIsNone(result)
            self.assertGreaterEqual(elapsed, 0.25)
            self.assertLess(elapsed, 0.8)

        finally:
            terminal.close()

    def test_operations_after_close(self):
        """Verify write and resize are safe after terminal closure."""

        terminal = PTYManager()

        terminal.start()
        terminal.close()

        terminal.write(b"echo SHOULD_NOT_EXECUTE\r\n")
        terminal.resize(30, 100)

        self.assertIsNone(terminal.process)

    def test_terminal_restart_after_natural_exit(self):
        """Verify that a terminal can restart after natural process exit."""

        terminal = PTYManager()

        try:
            # Start the first CMD session and request natural exit.
            terminal.start()
            terminal.write(b"exit\r\n")

            deadline = time.monotonic() + 3
            eof_received = False

            while time.monotonic() < deadline:
                data = terminal.read_available(timeout=0.2)

                if data == b"":
                    eof_received = True
                    break

            self.assertTrue(eof_received, "Expected first session to exit.")
            self.assertIsNone(terminal.process)

            # Start a fresh CMD session.
            terminal.start()
            self.assertIsNotNone(terminal.process)

            # Verify that the restarted session accepts commands.
            terminal.write(b"echo RESTART_SUCCESS\r\n")

            output = bytearray()
            deadline = time.monotonic() + 3

            while time.monotonic() < deadline:
                chunk = terminal.read_available(timeout=0.2)

                if chunk:
                    output.extend(chunk)

                if b"RESTART_SUCCESS" in output:
                    break

            self.assertIn(b"RESTART_SUCCESS", output)

        finally:
            terminal.close()


if __name__ == "__main__":
    unittest.main()
