"""Open this file in Zed to observe the bug.

`cowsay` is declared in packages/inner/pyproject.toml and installed in
packages/inner/.venv. It is NOT installed in the outer-root .venv.

EXPECTED: Zed selects packages/inner/.venv; Pyright resolves `import cowsay`.
ACTUAL:   Zed selects the outer-root .venv; Pyright reports
          `Import "cowsay" could not be resolved`.
"""

import cowsay


def main() -> None:
    cowsay.cow("Which .venv is selected?")


if __name__ == "__main__":
    main()
