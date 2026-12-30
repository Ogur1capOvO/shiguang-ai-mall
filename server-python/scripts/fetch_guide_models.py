"""python -m scripts.fetch_guide_models，支持 HF_ENDPOINT 镜像和续传。"""

import os
import shutil
from urllib.request import Request, urlopen

from app.modules.ai.model_files import MODELS, valid
from app.modules.ai.retrieval import ROOT


def fetch(models=MODELS):
    host = os.environ.get("HF_ENDPOINT", "https://huggingface.co").rstrip("/")
    for name, (repo, revision, files) in models.items():
        directory = ROOT / name
        directory.mkdir(parents=True, exist_ok=True)
        for filename, digest in files.items():
            target = directory / filename
            if valid(target, digest):
                print("OK", target)
                continue
            partial = target.with_suffix(target.suffix + ".partial")
            start = partial.stat().st_size if partial.exists() else 0
            remote = "onnx/" + filename if filename.endswith(".onnx") else filename
            url = f"{host}/Xenova/{repo}/resolve/{revision}/{remote}"
            headers = {"Range": f"bytes={start}-"} if start else {}
            with urlopen(Request(url, headers=headers), timeout=120) as response:
                mode = "ab" if response.status == 206 and start else "wb"
                with partial.open(mode) as out:
                    shutil.copyfileobj(response, out)
                length = response.headers.get("Content-Length")
                if length and partial.stat().st_size != int(length) + (
                    start if mode == "ab" else 0
                ):
                    raise OSError("下载中断，请重新运行以续传")
            if not valid(partial, digest):
                partial.unlink()
                raise ValueError(f"{filename} SHA-256 校验失败")
            partial.replace(target)
            print("OK", target)


if __name__ == "__main__":
    fetch()
