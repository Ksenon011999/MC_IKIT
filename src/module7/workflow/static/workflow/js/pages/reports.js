import { api, queryString } from "../api.js";
import {
    el,
    formField,
    formatDateOnly,
    formatDateTime,
    pageHead,
    problemAlert,
    renderLoading,
    replace,
    roleLabel,
    setButtonLoading,
    spinner,
    STATUS_LABELS,
    STATUS_ORDER,
    toast,
    userLabel,
} from "../ui.js";

function isoDate(date) {
    const pad = (value) => String(value).padStart(2, "0");
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function defaultPeriod() {
    const today = new Date();
    const first = new Date(today.getFullYear(), today.getMonth(), 1);
    return { date_from: isoDate(first), date_to: isoDate(today) };
}

function statCard(label, value) {
    return el(
        "div",
        { class: "stat-card" },
        el("span", {}, label),
        el("strong", {}, String(value ?? 0))
    );
}

function summaryTable(headers, rows) {
    return el(
        "div",
        { class: "table-wrap" },
        el(
            "table",
            {},
            el(
                "thead",
                {},
                el("tr", {}, headers.map((header) => el("th", { scope: "col" }, header)))
            ),
            el(
                "tbody",
                {},
                rows.map((row) =>
                    el(
                        "tr",
                        {},
                        row.map((cell, index) =>
                            index === 0
                                ? el("th", { scope: "row" }, cell)
                                : el("td", {}, cell)
                        )
                    )
                )
            )
        )
    );
}

function renderReport(report, reportParams, signal) {
    const totals = report.totals;
    const statusColumns = STATUS_ORDER.map((status) => STATUS_LABELS[status]);

    const eventRows = report.by_event.map((row) => [
        row.event.title,
        row.total,
        ...STATUS_ORDER.map((status) => row[status] ?? 0),
    ]);
    const assigneeRows = report.by_assignee.map((row) => [
        `${userLabel(row.assignee)} · ${roleLabel(row.assignee.role)}`,
        row.total,
        row.approved,
    ]);

    const exportError = el("div", { hidden: true });
    const exportButton = el(
        "button",
        { type: "button", class: "btn btn--secondary" },
        "Скачать CSV"
    );
    exportButton.addEventListener("click", async () => {
        exportError.hidden = true;
        setButtonLoading(exportButton, true, "Формируем CSV…");
        try {
            const { blob, filename } = await api.download(
                `/reports/applications/export/${queryString(reportParams)}`,
                { signal }
            );
            const url = URL.createObjectURL(blob);
            const link = el("a", { href: url, download: filename, style: { display: "none" } });
            document.body.append(link);
            link.click();
            link.remove();
            window.setTimeout(() => URL.revokeObjectURL(url), 1500);
            toast(`Файл ${filename} скачан`, "success");
        } catch (error) {
            if (error?.name === "AbortError") return;
            replace(exportError, problemAlert(error, "Не удалось скачать CSV"));
            exportError.hidden = false;
        } finally {
            setButtonLoading(exportButton, false);
        }
    });

    const filtersSummary = [];
    if (report.filters.event) filtersSummary.push(`мероприятие №${report.filters.event}`);
    if (report.filters.status) {
        filtersSummary.push(`статус «${STATUS_LABELS[report.filters.status]}»`);
    }

    const root = el(
        "div",
        { class: "stack" },
        el(
            "div",
            { class: "stack" },
            el(
                "div",
                { class: "cluster", style: { justifyContent: "space-between" } },
                el(
                    "div",
                    {},
                    el("h2", { style: { margin: "0 0 0.2rem" } }, "Сводка за период"),
                    el(
                        "div",
                        { class: "muted small" },
                        `${formatDateOnly(report.period.date_from)} — ${formatDateOnly(
                            report.period.date_to
                        )}${filtersSummary.length ? ` · ${filtersSummary.join(", ")}` : ""}`
                    )
                ),
                exportButton
            ),
            exportError,
            el(
                "div",
                { class: "stat-grid" },
                statCard("Всего заявок", totals.total),
                statCard("На согласовании", totals.pending),
                statCard("Одобрено", totals.approved),
                statCard("Отклонено", totals.rejected),
                statCard("Отозвано", totals.cancelled)
            ),
            el(
                "div",
                { class: "card" },
                el("h2", {}, "По мероприятиям"),
                eventRows.length
                    ? summaryTable(
                          ["Мероприятие", "Всего", ...statusColumns],
                          eventRows
                      )
                    : el("p", { class: "muted", style: { marginBottom: "0" } }, "Заявок за выбранный период нет.")
            ),
            el(
                "div",
                { class: "card" },
                el("h2", {}, "По исполнителям"),
                assigneeRows.length
                    ? summaryTable(["Исполнитель", "Назначено", "Одобрено"], assigneeRows)
                    : el("p", { class: "muted", style: { marginBottom: "0" } }, "Назначений за выбранный период нет.")
            ),
            el(
                "p",
                { class: "muted small", style: { margin: "0" } },
                `Отчёт сформирован: ${formatDateTime(report.generated_at)}`
            )
        )
    );
    return root;
}

async function loadEventsDatalist(user, signal) {
    const events = [];
    const params = { ordering: "-date", page_size: 100 };
    if (!user.is_super) params.organizer = user.id;
    let path = `/events/${queryString(params)}`;
    while (path) {
        const data = await api.get(path, { signal });
        events.push(...(data.results || []));
        if (!data.next) break;
        const nextUrl = new URL(data.next, window.location.origin);
        path = `${nextUrl.pathname.replace(/^\/api\/v1/, "")}${nextUrl.search}`;
    }
    return events;
}

export async function render(container, ctx) {
    const defaults = defaultPeriod();
    const current = {
        date_from: ctx.query.date_from || defaults.date_from,
        date_to: ctx.query.date_to || defaults.date_to,
        event: ctx.query.event || "",
        status: ctx.query.status || "",
    };

    const dateFromInput = el("input", {
        type: "date",
        id: "report-date-from",
        name: "date_from",
        value: current.date_from,
        required: true,
        "aria-describedby": "report-date-from-error",
    });
    const dateToInput = el("input", {
        type: "date",
        id: "report-date-to",
        name: "date_to",
        value: current.date_to,
        required: true,
        "aria-describedby": "report-date-to-error",
    });
    const eventInput = el("input", {
        type: "number",
        id: "report-event",
        name: "event",
        min: "1",
        step: "1",
        value: current.event,
        placeholder: "Все мероприятия",
        list: "report-events-list",
        "aria-describedby": "report-event-hint report-event-error",
    });
    const eventsDatalist = el("datalist", { id: "report-events-list" });
    const statusSelect = el(
        "select",
        { id: "report-status", name: "status", "aria-describedby": "report-status-error" },
        el("option", { value: "" }, "Все статусы"),
        ...STATUS_ORDER.map((status) =>
            el("option", { value: status }, STATUS_LABELS[status])
        )
    );
    statusSelect.value = current.status;

    const dateFromError = el("div", { class: "field-error", id: "report-date-from-error", hidden: true });
    const dateToError = el("div", { class: "field-error", id: "report-date-to-error", hidden: true });
    const eventError = el("div", { class: "field-error", id: "report-event-error", hidden: true });
    const statusError = el("div", { class: "field-error", id: "report-status-error", hidden: true });
    const formError = el("div", { hidden: true });
    const submitButton = el(
        "button",
        { type: "submit", class: "btn btn--primary" },
        "Сформировать отчёт"
    );

    const form = el(
        "form",
        { class: "card filters", novalidate: true },
        el("h2", { style: { marginBottom: "0.85rem" } }, "Параметры отчёта"),
        formError,
        el(
            "div",
            { class: "form-row" },
            formField({
                id: "report-date-from",
                label: "Период с",
                control: dateFromInput,
                required: true,
            }),
            formField({
                id: "report-date-to",
                label: "Период по",
                control: dateToInput,
                required: true,
            }),
            formField({
                id: "report-event",
                label: "Мероприятие",
                control: eventInput,
                hint: "ID мероприятия или выберите из подсказок. Пусто — все доступные.",
            }),
            formField({
                id: "report-status",
                label: "Статус заявки",
                control: statusSelect,
            })
        ),
        eventsDatalist,
        dateFromError,
        dateToError,
        eventError,
        statusError,
        el(
            "div",
            { class: "toolbar", style: { marginTop: "1rem" } },
            submitButton,
            el("span", { class: "muted small" }, "Период применяется к дате создания заявки.")
        )
    );

    function clearErrors() {
        formError.hidden = true;
        for (const [node, control] of [
            [dateFromError, dateFromInput],
            [dateToError, dateToInput],
            [eventError, eventInput],
            [statusError, statusSelect],
        ]) {
            node.textContent = "";
            node.hidden = true;
            control.removeAttribute("aria-invalid");
        }
    }

    function showFieldError(node, control, message) {
        node.textContent = message;
        node.hidden = false;
        control.setAttribute("aria-invalid", "true");
    }

    form.addEventListener("submit", (event) => {
        event.preventDefault();
        clearErrors();
        const from = dateFromInput.value;
        const to = dateToInput.value;
        const eventValue = eventInput.value.trim();
        let firstInvalid = null;
        if (!from) {
            showFieldError(dateFromError, dateFromInput, "Укажите дату начала периода.");
            firstInvalid = firstInvalid || dateFromInput;
        }
        if (!to) {
            showFieldError(dateToError, dateToInput, "Укажите дату окончания периода.");
            firstInvalid = firstInvalid || dateToInput;
        }
        if (from && to && from > to) {
            showFieldError(dateToError, dateToInput, "Дата окончания не может быть раньше даты начала.");
            firstInvalid = firstInvalid || dateToInput;
        }
        if (eventValue && (!/^\d+$/.test(eventValue) || Number(eventValue) < 1)) {
            showFieldError(eventError, eventInput, "Укажите целое положительное число.");
            firstInvalid = firstInvalid || eventInput;
        }
        if (firstInvalid) {
            firstInvalid.focus();
            return;
        }
        ctx.navigate(
            `/workflow/reports${queryString({
                date_from: from,
                date_to: to,
                event: eventValue,
                status: statusSelect.value,
            })}`
        );
    });

    const reportContainer = el("div");
    replace(
        container,
        pageHead({
            title: "Отчёты по заявкам",
            description:
                "Сводка по заявкам на участие за выбранный период: статусы, мероприятия и назначенные исполнители. Доступно организаторам и суперпользователям.",
        }),
        form,
        reportContainer
    );
    renderLoading(reportContainer, "Формируем отчёт…");

    const reportParams = {
        date_from: current.date_from,
        date_to: current.date_to,
        event: current.event,
        status: current.status,
    };

    loadEventsDatalist(ctx.user, ctx.signal)
        .then((events) => {
            if (ctx.signal.aborted) return;
            replace(
                eventsDatalist,
                events.map((event) =>
                    el("option", { value: event.id, label: event.title })
                )
            );
        })
        .catch(() => {
            const hint = document.getElementById("report-event-hint");
            if (hint) {
                hint.textContent = "Список мероприятий не загрузился — можно указать ID вручную.";
            }
        });

    try {
        const report = await api.get(
            `/reports/applications/${queryString(reportParams)}`,
            { signal: ctx.signal }
        );
        if (ctx.signal.aborted) return;
        replace(reportContainer, renderReport(report, reportParams, ctx.signal));
    } catch (error) {
        if (error?.name === "AbortError") return;
        replace(
            reportContainer,
            problemAlert(error, "Не удалось сформировать отчёт"),
            el(
                "button",
                {
                    type: "button",
                    class: "btn btn--primary",
                    style: { marginTop: "0.8rem" },
                    onclick: () =>
                        ctx.navigate(window.location.pathname + window.location.search, {
                            replace: true,
                        }),
                },
                "Повторить"
            )
        );
    }
}
