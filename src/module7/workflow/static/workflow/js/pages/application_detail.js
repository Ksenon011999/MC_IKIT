import { api } from "../api.js";
import {
    breadcrumbs,
    confirmDialog,
    el,
    formField,
    formatDateTime,
    problemAlert,
    replace,
    setButtonLoading,
    spinner,
    statusBadge,
    toast,
    userLabel,
} from "../ui.js";

const ACTION_LABELS = {
    created: "Заявка создана",
    approved: "Заявка одобрена",
    rejected: "Заявка отклонена",
    cancelled: "Заявка отозвана",
};

async function fetchAssignees(signal) {
    const map = new Map();
    for (const role of ["pro_user", "super_user"]) {
        let path = `/users/?role=${role}&page_size=100`;
        while (path) {
            const data = await api.get(path, { signal });
            for (const user of data.results || []) {
                map.set(user.id, user);
            }
            if (!data.next) break;
            const nextUrl = new URL(data.next, window.location.origin);
            path = `${nextUrl.pathname.replace(/^\/api\/v1/, "")}${nextUrl.search}`;
        }
    }
    return Array.from(map.values()).sort((a, b) =>
        String(a.name).localeCompare(String(b.name), "ru")
    );
}

function renderLoadingState(container, id) {
    replace(
        container,
        breadcrumbs([
            { label: "Заявки", href: "/workflow/applications" },
            { label: `Заявка №${id}` },
        ]),
        el(
            "div",
            { class: "page-loading", role: "status" },
            spinner(),
            el("span", {}, "Загружаем заявку…")
        )
    );
}

function setInlineError(node, message, control) {
    if (message) {
        node.textContent = message;
        node.hidden = false;
        control?.setAttribute("aria-invalid", "true");
    } else {
        node.textContent = "";
        node.hidden = true;
        control?.removeAttribute("aria-invalid");
    }
}

function buildApproveCard(application, assignees, assigneesError, ctx, reload) {
    const selectId = "approve-assignee";
    const commentId = "approve-comment";
    const assigneeError = el("div", { class: "field-error", id: "approve-assignee-error", hidden: true });
    const commentError = el("div", { class: "field-error", id: "approve-comment-error", hidden: true });
    const errorBox = el("div", { hidden: true });

    const candidates = (assignees || []).filter((user) => user.id !== application.applicant.id);
    const select = el(
        "select",
        {
            id: selectId,
            name: "assignee",
            required: true,
            disabled: Boolean(assigneesError),
            "aria-describedby": "approve-assignee-error",
        },
        el("option", { value: "" }, "— Выберите исполнителя —"),
        ...candidates.map((user) =>
            el(
                "option",
                { value: user.id },
                `${userLabel(user)} · ${user.role === "super_user" ? "суперпользователь" : "организатор"}`
            )
        )
    );
    const comment = el("textarea", {
        id: commentId,
        name: "comment",
        rows: "3",
        maxlength: "2000",
        placeholder: "Необязательный комментарий для заявителя и исполнителя",
        "aria-describedby": "approve-comment-error",
    });
    const submit = el(
        "button",
        { type: "submit", class: "btn btn--primary", disabled: Boolean(assigneesError) },
        "Одобрить и назначить"
    );

    const form = el(
        "form",
        { class: "form-grid", novalidate: true },
        errorBox,
        assigneesError
            ? el(
                  "div",
                  { class: "stack" },
                  problemAlert(assigneesError, "Не удалось загрузить список исполнителей"),
                  el(
                      "button",
                      { type: "button", class: "btn btn--secondary btn--sm", onclick: reload },
                      "Повторить"
                  )
              )
            : null,
        formField({
            id: selectId,
            label: "Исполнитель",
            control: select,
            required: true,
            hint: "Активный пользователь с ролью pro_user или super_user, не равный заявителю.",
        }),
        assigneeError,
        formField({
            id: commentId,
            label: "Комментарий",
            control: comment,
            hint: "Необязательно. До 2000 символов.",
        }),
        commentError,
        el("div", { class: "toolbar" }, submit)
    );

    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        errorBox.hidden = true;
        setInlineError(assigneeError, "", select);
        setInlineError(commentError, "", comment);
        const assigneeId = Number(select.value);
        if (!assigneeId) {
            setInlineError(assigneeError, "Выберите исполнителя.", select);
            select.focus();
            return;
        }
        const selected = candidates.find((user) => user.id === assigneeId);
        const commentValue = comment.value;
        const confirmed = await confirmDialog({
            title: "Одобрить заявку?",
            message: `Заявка №${application.id} будет одобрена. Исполнитель: ${userLabel(
                selected
            )}. Заявитель будет добавлен в участники мероприятия «${application.event.title}».`,
            confirmLabel: "Одобрить",
        });
        if (!confirmed) return;

        setButtonLoading(submit, true, "Одобряем…");
        try {
            await api.post(`/applications/${application.id}/approve/`, {
                assignee: assigneeId,
                comment: commentValue,
            });
            toast("Заявка одобрена, исполнитель назначен", "success");
            reload();
        } catch (error) {
            if (error?.name === "AbortError") return;
            setButtonLoading(submit, false);
            setInlineError(assigneeError, error.fieldMessage?.("assignee") || "", select);
            setInlineError(commentError, error.fieldMessage?.("comment") || "", comment);
            replace(errorBox, problemAlert(error, "Не удалось одобрить заявку"));
            errorBox.hidden = false;
            errorBox.scrollIntoView({ block: "nearest", behavior: "smooth" });
        }
    });

    return el(
        "section",
        { class: "card" },
        el("h2", {}, "Согласование заявки"),
        el(
            "p",
            { class: "muted small", style: { marginTop: "0" } },
            "Одобрение назначает исполнителя и добавляет заявителя в участники мероприятия."
        ),
        form
    );
}

