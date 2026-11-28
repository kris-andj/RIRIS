import json
import subprocess
import sys


def main():
    try:
        podatki = json.load(sys.stdin)
    except json.JSONDecodeError:
        return
    pot = podatki.get("tool_input", {}).get("file_path", "")
    if not pot.endswith(".py"):
        return
    subprocess.run([sys.executable, "-m", "ruff", "format", pot], check=False)
    subprocess.run([sys.executable, "-m", "ruff", "check", "--fix", pot], check=False)


if __name__ == "__main__":
    main()
