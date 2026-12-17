"""Print a small, read-only snapshot of this interpreter."""

import json
import sys
from dataclasses import asdict, dataclass


@dataclass
class Interpreter:
    executable: str
    version: str
    virtual_env: bool
    search_path: list[str]

    @classmethod
    def current(cls):
        return cls(sys.executable, sys.version.split()[0], sys.prefix != sys.base_prefix, sys.path)

    def to_json(self):
        return json.dumps(asdict(self), indent=2, ensure_ascii=False)


def main():
    print(Interpreter.current().to_json())


if __name__ == "__main__":
    main()
