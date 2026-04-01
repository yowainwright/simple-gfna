import json
from unittest.mock import patch


class TestHealthEndpoint:
    def test_returns_200(self, client):
        assert client.get("/api/health/").status_code == 200

    def test_returns_ok_status(self, client):
        assert client.get("/api/health/").json() == {"status": "ok"}

    def test_post_not_allowed(self, client):
        assert client.post("/api/health/").status_code == 405

    def test_put_not_allowed(self, client):
        assert client.put("/api/health/").status_code == 405


class TestUsersEndpoint:
    def test_returns_200(self, client):
        with patch("demo.views.time.sleep"):
            assert client.get("/api/users/").status_code == 200

    def test_returns_user_list(self, client):
        with patch("demo.views.time.sleep"):
            data = client.get("/api/users/").json()
        assert "users" in data
        assert len(data["users"]) == 3

    def test_user_structure(self, client):
        with patch("demo.views.time.sleep"):
            users = client.get("/api/users/").json()["users"]
        for user in users:
            assert "id" in user
            assert "name" in user

    def test_sleep_is_called(self, client):
        with patch("demo.views.time.sleep") as mock_sleep:
            client.get("/api/users/")
        mock_sleep.assert_called_once()

    def test_post_not_allowed(self, client):
        assert client.post("/api/users/").status_code == 405


class TestOrdersEndpoint:
    def test_valid_order_returns_201(self, client):
        with patch("demo.views.random.random", return_value=0.5):
            response = client.post(
                "/api/orders/",
                data=json.dumps({"item": "widget"}),
                content_type="application/json",
            )
        assert response.status_code == 201

    def test_created_response_shape(self, client):
        with patch("demo.views.random.random", return_value=0.5):
            data = client.post(
                "/api/orders/",
                data=json.dumps({"item": "widget"}),
                content_type="application/json",
            ).json()
        assert data["order"]["item"] == "widget"
        assert "id" in data["order"]

    def test_order_id_in_range(self, client):
        with patch("demo.views.random.random", return_value=0.5):
            order_id = client.post(
                "/api/orders/",
                data=json.dumps({"item": "widget"}),
                content_type="application/json",
            ).json()["order"]["id"]
        assert 1000 <= order_id <= 9999

    def test_missing_item_defaults_to_unknown(self, client):
        with patch("demo.views.random.random", return_value=0.5):
            data = client.post(
                "/api/orders/",
                data=json.dumps({}),
                content_type="application/json",
            ).json()
        assert data["order"]["item"] == "unknown"

    def test_random_rejection_returns_400(self, client):
        with patch("demo.views.random.random", return_value=0.01):
            response = client.post(
                "/api/orders/",
                data=json.dumps({"item": "widget"}),
                content_type="application/json",
            )
        assert response.status_code == 400
        assert response.json()["error"] == "invalid payload"

    def test_invalid_json_returns_400(self, client):
        with patch("demo.views.random.random", return_value=0.5):
            response = client.post(
                "/api/orders/",
                data="not-valid-json{{{",
                content_type="application/json",
            )
        assert response.status_code == 400
        assert response.json()["error"] == "invalid JSON"

    def test_empty_body_treated_as_empty_dict(self, client):
        with patch("demo.views.random.random", return_value=0.5):
            response = client.post(
                "/api/orders/",
                data="",
                content_type="application/json",
            )
        assert response.status_code == 201

    def test_get_not_allowed(self, client):
        assert client.get("/api/orders/").status_code == 405


class TestProductDetailEndpoint:
    def test_known_product_returns_200(self, client):
        with patch("demo.views.random.random", return_value=0.5):
            assert client.get("/api/products/1/").status_code == 200

    def test_known_product_response_shape(self, client):
        with patch("demo.views.random.random", return_value=0.5):
            data = client.get("/api/products/1/").json()
        assert data["id"] == 1
        assert "name" in data
        assert "price" in data

    def test_all_known_products_accessible(self, client):
        for pid in [1, 2, 3]:
            with patch("demo.views.random.random", return_value=0.5):
                assert client.get(f"/api/products/{pid}/").status_code == 200

    def test_random_404(self, client):
        with patch("demo.views.random.random", return_value=0.05):
            assert client.get("/api/products/1/").status_code == 404

    def test_unknown_product_returns_404(self, client):
        with patch("demo.views.random.random", return_value=0.5):
            assert client.get("/api/products/9999/").status_code == 404

    def test_404_response_shape(self, client):
        with patch("demo.views.random.random", return_value=0.05):
            assert "error" in client.get("/api/products/1/").json()

    def test_post_not_allowed(self, client):
        assert client.post("/api/products/1/").status_code == 405


class TestSlowEndpoint:
    def test_returns_200(self, client):
        with patch("demo.views.time.sleep"):
            assert client.get("/api/slow/").status_code == 200

    def test_returns_message(self, client):
        with patch("demo.views.time.sleep"):
            assert client.get("/api/slow/").json() == {"message": "slow response"}

    def test_sleep_is_called(self, client):
        with patch("demo.views.time.sleep") as mock_sleep:
            client.get("/api/slow/")
        mock_sleep.assert_called_once()

    def test_post_not_allowed(self, client):
        assert client.post("/api/slow/").status_code == 405
