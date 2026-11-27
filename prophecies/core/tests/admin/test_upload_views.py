import io
import zipfile

from django.contrib.auth.models import Permission, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase

from prophecies.core.models import (
    AlternativeValue,
    ChoiceGroup,
    Project,
    Task,
    TaskRecord,
    TaskRecordMedia,
    TaskRecordReview,
)

TASK_RECORD_UPLOAD = "/admin/core/taskrecord/upload/"
TASK_RECORD_ASSIGN = "/admin/core/taskrecord/assign/"
TASK_RECORD_CHANGELIST = "/admin/core/taskrecord/"
ASSIGN_TEMPLATE = "admin/task_record_assign_form.html"
OVERWRITE_DENIED = "You do not have permission to replace existing medias."
MEDIA_UPLOAD = "/admin/core/taskrecordmedia/upload/"
MEDIA_CHANGELIST = "/admin/core/taskrecordmedia/"
ALTERNATIVE_VALUE_UPLOAD = "/admin/core/alternativevalue/upload/"
SVG = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(document.domain)</script></svg>'


class AdminUploadViewsTests(TestCase):
    def setUp(self):
        self.choice_group = ChoiceGroup.objects.create(name="Is it correct?")
        self.admin = User.objects.create_superuser("admin", "admin@example.org", "admin-pass")
        self.checker = User.objects.create_user("checker", "checker@example.org", "checker-pass")
        self.staff = User.objects.create_user("staff", "staff@example.org", "staff-pass", is_staff=True)
        self.project = Project.objects.create(name="Secret Project", creator=self.admin)
        self.task = Task.objects.create(name="Secret Task", project=self.project, creator=self.admin)
        self.task.checkers.add(self.checker)
        self.record = TaskRecord.objects.create(task=self.task, uid="b1", original_value="original")

    def login(self, user, *codenames):
        permissions = Permission.objects.filter(content_type__app_label="core", codename__in=codenames)
        user.user_permissions.add(*permissions)
        client = Client()
        client.force_login(user)
        return client

    def csv_upload(self):
        csv = b"uid,original_value\nb1,TAMPERED\nnew1,INJECTED\n"
        csv_file = SimpleUploadedFile("records.csv", csv, content_type="text/csv")
        return {"task": self.task.id, "csv_file": csv_file}

    def zip_upload(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("b1.svg", SVG)
        zip_file = SimpleUploadedFile("medias.zip", buffer.getvalue(), content_type="application/zip")
        return {"task": self.task.id, "zip_file": zip_file, "unique": "on", "media_types": ["IMAGE"]}

    def alternative_value_upload(self):
        csv_file = SimpleUploadedFile("values.csv", b"name,value\nInjected,injected\n")
        return {"choice_group": self.choice_group.id, "csv_file": csv_file}

    def assert_redirects_to_login(self, response):
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response["Location"])

    def test_anonymous_get_task_record_upload_redirects_to_login(self):
        response = Client().get(TASK_RECORD_UPLOAD)
        self.assert_redirects_to_login(response)
        self.assertNotIn("Secret Task", response.content.decode())

    def test_anonymous_task_record_upload_changes_nothing(self):
        response = Client().post(TASK_RECORD_UPLOAD, self.csv_upload())
        self.assert_redirects_to_login(response)
        self.record.refresh_from_db()
        self.assertEqual(self.record.original_value, "original")
        self.assertFalse(TaskRecord.objects.filter(uid="new1").exists())

    def test_anonymous_assign_creates_no_review(self):
        response = Client().post(TASK_RECORD_ASSIGN, {"task_records": [self.record.id], "checker": self.checker.id})
        self.assert_redirects_to_login(response)
        self.assertFalse(TaskRecordReview.objects.exists())

    def test_anonymous_invalid_assign_does_not_list_usernames(self):
        response = Client().post(TASK_RECORD_ASSIGN, {})
        self.assert_redirects_to_login(response)
        self.assertNotIn(">admin<", response.content.decode())

    def test_anonymous_media_upload_stores_nothing(self):
        response = Client().post(MEDIA_UPLOAD, self.zip_upload())
        self.assert_redirects_to_login(response)
        self.assertFalse(TaskRecordMedia.objects.exists())

    def test_anonymous_get_alternative_value_upload_redirects_to_login(self):
        response = Client().get(ALTERNATIVE_VALUE_UPLOAD)
        self.assert_redirects_to_login(response)
        self.assertNotIn("Is it correct?", response.content.decode())

    def test_anonymous_alternative_value_upload_creates_nothing(self):
        response = Client().post(ALTERNATIVE_VALUE_UPLOAD, self.alternative_value_upload())
        self.assert_redirects_to_login(response)
        self.assertFalse(AlternativeValue.objects.exists())

    def test_staff_without_permission_is_denied_task_record_upload(self):
        client = self.login(self.staff)
        self.assertEqual(client.get(TASK_RECORD_UPLOAD).status_code, 403)
        self.assertEqual(client.post(TASK_RECORD_UPLOAD, self.csv_upload()).status_code, 403)
        self.record.refresh_from_db()
        self.assertEqual(self.record.original_value, "original")

    def test_staff_with_add_only_is_denied_task_record_upload(self):
        client = self.login(self.staff, "add_taskrecord")
        self.assertEqual(client.get(TASK_RECORD_UPLOAD).status_code, 403)

    def test_staff_without_permission_is_denied_assign(self):
        client = self.login(self.staff, "view_taskrecord")
        response = client.post(TASK_RECORD_ASSIGN, {"task_records": [self.record.id], "checker": self.checker.id})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(TaskRecordReview.objects.exists())

    def test_staff_without_permission_is_denied_media_upload(self):
        client = self.login(self.staff)
        self.assertEqual(client.get(MEDIA_UPLOAD).status_code, 403)
        self.assertEqual(client.post(MEDIA_UPLOAD, self.zip_upload()).status_code, 403)
        self.assertFalse(TaskRecordMedia.objects.exists())

    def test_staff_without_permission_is_denied_alternative_value_upload(self):
        client = self.login(self.staff)
        self.assertEqual(client.get(ALTERNATIVE_VALUE_UPLOAD).status_code, 403)
        self.assertEqual(client.post(ALTERNATIVE_VALUE_UPLOAD, self.alternative_value_upload()).status_code, 403)
        self.assertFalse(AlternativeValue.objects.exists())

    def test_staff_with_permissions_uploads_task_records(self):
        client = self.login(self.staff, "add_taskrecord", "change_taskrecord")
        self.assertEqual(client.get(TASK_RECORD_UPLOAD).status_code, 200)
        self.assertEqual(client.post(TASK_RECORD_UPLOAD, self.csv_upload()).status_code, 302)
        self.record.refresh_from_db()
        self.assertEqual(self.record.original_value, "TAMPERED")

    def test_staff_with_permission_assigns_task_records(self):
        client = self.login(self.staff, "change_taskrecord")
        response = client.post(TASK_RECORD_ASSIGN, {"task_records": [self.record.id], "checker": self.checker.id})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(TaskRecordReview.objects.filter(task_record=self.record, checker=self.checker).exists())

    def test_staff_with_add_only_cannot_overwrite_medias(self):
        client = self.login(self.staff, "add_taskrecordmedia")
        response = client.post(MEDIA_UPLOAD, self.zip_upload())
        form = response.context["form"]
        self.assertFormError(form, "unique", OVERWRITE_DENIED)
        self.assertFalse(TaskRecordMedia.objects.exists())

    def test_media_upload_form_does_not_tick_unique_without_change_permission(self):
        client = self.login(self.staff, "add_taskrecordmedia")
        response = client.get(MEDIA_UPLOAD)
        form = response.context["form"]
        self.assertFalse(form.initial["unique"])

    def test_media_upload_form_ticks_unique_with_change_permission(self):
        client = self.login(self.staff, "add_taskrecordmedia", "change_taskrecordmedia")
        response = client.get(MEDIA_UPLOAD)
        form = response.context["form"]
        self.assertTrue(form.initial["unique"])

    def test_staff_without_change_permission_cannot_run_assign_action(self):
        client = self.login(self.staff, "view_taskrecord")
        data = {"action": "assign_action", "_selected_action": [self.record.id]}
        response = client.post(TASK_RECORD_CHANGELIST, data)
        self.assertTemplateNotUsed(response, ASSIGN_TEMPLATE)

    def test_staff_with_change_permission_runs_assign_action(self):
        client = self.login(self.staff, "view_taskrecord", "change_taskrecord")
        data = {"action": "assign_action", "_selected_action": [self.record.id]}
        response = client.post(TASK_RECORD_CHANGELIST, data)
        self.assertTemplateUsed(response, ASSIGN_TEMPLATE)

    def test_staff_with_permission_uploads_medias(self):
        client = self.login(self.staff, "add_taskrecordmedia")
        self.assertEqual(client.get(MEDIA_UPLOAD).status_code, 200)

    def test_staff_with_permission_uploads_alternative_values(self):
        client = self.login(self.staff, "add_alternativevalue")
        self.assertEqual(client.get(ALTERNATIVE_VALUE_UPLOAD).status_code, 200)
        self.assertEqual(client.post(ALTERNATIVE_VALUE_UPLOAD, self.alternative_value_upload()).status_code, 302)
        self.assertTrue(AlternativeValue.objects.filter(name="Injected").exists())

    def test_staff_without_permission_is_denied_media_changelist(self):
        client = self.login(self.staff)
        self.assertEqual(client.get(MEDIA_CHANGELIST).status_code, 403)

    def test_staff_with_view_permission_sees_media_changelist(self):
        client = self.login(self.staff, "view_taskrecordmedia")
        self.assertEqual(client.get(MEDIA_CHANGELIST).status_code, 200)
