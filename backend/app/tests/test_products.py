def test_products_crud_without_login(client):
    create_res = client.post(
        "/api/products",
        json={
            "product_name": "Whole Wheat Biscuits",
            "brand_name": "SuryaBake",
            "category": "Packaged Food",
            "manufacturer": "ABC Industries",
            "sku": "SB-001",
        },
    )
    assert create_res.status_code == 201
    product_id = create_res.get_json()["data"]["product"]["id"]

    list_res = client.get("/api/products")
    assert list_res.status_code == 200
    assert len(list_res.get_json()["data"]["products"]) == 1

    upd = client.put(
        f"/api/products/{product_id}",
        json={"brand_name": "SuryaBake Gold"},
    )
    assert upd.status_code == 200
    assert upd.get_json()["data"]["product"]["brand_name"] == "SuryaBake Gold"

    del_res = client.delete(f"/api/products/{product_id}")
    assert del_res.status_code == 200
    assert client.get("/api/products").get_json()["data"]["products"] == []
