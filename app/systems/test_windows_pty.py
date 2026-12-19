
import time
import unittest

from app.systems.windows import PTYManager


class WindowsPTYManagerTests(unittest.TestCase):

    def test_terminal_lifecycle(self):
        """Test startup, command execution, resize and shutdown."""

        terminal = PTYManager()

        try:
            # Start the Windows command prompt.
            terminal.start()
            self.assertIsNotNone(terminal.process)

            # Give CMD time to initialize.
            time.sleep(0.5)

            # Execute a test command.
            terminal.write(b"echo D-CATT_TEST_SUCCESS\r\n")

            # Collect terminal output until the marker appears.
            output = bytearray()
            deadline = time.monotonic() + 3

            while time.monotonic() < deadline:
                chunk = terminal.read_available(timeout=0.2)

                if chunk:
                    output.extend(chunk)

                if b"D-CATT_TEST_SUCCESS" in output:
                    break

            self.assertIn(b"D-CATT_TEST_SUCCESS", output)

            # Verify terminal resizing does not raise an error.
            terminal.resize(30, 100)

        finally:
            # Always close the terminal, even if an assertion fails.
            terminal.close()

        self.assertIsNone(terminal.process)

        # Closing an already closed terminal should be safe.
        terminal.close()

    def test_terminal_natural_exit(self):
        """Verify that natural process exit sends an EOF signal."""

        terminal = PTYManager()

        try:
            # Start CMD and request a natural exit.
            terminal.start()
            terminal.write(b"exit\r\n")

            # Wait for the reader thread to report EOF.
            deadline = time.monotonic() + 3
            eof_received = False

            while time.monotonic() < deadline:
                data = terminal.read_available(timeout=0.2)

                if data == b"":
                    eof_received = True
                    break

            self.assertTrue(eof_received, "Expected an EOF signal.")

        finally:
            # Ensure cleanup even if the assertion fails.
            terminal.close()

        def test_read_available_timeout(self):
            """Verify read_available returns None when no output is available."""

        terminal = PTYManager()

        try:
            # Start CMD.
            terminal.start()

            # Drain initial CMD startup output.
            while terminal.read_available(timeout=0.5) is not None:
                pass

            # Measure how long an empty read takes.
            start_time = time.monotonic()
            result = terminal.read_available(timeout=0.3)
            elapsed = time.monotonic() - start_time

            # No output should be available.
            self.assertIsNone(result)

            # The call should respect the requested timeout.
            self.assertGreaterEqual(elapsed, 0.25)
            self.assertLess(elapsed, 0.8)

        finally:
            # Always clean up the terminal.
            terminal.close()

        def test_operations_after_close(self):
            """Verify write and resize are safe after terminal closure."""

        terminal = PTYManager()

        terminal.start()
        terminal.close()

        # These operations should safely return without raising errors.
        terminal.write(b"echo SHOULD_NOT_EXECUTE\r\n")
        terminal.resize(30, 100)

        # Verify the process remains closed.
        self.assertIsNone(terminal.process)

if __name__ == "__main__":
    unittest.main()