function buildRejectCard(application, ctx, reload) {
    const commentId = "reject-comment";
    const commentError = el("div", { class: "field-error", id: "reject-comment-error", hidden: true });
    const errorBox = el("div", { hidden: true });
    const comment = el("textarea", {
        id: commentId,
        name: "comment",
        rows: "3",
        maxlength: "2000",
        required: true,
        placeholder: "Укажите причину отклонения",
        "aria-describedby": "reject-comment-error",
    });
    const submit = el(
        "button",
        { type: "submit", class: "btn btn--danger" },
        "Отклонить заявку"
    );
    const form = el(
        "form",
        { class: "form-grid", novalidate: true },
        errorBox,
        formField({
            id: commentId,
            label: "Причина отклонения",
            control: comment,
            required: true,
            hint: "Причина будет отправлена заявителю в уведомлении.",
        }),
        commentError,
        el("div", { class: "toolbar" }, submit)
    );

    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        errorBox.hidden = true;
        setInlineError(commentError, "", comment);
        const commentValue = comment.value.trim();
        if (!commentValue) {
            setInlineError(commentError, "Укажите причину отклонения.", comment);
            comment.focus();
            return;
        }
        const confirmed = await confirmDialog({
            title: "Отклонить заявку?",
            message: `Заявка №${application.id} будет отклонена. Причина: ${commentValue}`,
            confirmLabel: "Отклонить",
            danger: true,
        });
        if (!confirmed) return;

        setButtonLoading(submit, true, "Отклоняем…");
        try {
            await api.post(`/applications/${application.id}/reject/`, {
                comment: commentValue,
            });
            toast("Заявка отклонена, заявитель уведомлён", "success");
            reload();
        } catch (error) {
            if (error?.name === "AbortError") return;
            setButtonLoading(submit, false);
            setInlineError(commentError, error.fieldMessage?.("comment") || "", comment);
            replace(errorBox, problemAlert(error, "Не удалось отклонить заявку"));
            errorBox.hidden = false;
            errorBox.scrollIntoView({ block: "nearest", behavior: "smooth" });
        }
    });

    return el(
        "section",
        { class: "card" },
        el("h2", {}, "Отклонение заявки"),
        el(
            "p",
            { class: "muted small", style: { marginTop: "0" } },
            "Укажите причину — она сохранится в истории и уведомлении заявителя."
        ),
        form
    );
}

