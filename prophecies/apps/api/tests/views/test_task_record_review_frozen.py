import json
from unittest import mock

from django.contrib.auth.models import User
from django.test import Client, TestCase

from prophecies.apps.api.views.task_record_review import TaskRecordReviewSerializer
from prophecies.core.models import Choice, ChoiceGroup, Project, Task, TaskRecord, TaskRecordReview

JSONAPI = "application/vnd.api+json"
UNSET = object()


class TestTaskRecordReviewFrozen(TestCase):
    def setUp(self):
        self.choice_group = ChoiceGroup.objects.create(name="Is it correct?")
        self.yes = Choice.objects.create(name="Yes", value="yes", choice_group=self.choice_group)
        self.no = Choice.objects.create(name="No", value="no", choice_group=self.choice_group)
        self.admin = User.objects.create_superuser("admin", "admin@example.org", "admin-pass")
        self.checker = User.objects.create_user("checker", "checker@example.org", "checker-pass")
        self.outsider = User.objects.create_user("outsider", "outsider@example.org", "outsider-pass")
        self.project = Project.objects.create(name="Addresses", creator=self.admin)
        self.task = Task.objects.create(name="Addresses", project=self.project, choice_group=self.choice_group)
        self.task.checkers.add(self.checker)
        self.record = TaskRecord.objects.create(task=self.task, uid="b1", original_value="Paris")
        self.review = TaskRecordReview.objects.create(task_record=self.record, checker=self.checker, choice=self.yes)

    def client_for(self, user):
        client = Client()
        client.force_login(user)
        return client

    def review_data(self, attributes, choice):
        data = {"type": "TaskRecordReview", "attributes": attributes}
        if choice is not UNSET:
            choice_data = None if choice is None else {"type": "Choice", "id": str(choice.id)}
            data["relationships"] = {"choice": {"data": choice_data}}
        return data

    def put_review(self, user, attributes=None, choice=UNSET):
        data = self.review_data(attributes or {}, choice)
        data["id"] = str(self.review.id)
        payload = json.dumps({"data": data})
        client = self.client_for(user)
        url = f"/api/v1/task-record-reviews/{self.review.id}/"
        return client.put(url, payload, content_type=JSONAPI)

    def post_operation(self, user, attributes=None, choice=UNSET):
        value = {"data": self.review_data(attributes or {}, choice)}
        operations = [{"id": str(self.review.id), "method": "update", "payload": "1"}]
        payloads = [{"id": "1", "value": value}]
        attributes = {"operations": operations, "payloads": payloads}
        payload = json.dumps({"data": {"type": "Operation", "attributes": attributes}})
        client = self.client_for(user)
        return client.post("/api/v1/operations/", payload, content_type=JSONAPI)

    def post_batch_operation(self, user, reviews, choice):
        value = {"data": self.review_data({}, choice)}
        operations = [{"id": str(review.id), "method": "update", "payload": "1"} for review in reviews]
        payloads = [{"id": "1", "value": value}]
        attributes = {"operations": operations, "payloads": payloads}
        payload = json.dumps({"data": {"type": "Operation", "attributes": attributes}})
        client = self.client_for(user)
        return client.post("/api/v1/operations/", payload, content_type=JSONAPI)

    def lock_record(self):
        TaskRecord.objects.filter(pk=self.record.pk).update(locked=True, locked_by=self.admin)

    def test_operation_cannot_clear_the_choice_of_a_locked_record(self):
        self.lock_record()
        response = self.post_operation(self.checker, choice=None)
        self.assertEqual(response.status_code, 403)
        self.review.refresh_from_db()
        self.assertEqual(self.review.choice, self.yes)

    def test_operation_cannot_change_the_choice_on_a_closed_task(self):
        self.task.close()
        response = self.post_operation(self.checker, choice=self.no)
        self.assertEqual(response.status_code, 403)
        self.review.refresh_from_db()
        self.assertEqual(self.review.choice, self.yes)

    def test_operation_cannot_change_the_alternative_value_of_a_locked_record(self):
        self.lock_record()
        response = self.post_operation(self.checker, {"alternativeValue": "Lyon"})
        self.assertEqual(response.status_code, 403)
        self.review.refresh_from_db()
        self.assertIsNone(self.review.alternative_value)

    def test_put_cannot_change_the_alternative_value_on_a_closed_task(self):
        self.task.close()
        response = self.put_review(self.checker, {"alternativeValue": "Lyon"})
        self.assertEqual(response.status_code, 403)
        self.review.refresh_from_db()
        self.assertIsNone(self.review.alternative_value)

    def test_put_still_changes_the_note_on_a_closed_task(self):
        self.task.close()
        response = self.put_review(self.checker, {"note": "after close"})
        self.assertEqual(response.status_code, 200)
        self.review.refresh_from_db()
        self.assertEqual(self.review.note, "after close")

    def test_operation_still_changes_the_note_of_a_locked_record(self):
        self.lock_record()
        response = self.post_operation(self.checker, {"note": "while locked"})
        self.assertEqual(response.status_code, 200)
        self.review.refresh_from_db()
        self.assertEqual(self.review.note, "while locked")

    def test_operation_still_changes_the_choice_of_an_open_record(self):
        response = self.post_operation(self.checker, choice=self.no)
        self.assertEqual(response.status_code, 200)
        self.review.refresh_from_db()
        self.assertEqual(self.review.choice, self.no)

    def test_operation_cannot_touch_the_review_of_someone_else(self):
        response = self.post_operation(self.outsider, choice=self.no)
        self.assertEqual(response.status_code, 404)

    def test_operation_with_a_locked_record_does_not_apply_any_change(self):
        other_record = TaskRecord.objects.create(task=self.task, uid="b2", original_value="Nice")
        other_review = TaskRecordReview.objects.create(task_record=other_record, checker=self.checker, choice=self.yes)
        self.lock_record()
        response = self.post_batch_operation(self.checker, [other_review, self.review], self.no)
        self.assertEqual(response.status_code, 403)
        other_review.refresh_from_db()
        self.assertEqual(other_review.choice, self.yes)

    def test_operation_saves_nothing_when_a_record_is_locked_during_the_batch(self):
        other_record = TaskRecord.objects.create(task=self.task, uid="b2", original_value="Nice")
        other_review = TaskRecordReview.objects.create(task_record=other_record, checker=self.checker, choice=self.yes)
        original_save = TaskRecordReviewSerializer.save

        def save_then_lock(serializer):
            saved = original_save(serializer)
            self.lock_record()
            return saved

        with mock.patch.object(TaskRecordReviewSerializer, "save", autospec=True, side_effect=save_then_lock):
            response = self.post_batch_operation(self.checker, [other_review, self.review], self.no)
        self.assertEqual(response.status_code, 403)
        other_review.refresh_from_db()
        self.assertEqual(other_review.choice, self.yes)
