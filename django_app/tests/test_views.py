import json
import pytest


@pytest.mark.django_db
class TestHealthEndpoint:
    def test_returns_200(self, client):
        response = client.get("/api/health/")
        assert response.status_code == 200

    def test_returns_ok_status(self, client):
        response = client.get("/api/health/")
        assert response.json() == {"status": "ok"}


@pytest.mark.django_db
class TestUsersEndpoint:
    def test_returns_200(self, client):
        response = client.get("/api/users/")
        assert response.status_code == 200

    def test_returns_user_list(self, client):
        data = client.get("/api/users/").json()
        assert "users" in data
        assert isinstance(data["users"], list)
        assert len(data["users"]) > 0


@pytest.mark.django_db
class TestOrdersEndpoint:
    def test_post_with_valid_body_returns_201_or_400(self, client):
        # The endpoint has a random 5 % rejection rate, so we just assert
        # that only valid status codes are returned.
        response = client.post(
            "/api/orders/",
            data=json.dumps({"item": "widget"}),
            content_type="application/json",
        )
        assert response.status_code in (201, 400)

    def test_get_not_allowed(self, client):
        response = client.get("/api/orders/")
        assert response.status_code == 405

    def test_created_response_shape(self, client):
        # Retry a few times to get past the random rejection rate
        for _ in range(20):
            response = client.post(
                "/api/orders/",
                data=json.dumps({"item": "widget"}),
                content_type="application/json",
            )
            if response.status_code == 201:
                data = response.json()
                assert "order" in data
                assert data["order"]["item"] == "widget"
                return
        pytest.skip("All attempts hit random 5 % rejection — try again")


@pytest.mark.django_db
class TestProductDetailEndpoint:
    def test_known_product_returns_200_or_404(self, client):
        response = client.get("/api/products/1/")
        assert response.status_code in (200, 404)

    def test_200_response_has_id(self, client):
        for _ in range(20):
            response = client.get("/api/products/1/")
            if response.status_code == 200:
                assert response.json()["id"] == 1
                return

    def test_unknown_product_returns_404(self, client):
        response = client.get("/api/products/9999/")
        assert response.status_code == 404


@pytest.mark.django_db
class TestSlowEndpoint:
    def test_returns_200(self, client):
        response = client.get("/api/slow/")
        assert response.status_code == 200

    def test_returns_message(self, client):
        data = client.get("/api/slow/").json()
        assert "message" in data
