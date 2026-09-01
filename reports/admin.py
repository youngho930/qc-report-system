from django.contrib import admin
from .models import Product, InspectionItem, Report, Measurement, ApprovalLog

admin.site.register(Product)
admin.site.register(InspectionItem)
admin.site.register(Report)
admin.site.register(Measurement)
admin.site.register(ApprovalLog)