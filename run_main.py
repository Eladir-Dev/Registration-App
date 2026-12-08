import subprocess
import sys
from pathlib import Path


if __name__ == "__main__":
    repository_root = Path(__file__).resolve().parent
    main_path = repository_root / "Code" / "src" / "main.py"
    result = subprocess.run(
        [sys.executable, str(main_path), *sys.argv[1:]],
        cwd=main_path.parent,
    )
    raise SystemExit(result.returncode)
