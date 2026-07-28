from locust import HttpUser, between, task


class PaymentPathUser(HttpUser):
    wait_time = between(0.5, 2.0)

    def on_start(self):
        resp = self.client.post(
            "/api/v1/auth/login",
            data={"username": "viewer@pay.local", "password": "viewer123"},
        )
        self.token = resp.json()["access_token"] if resp.status_code == 200 else ""

    @property
    def headers(self):
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    @task(3)
    def dashboard(self):
        self.client.get("/api/v1/dashboard/stats", headers=self.headers)

    @task(3)
    def cases(self):
        self.client.get("/api/v1/cases", headers=self.headers)

    @task(2)
    def payments(self):
        self.client.get("/api/v1/payments", headers=self.headers)

    @task(1)
    def health(self):
        self.client.get("/health")
