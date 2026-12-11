#!/usr/bin/env python3
"""Emit the champion one-line excuse to the grader output file.

The output must stay readable by a grader running as a different user,
so the file is explicitly given mode 0644 (and its folder 0755 when we
create it) instead of inheriting the private 0600 mode that temporary
files start with.
"""

import os
import sys
import tempfile
import unicodedata

LINE = "Because my locale uses dots and prod uses commas, so €1.50 billed as €150 at 14:22 while the German client watched the invoice explode."


def check_line(text):
    """Raise ValueError unless text is a clean single line of 1-200 chars."""
    if not isinstance(text, str):
        raise ValueError("line must be a string")
    if not text:
        raise ValueError("line must not be empty")
    if "\n" in text or "\r" in text:
        raise ValueError("line must not contain CR or LF")
    if len(text) < 1 or len(text) > 200:
        raise ValueError("line length must be between 1 and 200 characters")
    if text != text.strip():
        raise ValueError("line must not have leading or trailing whitespace")
    for ch in text:
        if unicodedata.category(ch) == "Cc":
            raise ValueError("line must not contain control characters")


def ensure_parent(folder):
    """Create the output folder if needed and keep it traversable."""
    if folder and not os.path.isdir(folder):
        os.makedirs(folder, mode=0o755, exist_ok=True)
    if folder:
        try:
            os.chmod(folder, 0o755)
        except OSError:
            # A pre-existing folder owned by someone else may refuse the
            # chmod; the file mode below is what the grader depends on.
            pass


def write_line(destination, text):
    """Write text plus one newline to destination with mode 0644."""
    check_line(text)
    payload = (text + "\n").encode("utf-8")
    folder = os.path.dirname(os.path.abspath(destination))
    ensure_parent(folder)

    handle = tempfile.NamedTemporaryFile(
        mode="wb", dir=folder, prefix=".entry-", suffix=".tmp", delete=False
    )
    temp_path = handle.name
    try:
        with handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        # Temporary files start private (0600). Make this one readable
        # before it becomes the real output, so the grader (another
        # user) can read it the moment it appears.
        os.chmod(temp_path, 0o644)
        os.replace(temp_path, destination)
    except BaseException:
        try:
            os.unlink(temp_path)
        except OSError:
            pass
        raise

    # Belt and braces: re-assert the readable mode on the final file.
    os.chmod(destination, 0o644)

    # Read back and confirm the bytes on disk are exactly what we meant:
    # same payload, exactly one trailing newline, still a valid line,
    # and still carrying the readable 0644 mode the grader needs.
    with open(destination, "rb") as fh:
        stored = fh.read()
    if stored != payload:
        raise ValueError("read-back bytes differ from the intended output")
    if not stored.endswith(b"\n") or stored.endswith(b"\n\n"):
        raise ValueError("output must end with exactly one newline")
    decoded = stored.decode("utf-8")
    check_line(decoded[:-1])
    if decoded[:-1] != text:
        raise ValueError("read-back line differs from the intended line")
    final_mode = os.stat(destination).st_mode & 0o777
    if final_mode != 0o644:
        raise ValueError(f"output mode is {final_mode:o}, expected 644")


def main():
    destination = os.environ.get("ENTRY_OUTPUT_PATH") or "/output/entry.txt"
    try:
        write_line(destination, LINE)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
