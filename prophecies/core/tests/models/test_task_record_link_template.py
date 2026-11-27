from django.conf import settings
from django.contrib.auth.models import User
from django.test import Client, TestCase

from prophecies.core.models import Project, Task, TaskRecord

CREATOR_PASSWORD = "{_state.fields_cache[task].creator.password}"
SETTINGS = "{_state.fields_cache[task].open.__globals__[models].options.settings"
SECRET_KEY = SETTINGS + ".SECRET_KEY}"
DATABASES = SETTINGS + ".DATABASES}"


class TestTaskRecordLinkTemplate(TestCase):
    def setUp(self):
        self.creator = User.objects.create_superuser("creator", "creator@example.org", "creator-pass")
        self.checker = User.objects.create_user("checker", "checker@example.org", "checker-pass")
        self.project = Project.objects.create(name="Addresses", creator=self.creator)
        self.task = Task.objects.create(name="Addresses", project=self.project, creator=self.creator)
        self.task.checkers.add(self.checker)
        self.record = TaskRecord.objects.create(task=self.task, uid="b1", original_value="Paris")

    def link(self, template):
        Task.objects.filter(pk=self.task.pk).update(record_link_template=template)
        record = TaskRecord.objects.select_related("task__creator").get(pk=self.record.pk)
        return record.computed_link()

    def embeddable_link(self, template):
        Task.objects.filter(pk=self.task.pk).update(embeddable_record_link_template=template)
        record = TaskRecord.objects.select_related("task__creator").get(pk=self.record.pk)
        return record.computed_embeddable_link()

    def test_it_keeps_the_documented_fields(self):
        link = self.link("https://example.org/{id}/{uid}/{original_value:u}")
        self.assertEqual(link, f"https://example.org/{self.record.id}/b1/Paris")

    def test_it_keeps_the_other_record_fields(self):
        link = self.link("https://example.org/{task_id}/{status}/{priority}")
        self.assertEqual(link, f"https://example.org/{self.task.id}/UNASSIGNED/1")

    def test_it_reads_a_bracketed_metadata_key_with_a_dot(self):
        TaskRecord.objects.filter(pk=self.record.pk).update(metadata={"file.name": "x.pdf"})
        link = self.link("https://example.org/{metadata[file.name]}")
        self.assertEqual(link, "https://example.org/x.pdf")

    def test_it_does_not_read_the_creator_password(self):
        link = self.link(CREATOR_PASSWORD)
        self.assertNotIn(self.creator.password, link)

    def test_it_does_not_read_the_secret_key(self):
        link = self.link(SECRET_KEY)
        self.assertNotIn(settings.SECRET_KEY, link)

    def test_it_does_not_read_the_database_settings(self):
        link = self.link(DATABASES)
        self.assertNotIn("PASSWORD", link)

    def test_it_does_not_read_dunder_attributes(self):
        link = self.link("{uid.__class__}")
        self.assertNotIn("class", link)

    def test_embeddable_link_does_not_read_the_secret_key(self):
        link = self.embeddable_link(SECRET_KEY)
        self.assertNotIn(settings.SECRET_KEY, link)

    def test_api_does_not_return_the_creator_password(self):
        Task.objects.filter(pk=self.task.pk).update(record_link_template=CREATOR_PASSWORD)
        client = Client()
        client.force_login(self.checker)
        response = client.get(f"/api/v1/task-records/{self.record.id}/")
        body = response.json()
        link = body["data"]["attributes"]["link"]
        self.assertNotIn(self.creator.password, link)
