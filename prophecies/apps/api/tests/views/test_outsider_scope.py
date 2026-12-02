import json

from django.contrib.auth.models import User
from django.test import Client, TestCase

from prophecies.core.models import Choice, ChoiceGroup, Project, Task, TaskRecord, TaskRecordReview, Tip

JSONAPI = "application/vnd.api+json"


class TestOutsiderScope(TestCase):
    def setUp(self):
        self.choice_group = ChoiceGroup.objects.create(name="Is it correct?")
        self.yes = Choice.objects.create(name="Yes", value="yes", choice_group=self.choice_group)
        self.admin = User.objects.create_superuser("admin", "admin@example.org", "admin-pass")
        self.staff = User.objects.create_user("staff", "staff@example.org", "staff-pass", is_staff=True)
        self.checker = User.objects.create_user("checker", "checker@example.org", "checker-pass")
        self.outsider = User.objects.create_user("outsider", "outsider@example.org", "outsider-pass")
        self.project = Project.objects.create(name="Secret Project", creator=self.admin)
        self.task = Task.objects.create(
            name="Secret Task",
            project=self.project,
            creator=self.admin,
            choice_group=self.choice_group,
        )
        self.task.checkers.add(self.checker)
        self.record = TaskRecord.objects.create(task=self.task, uid="b1", original_value="original")
        self.review = TaskRecordReview.objects.create(task_record=self.record, checker=self.checker)
        self.write_review()

    def client_for(self, user):
        client = Client()
        client.force_login(user)
        return client

    def write_review(self):
        attributes = {"note": "confidential note", "alternativeValue": "confidential value"}
        choice = {"data": {"type": "Choice", "id": str(self.yes.id)}}
        data = {
            "type": "TaskRecordReview",
            "id": str(self.review.id),
            "attributes": attributes,
            "relationships": {"choice": choice},
        }
        payload = json.dumps({"data": data})
        client = self.client_for(self.checker)
        response = client.put(f"/api/v1/task-record-reviews/{self.review.id}/", payload, content_type=JSONAPI)
        assert response.status_code == 200, response.content

    def actions_data(self, user):
        client = self.client_for(user)
        body = client.get("/api/v1/actions/?page[size]=100").json()
        return [action["attributes"]["data"] for action in body["data"]]

    def user_attributes(self, viewer, username):
        client = self.client_for(viewer)
        body = client.get("/api/v1/users/").json()
        users = {user["attributes"]["username"]: user["attributes"] for user in body["data"]}
        return users[username]

    def test_outsider_does_not_read_notes_through_actions(self):
        data = self.actions_data(self.outsider)
        self.assertNotIn({"note": "confidential note", "task_id": self.task.id}, data)
        self.assertNotIn({"alternative_value": "confidential value", "task_id": self.task.id}, data)

    def test_outsider_does_not_read_records_through_included_actions(self):
        client = self.client_for(self.outsider)
        body = client.get("/api/v1/actions/?page[size]=100").json()
        included_types = {item["type"] for item in body.get("included", [])}
        self.assertNotIn("TaskRecordReview", included_types)
        self.assertNotIn("TaskRecord", included_types)

    def test_checker_reads_the_actions_of_their_task(self):
        data = self.actions_data(self.checker)
        self.assertIn({"note": "confidential note", "task_id": self.task.id}, data)

    def test_outsider_does_not_read_checker_actions(self):
        client = self.client_for(self.outsider)
        body = client.get(f"/api/v1/users/{self.checker.id}/actions/").json()
        verbs = {action["attributes"]["verb"] for action in body["data"]}
        self.assertFalse({"commented", "selected", "reviewed"} & verbs)

    def test_checker_reads_their_own_actions(self):
        client = self.client_for(self.checker)
        body = client.get(f"/api/v1/users/{self.checker.id}/actions/").json()
        verbs = {action["attributes"]["verb"] for action in body["data"]}
        self.assertTrue({"commented", "selected", "reviewed"} <= verbs)

    def test_outsider_does_not_read_emails_roles_or_last_login(self):
        admin = self.user_attributes(self.outsider, "admin")
        self.assertIsNone(admin.get("email"))
        self.assertIsNone(admin.get("isSuperuser"))
        self.assertIsNone(admin.get("lastLogin"))
        self.assertIsNone(admin.get("isStaff"))

    def test_outsider_cannot_filter_users_by_role(self):
        client = self.client_for(self.outsider)
        response = client.get("/api/v1/users/?filter[is_staff]=true")
        self.assertEqual(response.status_code, 400)

    def test_staff_reads_emails_and_roles(self):
        admin = self.user_attributes(self.staff, "admin")
        self.assertEqual(admin["email"], "admin@example.org")
        self.assertTrue(admin["isSuperuser"])

    def test_user_reads_their_own_email(self):
        client = self.client_for(self.outsider)
        body = client.get("/api/v1/users/me/").json()
        self.assertEqual(body["data"]["attributes"]["email"], "outsider@example.org")

    def create_project_tip(self):
        return Tip.objects.create(
            name="Project tip",
            description="project-wide secret",
            project=self.project,
            creator=self.admin,
        )

    def tip_descriptions(self, user):
        client = self.client_for(user)
        tips = client.get("/api/v1/tips/").json()["data"]
        return [tip["attributes"]["description"] for tip in tips]

    def test_outsider_does_not_read_project_tips_through_actions(self):
        tip = self.create_project_tip()
        client = self.client_for(self.outsider)
        body = client.get("/api/v1/actions/?page[size]=100").json()
        targets = [action["relationships"]["target"]["data"] for action in body["data"]]
        self.assertNotIn({"type": "Tip", "id": str(tip.id)}, targets)

    def test_outsider_does_not_list_project_tips(self):
        self.create_project_tip()
        self.assertNotIn("project-wide secret", self.tip_descriptions(self.outsider))

    def test_checker_lists_the_tips_of_their_project(self):
        self.create_project_tip()
        self.assertIn("project-wide secret", self.tip_descriptions(self.checker))

    def test_outsider_does_not_list_projects(self):
        client = self.client_for(self.outsider)
        projects = client.get("/api/v1/projects/").json()["data"]
        self.assertEqual(projects, [])

    def test_outsider_does_not_list_project_tasks(self):
        client = self.client_for(self.outsider)
        response = client.get(f"/api/v1/projects/{self.project.id}/tasks/")
        names = [task["attributes"]["name"] for task in response.json().get("data", [])]
        self.assertNotIn("Secret Task", names)

    def test_checker_lists_their_project_and_tasks(self):
        client = self.client_for(self.checker)
        projects = client.get("/api/v1/projects/").json()["data"]
        self.assertEqual(projects[0]["attributes"]["name"], "Secret Project")
        tasks = client.get(f"/api/v1/projects/{self.project.id}/tasks/").json()["data"]
        self.assertEqual(tasks[0]["attributes"]["name"], "Secret Task")

    def test_schema_requires_authentication(self):
        response = Client().get("/api/schema/")
        self.assertIn(response.status_code, (401, 403))

    def test_schema_is_served_to_logged_in_users(self):
        client = self.client_for(self.outsider)
        response = client.get("/api/schema/")
        self.assertEqual(response.status_code, 200)
