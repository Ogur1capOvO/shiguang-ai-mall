from io import BytesIO

import pytest
from docx import Document
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.core.config import settings
from app.core.errors import BizError
from app.modules.ai.knowledge import parse, split

ROOT = "/api/admin/knowledge"


def test_parsers():
    doc = Document()
    doc.add_paragraph("保修期")
    doc.add_table(1, 1).cell(0, 0).text = "十二个月"
    buffer = BytesIO()
    doc.save(buffer)
    assert parse("test.docx", buffer.getvalue()) == "保修期\n十二个月"
    writer = PdfWriter()
    page = writer.add_blank_page(200, 200)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page["/Resources"][NameObject("/Font")] = DictionaryObject({NameObject("/F1"): font})
    content = DecodedStreamObject()
    content.set_data(b"BT /F1 12 Tf 30 60 Td (warranty) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(content)
    buffer = BytesIO()
    writer.write(buffer)
    assert "warranty" in parse("test.pdf", buffer.getvalue())
    for name in ("x.pdf", "x.docx", "x.md", "x.exe"):
        with pytest.raises(BizError):
            parse(name, b"")
    chunks = split("知识库测试。" * 120)
    assert len(chunks) > 1 and all(len(c) <= 210 for c in chunks)
    assert chunks[0][-24:] == chunks[1][:24]


def test_lifecycle(client, admin_headers, buyer_headers, monkeypatch):
    monkeypatch.setattr(settings, "guide_hybrid", False)
    monkeypatch.setattr(settings, "deepseek_api_key", "")
    assert client.get(ROOT, headers=buyer_headers).status_code == 403
    assert client.get(ROOT).status_code == 401

    def call(method, path="", status=200, **kwargs):
        res = client.request(method, ROOT + path, headers=admin_headers, **kwargs)
        assert res.status_code == status, res.text
        return res.json().get("data")

    text = "星露礼盒刻字支持六个汉字，刻字后无法修改。"
    body = call("POST", "/parse", files={"file": ("刻字.md", text.encode())})
    row = call("POST", json={**body, "category": "礼盒服务"})
    key = row["id"]
    path = "/" + key
    question = "星露礼盒刻字支持几个汉字"

    def public():
        data = client.post(
            "/api/app/ai/guide", headers=buyer_headers, json={"message": question}
        ).json()["data"]
        return any(item["id"] == key + "-1" for item in data["sources"])

    try:
        assert any(r["id"] == key for r in call("GET"))
        assert call("GET", path)["chunks"] == [text]
        assert not public()
        probe = call("POST", "/compare", json={"question": question, "draft": key})
        assert probe["matches"][0]["text"] == text
        call("PUT", path + "/publication", json={"published": True, "version": 1})
        assert public()
        assert call("POST", "/reindex")["count"] >= 9
        call("DELETE", path + "?version=2", 409)
        call("PUT", path + "/publication", 409, json={"published": False, "version": 1})
        call("PUT", path + "/publication", json={"published": False, "version": 2})
        assert not public()
        body.update(category="包装", content="新的礼盒刻字须知")
        call("PUT", path + "?version=3", json=body)
        assert call("GET", path)["chunks"] == [body["content"]]
        call("PUT", path + "?version=3", 409, json=body)
    finally:
        current = call("GET", path)
        if current["published"]:
            current = call(
                "PUT",
                path + "/publication",
                json={"version": current["version"], "published": False},
            )
        call("DELETE", path + "?version=" + str(current["version"]))
    call("GET", path, 404)
