from test_api import ApiFixture


class ExecutionTests(ApiFixture):
    def approve_invoice(self):
        p = self.invoice()
        response = self.client.post(f"/api/patterns/{p['id']}/approve", json={"version": p["version"], "acknowledge_wrong_fires": True})
        self.assertEqual(response.status_code, 200)
        return p

    def propose(self, p):
        return self.client.post(f"/api/patterns/{p['id']}/simulate", json={"version": p["version"], "event_id": "invoice-0"})

    def test_approval_is_required_and_wrong_fires_acknowledged(self):
        p = self.invoice()
        self.assertEqual(self.propose(p).status_code, 409)
        self.assertEqual(self.client.post(f"/api/patterns/{p['id']}/approve", json={"version": 1}).status_code, 409)

    def test_idempotent_simulation_and_partial_undo(self):
        p = self.approve_invoice()
        run = self.propose(p).json()
        self.assertEqual(self.propose(p).json()["id"], run["id"])
        url = f"/api/runs/{run['id']}"
        self.assertEqual(self.client.post(url + "/confirm").json()["status"], "completed")
        self.assertEqual(self.client.post(url + "/confirm").json()["status"], "completed")
        self.assertEqual(self.client.post(url + "/undo").json()["status"], "partially_undone")
        self.assertEqual(len(self.client.get("/api/workspace").json()["runs"]), 1)

    def test_global_pause_blocks_pending_confirmation(self):
        p = self.approve_invoice()
        run = self.propose(p).json()
        self.client.patch("/api/workspace", json={"paused": True})
        self.assertEqual(self.client.post(f"/api/runs/{run['id']}/confirm").status_code, 409)
        self.assertEqual(self.propose(p).status_code, 409)

    def test_edit_invalidates_pending_run_and_approval(self):
        p = self.approve_invoice()
        run = self.propose(p).json()
        self.client.patch(f"/api/patterns/{p['id']}/recipe", json={"version": 1, "excluded_senders": ["manager@vendor.example"]})
        self.assertEqual(self.client.post(f"/api/runs/{run['id']}/confirm").status_code, 409)
        self.assertEqual(self.invoice()["status"], "draft")
