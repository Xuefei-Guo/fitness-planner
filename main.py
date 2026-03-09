"""Entry point: run the Streamlit application"""
import subprocess
import sys
from pathlib import Path


def main():
    app_path = Path(__file__).parent / "app.py"
    subprocess.run(
        [sys.executable, "-m", "streamlit", "run", str(app_path), "--server.port", "8501"],
        check=True,
    )


if __name__ == "__main__":
    main()
