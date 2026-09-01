from django import forms
from django.forms import modelformset_factory

from .models import Report, Measurement


class ReportForm(forms.ModelForm):
    class Meta:
        model = Report
        fields = [
            "product", "process", "inspected_on",
            "total_qty", "defect_qty", "defect_reason", "result",
        ]
        widgets = {
            "inspected_on": forms.DateInput(attrs={"type": "date"}),
            "defect_reason": forms.Textarea(attrs={"rows": 3}),
        }
        labels = {
            "defect_qty": "불량 수량 (보드 대수)",
        }
        help_texts = {
            "defect_qty": "불량이 발생한 실제 보드 대수를 입력하세요. 한 보드에서 여러 항목이 불량이어도 1대로 셉니다.",
            "defect_reason": "로트 전체의 원인이나 조치 사항을 적으세요. 항목별 현상은 측정 결과의 비고란에 적습니다.",
        }


MeasurementFormSet = modelformset_factory(
    Measurement,
    fields=["passed", "defect_count", "value", "note"],
    extra=0,
    widgets={
        "passed": forms.Select(choices=[
            (None, "---"),
            (True, "합격"),
            (False, "불합격"),
        ]),
        "defect_count": forms.NumberInput(attrs={"style": "width:70px"}),
        "value": forms.NumberInput(attrs={"style": "width:90px"}),
    },
)