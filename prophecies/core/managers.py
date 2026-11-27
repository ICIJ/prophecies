from actstream.managers import ActionManager, stream
from django.apps import apps
from django.contrib.contenttypes.models import ContentType
from django.db.models import CharField, Q
from django.db.models.functions import Cast

SCOPED_MODEL_NAMES = ["Task", "TaskRecord", "TaskRecordReview", "ActionAggregate", "Tip"]


class ExtendedActionManager(ActionManager):

    def filter_actor_params(self, actor):
        content_type = ContentType.objects.get_for_model(actor)
        id = actor.id
        return dict(actor_content_type=content_type, actor_object_id=id)

    def filter_target_params(self, target):
        content_type = ContentType.objects.get_for_model(target)
        id = target.id
        return dict(target_content_type=content_type, target_object_id=id)

    def filter_action_object_params(self, action_object):
        content_type = ContentType.objects.get_for_model(action_object)
        id = action_object.id
        return dict(action_object_content_type=content_type, action_object_object_id=id)

    def user_scope(self, user):
        query = Q()
        for model_name in SCOPED_MODEL_NAMES:
            model = apps.get_model("core", model_name)
            queryset = model.objects.user_scope(user)
            content_type = ContentType.objects.get_for_model(model)
            object_ids = queryset.annotate(object_id=Cast("id", CharField())).values("object_id")
            query |= Q(target_content_type=content_type, target_object_id__in=object_ids)
            query |= Q(action_object_content_type=content_type, action_object_object_id__in=object_ids)
        user_content_type = ContentType.objects.get_for_model(user)
        user_level = Q(target_content_type__isnull=True) | Q(target_content_type=user_content_type)
        involved = Q(**self.filter_actor_params(user)) | Q(**self.filter_target_params(user))
        without_object = Q(action_object_content_type__isnull=True)
        query |= user_level & involved & without_object
        return self.filter(query)

    @stream
    def filter_actor(self, actor):
        return self.filter(**self.filter_actor_params(actor))

    @stream
    def filter_target(self, target):
        return self.filter(**self.filter_target_params(target))

    @stream
    def filter_action_object(self, action_object):
        return self.filter(**self.filter_action_object_params(action_object))