function buildCancelCard(application, ctx, reload) {
    const errorBox = el("div", { hidden: true });
    const button = el(
        "button",
        { type: "button", class: "btn btn--danger" },
        "Отозвать заявку"
    );
    button.addEventListener("click", async () => {
        errorBox.hidden = true;
        const confirmed = await confirmDialog({
            title: "Отозвать заявку?",
            message: `Заявка №${application.id} будет переведена в статус «Отозвана». Организаторы получат уведомление.`,
            confirmLabel: "Отозвать",
            danger: true,
        });
        if (!confirmed) return;
        setButtonLoading(button, true, "Отзываем…");
        try {
            await api.post(`/applications/${application.id}/cancel/`);
            toast("Заявка отозвана", "success");
            reload();
        } catch (error) {
            if (error?.name === "AbortError") return;
            setButtonLoading(button, false);
            replace(errorBox, problemAlert(error, "Не удалось отозвать заявку"));
            errorBox.hidden = false;
            errorBox.scrollIntoView({ block: "nearest", behavior: "smooth" });
        }
    });

    return el(
        "section",
        { class: "card" },
        el("h2", {}, "Отзыв заявки"),
        el(
            "p",
            { class: "muted small", style: { marginTop: "0" } },
            "Отозвать можно только заявку в статусе «На согласовании». После отзыва можно подать новую заявку."
        ),
        errorBox,
        el("div", { class: "toolbar" }, button)
    );
}

function buildInfoCard(title, text) {
    return el(
        "section",
        { class: "card" },
        el("h2", {}, title),
        el("p", { class: "muted", style: { marginBottom: "0" } }, text)
    );
}

function buildDetailsCard(application) {
    const event = application.event;
    const rows = [
        [
            "Мероприятие",
            el(
                "div",
                {},
                el(
                    "a",
                    { href: `/workflow/events/${event.id}`, "data-link": true },
                    event.title
                ),
                el(
                    "div",
                    { class: "muted small" },
                    `${event.date} · ${event.time.slice(0, 5)} · ${event.place}`
                )
            ),
        ],
        ["Заявитель", userLabel(application.applicant)],
        ["Статус", statusBadge(application.status)],
        [
            "Мотивация",
            application.motivation
                ? el("div", { class: "prose" }, application.motivation)
                : el("span", { class: "muted" }, "Не указана"),
        ],
        [
            "Исполнитель",
            application.assignee
                ? userLabel(application.assignee)
                : el("span", { class: "muted" }, "Не назначен"),
        ],
        [
            "Ответственный",
            application.reviewer
                ? userLabel(application.reviewer)
                : el("span", { class: "muted" }, "—"),
        ],
        [
            "Комментарий решения",
            application.decision_comment
                ? el("div", { class: "prose" }, application.decision_comment)
                : el("span", { class: "muted" }, "—"),
        ],
        ["Создана", formatDateTime(application.created_at)],
        [
            "Решение принято",
            application.decided_at ? formatDateTime(application.decided_at) : "—",
        ],
    ];
    return el(
        "section",
        { class: "card" },
        el("h2", {}, "Параметры заявки"),
        el(
            "dl",
            { class: "detail-list" },
            rows.map(([term, value]) =>
                el("div", {}, el("dt", {}, term), el("dd", {}, value))
            )
        )
    );
}

function buildHistoryCard(application) {
    const history = application.history || [];
    return el(
        "section",
        { class: "card" },
        el("h2", {}, "История изменений"),
        history.length
            ? el(
                  "ol",
                  { class: "timeline" },
                  history.map((entry) =>
                      el(
                          "li",
                          {},
                          el(
                              "div",
                              {},
                              el("strong", {}, ACTION_LABELS[entry.action] || entry.action),
                              el(
                                  "span",
                                  { class: "muted small" },
                                  ` · ${formatDateTime(entry.created_at)}`
                              )
                          ),
                          el(
                              "div",
                              { class: "muted small" },
                              entry.actor ? userLabel(entry.actor) : "Система"
                          ),
                          entry.comment
                              ? el("div", { class: "prose small", style: { marginTop: "0.25rem" } }, entry.comment)
                              : null
                      )
                  )
              )
            : el("p", { class: "muted" }, "История пока пуста.")
    );
}

