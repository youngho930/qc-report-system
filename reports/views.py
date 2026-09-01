from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .forms import ReportForm, MeasurementFormSet, ReportSearchForm
from .models import Report, InspectionItem, Measurement


@login_required
def report_list(request):
    reports = Report.objects.select_related("product", "author")

    scope = request.GET.get("scope", "all")
    is_manager = request.user.groups.filter(name="품질책임자").exists()

    if scope == "mine":
        reports = reports.filter(author=request.user)
    elif scope == "todo" and is_manager:
        reports = reports.filter(status="SUBMITTED")

    # 검색 조건 적용
    form = ReportSearchForm(request.GET or None)
    if form.is_valid():
        cd = form.cleaned_data
        if cd.get("product"):
            reports = reports.filter(product=cd["product"])
        if cd.get("process"):
            reports = reports.filter(process=cd["process"])
        if cd.get("status"):
            reports = reports.filter(status=cd["status"])
        if cd.get("date_from"):
            reports = reports.filter(inspected_on__gte=cd["date_from"])
        if cd.get("date_to"):
            reports = reports.filter(inspected_on__lte=cd["date_to"])

    # 정렬
    sort = request.GET.get("sort", "")
    if sort == "defect_desc":
        reports = sorted(reports, key=lambda r: r.defect_rate, reverse=True)
    elif sort == "defect_asc":
        reports = sorted(reports, key=lambda r: r.defect_rate)

    result_list = list(reports)

    # 요약 통계
    stats = None
    if result_list:
        total = sum(r.total_qty for r in result_list)
        defect = sum(r.defect_qty for r in result_list)
        stats = {
            "count": len(result_list),
            "total_qty": total,
            "defect_qty": defect,
            "rate": round(defect / total * 100, 2) if total else 0,
        }

    todo_count = 0
    if is_manager:
        todo_count = Report.objects.filter(status="SUBMITTED").count()

    # 정렬 링크 — 기존 검색 조건을 유지한 채 sort 값만 교체
    params = request.GET.copy()
    params["sort"] = "defect_asc" if sort == "defect_desc" else "defect_desc"
    sort_url = "?" + params.urlencode()

    # 탭 링크 — 검색 조건 유지
    tab_params = request.GET.copy()
    tab_urls = {}
    for s in ("all", "mine", "todo"):
        tab_params["scope"] = s
        tab_urls[s] = "?" + tab_params.urlencode()

    return render(request, "reports/report_list.html", {
        "reports": result_list,
        "form": form,
        "scope": scope,
        "sort": sort,
        "sort_url": sort_url,
        "tab_urls": tab_urls,
        "stats": stats,
        "is_manager": is_manager,
        "todo_count": todo_count,
    })


@login_required
def report_detail(request, pk):
    report = get_object_or_404(
        Report.objects.select_related("product", "author"), pk=pk
    )
    return render(request, "reports/report_detail.html", {
        "report": report,
        "can_submit": report.can_submit(request.user),
        "can_approve": report.can_approve(request.user),
    })


@login_required
def report_create(request):
    if request.method == "POST":
        form = ReportForm(request.POST)
        if form.is_valid():
            report = form.save(commit=False)
            report.author = request.user      # 작성자는 서버가 지정
            report.save()
            messages.success(request, "보고서를 저장했습니다.")
            return redirect("reports:detail", pk=report.pk)
    else:
        form = ReportForm()
    return render(request, "reports/report_form.html", {"form": form})


@login_required
def report_update(request, pk):
    report = get_object_or_404(Report, pk=pk)

    # 작성자 본인만, 작성중/반려 상태에서만 수정 가능
    if report.author != request.user or report.status not in ("DRAFT", "REJECTED"):
        messages.error(request, "수정할 수 없는 보고서입니다.")
        return redirect("reports:detail", pk=pk)

    if request.method == "POST":
        form = ReportForm(request.POST, instance=report)
        if form.is_valid():
            form.save()
            messages.success(request, "수정했습니다.")
            return redirect("reports:detail", pk=pk)
    else:
        form = ReportForm(instance=report)
    return render(request, "reports/report_form.html", {"form": form, "report": report})


@login_required
def report_measure(request, pk):
    """측정 결과 입력 — 제품·공정에 맞는 항목만 자동 생성"""
    report = get_object_or_404(Report, pk=pk)

    if report.author != request.user or report.status not in ("DRAFT", "REJECTED"):
        messages.error(request, "입력할 수 없는 보고서입니다.")
        return redirect("reports:detail", pk=pk)

    # 해당 제품·공정의 검사 항목 중 아직 행이 없는 것을 미리 만들어 둔다
    items = InspectionItem.objects.filter(
        product=report.product, process=report.process
    )
    for item in items:
        Measurement.objects.get_or_create(report=report, item=item)

    queryset = Measurement.objects.filter(report=report).select_related("item")

    if request.method == "POST":
        formset = MeasurementFormSet(request.POST, queryset=queryset)
        if formset.is_valid():
            formset.save()
            messages.success(request, "측정 결과를 저장했습니다.")
            return redirect("reports:detail", pk=pk)
    else:
        formset = MeasurementFormSet(queryset=queryset)

    return render(request, "reports/report_measure.html", {
        "report": report,
        "formset": formset,
    })


@login_required
def report_action(request, pk):
    """상신 / 승인 / 반려 처리"""
    if request.method != "POST":
        return redirect("reports:detail", pk=pk)

    report = get_object_or_404(Report, pk=pk)
    action = request.POST.get("action")
    comment = request.POST.get("comment", "").strip()

    if action == "submit" and report.can_submit(request.user):
        report.submit(request.user, comment)
        messages.success(request, "상신했습니다.")

    elif action == "approve" and report.can_approve(request.user):
        report.approve(request.user, comment)
        messages.success(request, "승인했습니다.")

    elif action == "reject" and report.can_approve(request.user):
        if not comment:
            messages.error(request, "반려 사유를 입력해 주세요.")
            return redirect("reports:detail", pk=pk)
        report.reject(request.user, comment)
        messages.success(request, "반려했습니다.")

    else:
        messages.error(request, "권한이 없거나 처리할 수 없는 상태입니다.")

    return redirect("reports:detail", pk=pk)


@login_required
def report_pdf(request, pk):
    """승인된 보고서 인쇄용 화면"""
    report = get_object_or_404(
        Report.objects.select_related("product", "author"), pk=pk
    )

    if report.status != "APPROVED":
        messages.error(request, "승인된 보고서만 출력할 수 있습니다.")
        return redirect("reports:detail", pk=pk)

    approval = report.logs.filter(action="APPROVE").last()

    return render(request, "reports/report_pdf.html", {
        "report": report,
        "approval": approval,
    })