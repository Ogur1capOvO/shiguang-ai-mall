"""商城端只读接口：首页、筛选项、列表、详情。"""


def test_home(client):
    resp = client.get("/api/shop/home")
    body = resp.json()
    assert resp.status_code == 200
    data = body["data"]
    assert len(data["categories"]) == 6
    assert data["hot"] and len(data["hot"]) <= 8
    assert len(data["deals"]) == 4
    assert data["coupons"]
    first = data["hot"][0]
    assert {"id", "name", "cover", "price", "marketPrice", "sales", "tags"} <= set(first)


def test_filters(client):
    resp = client.get("/api/shop/filters")
    data = resp.json()["data"]
    assert len(data["categories"]) == 6
    assert data["priceRanges"][0]["value"] == "0-199"
    assert "正品保障" in data["services"]


def test_product_page_and_keyword(client):
    resp = client.get("/api/shop/products", params={"page": 1, "size": 5})
    data = resp.json()["data"]
    assert data["size"] == 5
    assert data["pages"] >= 1
    assert len(data["list"]) <= 5

    keyword = client.get("/api/shop/products", params={"keyword": "耳机"}).json()["data"]
    assert keyword["total"] >= 1


def test_product_filter_by_category_and_price(client):
    data = client.get(
        "/api/shop/products", params={"category": "数码电子", "price": "0-199"}
    ).json()["data"]
    assert all(item["price"] <= 199 for item in data["list"])


def test_product_detail(client):
    listed = client.get("/api/shop/products", params={"size": 1}).json()["data"]["list"]
    product_id = listed[0]["id"]
    resp = client.get(f"/api/shop/products/{product_id}")
    data = resp.json()["data"]
    assert data["product"]["id"] == product_id
    assert data["product"]["images"]
    assert data["product"]["skus"]
    assert data["product"]["status"]["key"] in {"green", "amber", "red", "gray"}
    assert isinstance(data["recommend"], list)


def test_product_detail_not_found(client):
    resp = client.get("/api/shop/products/999999")
    assert resp.status_code == 404
    assert resp.json()["message"] == "商品不存在或已下架"


def test_login_summary(client):
    data = client.get("/api/shop/login-summary").json()["data"]
    assert "todayAmount" in data
    assert 0 <= data["orderRate"] <= 100


def test_shop_coupons(client):
    data = client.get("/api/shop/coupons").json()["data"]
    assert data and all(item["status"] == "进行中" for item in data)