export async function render(container, ctx) {
    const applicationId = Number(ctx.params.id);
    renderLoadingState(container, applicationId);

    try {
        const application = await api.get(`/applications/${applicationId}/`, {
            signal: ctx.signal,
        });
        if (ctx.signal.aborted) return;

        const canReview =
            ctx.user.is_super ||
            (application.event.organizers || []).some(
                (organizer) => organizer.id === ctx.user.id
            );
        const canCancel =
            application.status === "pending" && application.applicant.id === ctx.user.id;
        const needsAssignees = application.status === "pending" && canReview;

        let assignees = [];
        let assigneesError = null;
        if (needsAssignees) {
            try {
                assignees = await fetchAssignees(ctx.signal);
            } catch (error) {
                if (error?.name === "AbortError") return;
                assigneesError = error;
            }
        }
        if (ctx.signal.aborted) return;

        const reload = () =>
            ctx.navigate(`/workflow/applications/${applicationId}`, { replace: true });

        const actions = [];
        if (needsAssignees) {
            actions.push(buildApproveCard(application, assignees, assigneesError, ctx, reload));
            actions.push(buildRejectCard(application, ctx, reload));
        }
        if (canCancel) {
            actions.push(buildCancelCard(application, ctx, reload));
        }
        if (!actions.length) {
            if (application.status !== "pending") {
                actions.push(
                    buildInfoCard(
                        "Заявка закрыта",
                        "Решение по заявке уже принято, история изменений сохранена. Действия недоступны."
                    )
                );
            } else if (application.assignee?.id === ctx.user.id) {
                actions.push(
                    buildInfoCard(
                        "Вы назначены исполнителем",
                        "Заявка ожидает решения ответственного лица. Следите за уведомлениями."
                    )
                );
            } else {
                actions.push(
                    buildInfoCard(
                        "Ожидает решения",
                        "У вас нет прав на согласование этой заявки. Доступен только просмотр."
                    )
                );
            }
        }

        replace(
            container,
            breadcrumbs([
                { label: "Заявки", href: "/workflow/applications" },
                { label: `Заявка №${application.id}` },
            ]),
            el(
                "div",
                { class: "page-head" },
                el(
                    "div",
                    {},
                    el("h1", { id: "page-title", tabindex: "-1" }, `Заявка №${application.id}`),
                    el(
                        "p",
                        {},
                        `${application.event.title} · создана ${formatDateTime(application.created_at)}`
                    )
                ),
                el(
                    "div",
                    { class: "cluster" },
                    el(
                        "a",
                        {
                            href: `/workflow/events/${application.event.id}`,
                            "data-link": true,
                            class: "btn btn--secondary",
                        },
                        "Карточка мероприятия"
                    ),
                    el(
                        "a",
                        {
                            href: "/workflow/applications?scope=my",
                            "data-link": true,
                            class: "btn btn--ghost",
                        },
                        "К списку заявок"
                    )
                )
            ),
            el(
                "div",
                { class: "grid-2" },
                el("div", { class: "stack" }, buildDetailsCard(application), buildHistoryCard(application)),
                el("div", { class: "stack" }, actions)
            )
        );
    } catch (error) {
        if (error?.name === "AbortError") return;
        replace(
            container,
            breadcrumbs([
                { label: "Заявки", href: "/workflow/applications" },
                { label: `Заявка №${applicationId}` },
            ]),
            problemAlert(error, "Не удалось загрузить заявку"),
            el(
                "div",
                { class: "toolbar", style: { marginTop: "1rem" } },
                el(
                    "a",
                    { href: "/workflow/applications", "data-link": true, class: "btn btn--primary" },
                    "К списку заявок"
                ),
                el(
                    "button",
                    {
                        type: "button",
                        class: "btn btn--secondary",
                        onclick: () =>
                            ctx.navigate(window.location.pathname + window.location.search, {
                                replace: true,
                            }),
                    },
                    "Повторить"
                )
            )
        );
    }
}
