"""python -m scripts.fetch_vision_models"""

from app.modules.ai.model_files import CLIP_FILES
from scripts.fetch_guide_models import fetch

if __name__ == "__main__":
    fetch(CLIP_FILES)
