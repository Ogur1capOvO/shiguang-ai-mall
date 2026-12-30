"""在项目自带主图上进行图像检索与零样本分类回归测试。"""

from io import BytesIO

import numpy as np

from app.modules.ai import vision

EXPECTED = {
    "headphone": "耳机",
    "speaker": "音箱",
    "shoes": "运动鞋",
    "watch": "腕表",
    "bottle": "水杯",
    "coffee": "咖啡",
    "chocolate": "巧克力",
    "scarf": "围巾",
}


def evaluate():
    names = list(EXPECTED)
    vectors = np.stack([vision.vector_for(f"/images/{name}.jpg") for name in names])
    correct = hits = 0
    for name, vector in zip(names, vectors, strict=True):
        label = vision.classify(vector)
        correct += bool(label and label[1] == EXPECTED[name])
        image = vision.decode((vision.PUBLIC / f"{name}.jpg").read_bytes())
        w, h = image.size
        buf = BytesIO()
        image.crop((w // 10, h // 10, w - w // 10, h - h // 10)).resize((320, 320)).save(
            buf, "JPEG", quality=60
        )
        scores = vectors @ vision.embed(vision.decode(buf.getvalue()))
        top = names[int(scores.argmax())] if scores.max() >= vision.MIN_SCORE else None
        hits += top == name
        print(name, label[1] if label else "abstain", top, round(float(scores.max()), 3))
    print(f"Top1={hits}/{len(names)} labels={correct}/{len(names)}")


if __name__ == "__main__":
    evaluate()
