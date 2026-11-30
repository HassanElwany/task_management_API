from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import CustomUser, Task

admin.site.register(CustomUser, UserAdmin)


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ('title', 'owner', 'status', 'priority', 'due_date')
    list_filter = ('status', 'priority')
    search_fields = ('title', 'description')
