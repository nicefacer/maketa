import os
import sys

# Make `app` and `video_engine` importable when running pytest from backend/.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
