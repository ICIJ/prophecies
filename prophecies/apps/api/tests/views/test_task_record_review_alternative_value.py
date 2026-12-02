import json

from django.contrib.auth.models import User
from django.test import Client, TestCase

from prophecies.core.models import ChoiceGroup, Project, Task, TaskRecord, TaskRecordReview

JSONAPI = "application/vnd.api+json"


class TestTaskRecordReviewAlternativeValue(TestCase):
    def setUp(self):
        self.choice_group = ChoiceGroup.objects.create(name="Is it correct?")
        self.checker = User.objects.create_user("checker", "checker@example.org", "checker-pass")
        self.project = Project.objects.create(name="Addresses", creator=self.checker)
        self.task = Task.objects.create(name="Addresses", project=self.project, choice_group=self.choice_group)
        self.task.checkers.add(self.checker)
        self.record = TaskRecord.objects.create(task=self.task, uid="b1", original_value="Paris")
        self.review = TaskRecordReview.objects.create(task_record=self.record, checker=self.checker)
        self.client = Client()
        self.client.force_login(self.checker)

    def put_alternative_value(self, value):
        attributes = {"alternativeValue": value}
        data = {"type": "TaskRecordReview", "id": str(self.review.id), "attributes": attributes}
        payload = json.dumps({"data": data})
        url = f"/api/v1/task-record-reviews/{self.review.id}/"
        return self.client.put(url, payload, content_type=JSONAPI)

    def test_it_accepts_a_short_alternative_value(self):
        response = self.put_alternative_value("Paris, France")
        self.assertEqual(response.status_code, 200)

    def test_it_refuses_a_very_long_alternative_value(self):
        value = "<svg onload=alert(1)>" + "A" * 5000
        response = self.put_alternative_value(value)
        self.assertEqual(response.status_code, 400)
        self.review.refresh_from_db()
        self.assertIsNone(self.review.alternative_value)

    def test_it_refuses_a_very_long_alternative_value_in_bulk(self):
        review_id = str(self.review.id)
        operations = [{"id": review_id, "method": "update", "payload": "1"}]
        attributes = {"alternativeValue": "A" * 1001}
        value = {"data": {"type": "TaskRecordReview", "attributes": attributes}}
        payloads = [{"id": "1", "value": value}]
        data = {"type": "Operation", "attributes": {"operations": operations, "payloads": payloads}}
        payload = json.dumps({"data": data})
        content_type = "application/vnd.api+json; ext=bulk"
        response = self.client.post("/api/v1/operations/", payload, content_type=content_type)
        self.assertEqual(response.status_code, 400)
        self.review.refresh_from_db()
        self.assertIsNone(self.review.alternative_value)
