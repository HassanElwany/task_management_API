from rest_framework import generics, permissions
from rest_framework.response import Response

from .models import Task
from .serializers import TaskSerializer


class TaskListCreateView(generics.ListCreateAPIView):
    serializer_class = TaskSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Task.objects.filter(owner=self.request.user)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


class TaskDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = TaskSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Task.objects.filter(owner=self.request.user)

    def perform_update(self, serializer):
        serializer.save(owner=self.request.user)


class TaskMarkCompleteView(generics.UpdateAPIView):
    """Mark one of the caller's pending tasks as completed.

    PUT and PATCH are both accepted. The body is ignored: this URL only
    completes the task, including when the due date has already passed.
    """

    serializer_class = TaskSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Task.objects.filter(owner=self.request.user, status='Pending')

    def update(self, request, *args, **kwargs):
        task = self.get_object()
        task.mark_complete()
        return Response(self.get_serializer(task).data)
