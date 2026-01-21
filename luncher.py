import subprocess
import sys
import os

# Use the same Python interpreter that is running this launcher
PYTHON_PATH = sys.executable  

# Path to your target script (same directory as launcher)
SCRIPT_PATH = os.path.abspath("test_chartpattern.py")

def run_external():
    try:
        subprocess.Popen([PYTHON_PATH, SCRIPT_PATH],
                         creationflags=subprocess.CREATE_NEW_CONSOLE)
        print(f"✅ Launched {SCRIPT_PATH} using: {PYTHON_PATH}")
    except Exception as e:
        print(f"❌ Failed to launch external process: {e}")

if __name__ == "__main__":
    run_external()
