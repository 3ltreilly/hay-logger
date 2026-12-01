from django.contrib import admin

from log_app.models import AllLogged, BaleCount, Log

# Register your models here.
admin.site.register(AllLogged)
admin.site.register(Log)
admin.site.register(BaleCount)
