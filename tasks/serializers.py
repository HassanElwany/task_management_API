from django.utils import timezone
from rest_framework import serializers

from .models import Task


class TaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = Task
        fields = '__all__'
        read_only_fields = ['owner', 'completed_at']

    def validate_title(self, value):
        return value.strip()

    def validate_description(self, value):
        if isinstance(value, str):
            return value.strip()
        return value

    def validate_due_date(self, value):
        if value <= timezone.now():
            raise serializers.ValidationError('The due date must be in the future.')
        return value

    def _sync_completion(self, validated_data, previous_status):
        """Keep completed_at aligned with status transitions.

        The client cannot set completed_at directly. Creating or updating a
        task with status Completed records the current time, and moving a
        completed task back to Pending clears it.
        """
        status = validated_data.get('status', previous_status)
        if status == 'Completed' and previous_status != 'Completed':
            validated_data['completed_at'] = timezone.now()
        elif status == 'Pending' and previous_status == 'Completed':
            validated_data['completed_at'] = None
        return validated_data

    def create(self, validated_data):
        self._sync_completion(validated_data, previous_status=None)
        return super().create(validated_data)

    def update(self, instance, validated_data):
        self._sync_completion(validated_data, previous_status=instance.status)
        return super().update(instance, validated_data)
