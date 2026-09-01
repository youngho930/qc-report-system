from django.db import models
from django.conf import settings


class Product(models.Model):
    """제품 마스터"""
    name = models.CharField("제품명", max_length=100)
    code = models.CharField("모델 코드", max_length=50, unique=True)

    def __str__(self):
        return self.name


class InspectionItem(models.Model):
    """검사 항목 정의 — 어떤 제품의 어느 공정에서 무엇을 보는지"""

    PROCESS_CHOICES = [
        ("MAINBOARD", "메인보드"),
        ("FINAL", "완제품"),
    ]
    JUDGE_CHOICES = [
        ("PASS_FAIL", "합불 판정"),
        ("NUMERIC", "수치 측정"),
    ]

    product = models.ForeignKey(
        Product, on_delete=models.CASCADE,
        related_name="items", verbose_name="제품"
    )
    process = models.CharField("공정", max_length=20, choices=PROCESS_CHOICES)
    name = models.CharField("항목명", max_length=100)
    judge_type = models.CharField(
        "판정 방식", max_length=20,
        choices=JUDGE_CHOICES, default="PASS_FAIL"
    )
    lower_limit = models.FloatField("규격 하한", null=True, blank=True)
    upper_limit = models.FloatField("규격 상한", null=True, blank=True)
    order = models.IntegerField("표시 순서", default=0)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return f"[{self.get_process_display()}] {self.name}"


class Report(models.Model):
    """검사 보고서 — 상신 단위 문서 한 건"""

    STATUS_CHOICES = [
        ("DRAFT", "작성중"),
        ("SUBMITTED", "검토대기"),
        ("APPROVED", "승인"),
        ("REJECTED", "반려"),
    ]
    RESULT_CHOICES = [
        ("PASS", "합격"),
        ("FAIL", "불합격"),
    ]

    product = models.ForeignKey(
        Product, on_delete=models.PROTECT, verbose_name="제품"
    )
    process = models.CharField(
        "공정", max_length=20, choices=InspectionItem.PROCESS_CHOICES
    )
    inspected_on = models.DateField("검사일")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="reports", verbose_name="검사자"
    )
    total_qty = models.IntegerField("생산 수량")
    defect_qty = models.IntegerField("불량 수량", default=0)
    defect_reason = models.TextField("불량 사유", blank=True)
    result = models.CharField(
        "종합 판정", max_length=10,
        choices=RESULT_CHOICES, default="PASS"
    )
    status = models.CharField(
        "상태", max_length=20,
        choices=STATUS_CHOICES, default="DRAFT"
    )
    created_at = models.DateTimeField("작성 시각", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def defect_rate(self):
        if not self.total_qty:
            return 0
        return round(self.defect_qty / self.total_qty * 100, 2)

    @property
    def item_defect_sum(self):
        """항목별 불량 수량 합계 (중복 포함)"""
        return sum(m.defect_count for m in self.measurements.all())

    @property
    def defect_mismatch(self):
        """총 불량 수량과 항목별 합계가 논리적으로 어긋나는지"""
        if not self.measurements.exists():
            return False
        return self.item_defect_sum < self.defect_qty

    def submit(self, user, comment=""):
        """상신 — 작성중/반려 상태에서만 가능"""
        self.status = "SUBMITTED"
        self.save(update_fields=["status"])
        ApprovalLog.objects.create(
            report=self, user=user, action="SUBMIT", comment=comment
        )

    def approve(self, user, comment=""):
        """승인"""
        self.status = "APPROVED"
        self.save(update_fields=["status"])
        ApprovalLog.objects.create(
            report=self, user=user, action="APPROVE", comment=comment
        )

    def reject(self, user, comment=""):
        """반려"""
        self.status = "REJECTED"
        self.save(update_fields=["status"])
        ApprovalLog.objects.create(
            report=self, user=user, action="REJECT", comment=comment
        )

    def can_submit(self, user):
        return self.status in ("DRAFT", "REJECTED") and self.author == user

    def can_approve(self, user):
        return (
            self.status == "SUBMITTED"
            and user.groups.filter(name="품질책임자").exists()
        )

    def __str__(self):
        return f"{self.inspected_on} {self.product} ({self.get_process_display()})"


class Measurement(models.Model):
    """보고서에 딸린 항목별 검사 결과"""

    report = models.ForeignKey(
        Report, on_delete=models.CASCADE,
        related_name="measurements", verbose_name="보고서"
    )
    item = models.ForeignKey(
        InspectionItem, on_delete=models.PROTECT, verbose_name="검사 항목"
    )
    passed = models.BooleanField("합격 여부", null=True, blank=True)
    defect_count = models.IntegerField("불량 수량", default=0)
    value = models.FloatField("측정값", null=True, blank=True)
    note = models.CharField("비고", max_length=200, blank=True)

    def __str__(self):
        return f"{self.item.name}"


class ApprovalLog(models.Model):
    """결재 이력 — 누가 언제 무엇을 했는지 전부 쌓임"""

    ACTION_CHOICES = [
        ("SUBMIT", "상신"),
        ("APPROVE", "승인"),
        ("REJECT", "반려"),
    ]

    report = models.ForeignKey(
        Report, on_delete=models.CASCADE,
        related_name="logs", verbose_name="보고서"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, verbose_name="처리자"
    )
    action = models.CharField("행위", max_length=20, choices=ACTION_CHOICES)
    comment = models.TextField("코멘트", blank=True)
    created_at = models.DateTimeField("처리 시각", auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.get_action_display()} - {self.user}"