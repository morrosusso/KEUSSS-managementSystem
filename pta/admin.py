from django.contrib import admin
from .models import *

for m in (Committee, PTAMember, PTAMeeting, PTAProject, PTATransaction):
    admin.site.register(m)
