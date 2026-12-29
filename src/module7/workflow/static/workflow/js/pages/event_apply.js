import { api } from "../api.js";
import {
    backLink,
    el,
    formField,
    formatDateOnly,
    formatEventDate,
    problemAlert,
    registrationState,
    replace,
    setButtonLoading,
    spinner,
    statusLabel,
    toast,
} from "../ui.js";
import { findMyApplications } from "./event_detail.js";

function renderLoadingState(container) {
    replace(
        container,
        backLink("/workflow/events", "К мероприятиям"),
        el(
            "div",
            { class: "page-loading", role: "status" },
            spinner(),
            el("span", {}, "Загружаем форму заявки…")
        )
    );
}

function renderBlocked(container, event, { title, text, action = null }) {
    replace(
        container,
        backLink(`/workflow/events/${event.id}`, "Назад"),
        el(
            "section",
            { class: "card event-detail" },
            el("h1", { id: "page-title", tabindex: "-1" }, "Заявка на участие"),
            el(
                "p",
                { class: "selected-event" },
                "Мероприятие: ",
                el("strong", {}, event.title)
            ),
            el(
                "div",
                { class: "alert alert--warning", role: "status" },
                el("div", {}, el("strong", {}, title), el("div", {}, text))
            ),
            el(
                "div",
                { class: "toolbar" },
                action,
                el(
                    "a",
                    {
                        href: `/workflow/events/${event.id}`,
                        "data-link": true,
                        class: "btn btn--secondary",
                    },
                    "К карточке мероприятия"
                )
            )
        )
    );
}

function buildForm(container, event, ctx) {
    const motivation = el("textarea", {
        id: "application-motivation",
        name: "motivation",
        maxlength: "2000",
        rows: "4",
        placeholder: "Например: интересна тема, хочу попробовать силы…",
        "aria-describedby": "application-motivation-hint application-motivation-error",
    });
    const motivationError = el("div", {
        class: "field-error",
        id: "application-motivation-error",
        hidden: true,
    });
    const errorBox = el("div", { hidden: true });
    const submitButton = el(
        "button",
        { type: "submit", class: "btn btn--primary" },
        "Отправить заявку"
    );

    const applicantName = ctx.user.name || ctx.user.username || "—";
    const applicantGroup = ctx.user.group || "не указана";

    const form = el(
        "form",
        { class: "form-grid", novalidate: true },
        errorBox,
        el(
            "dl",
            { class: "detail-list" },
            el("div", {}, el("dt", {}, "Заявитель"), el("dd", {}, applicantName)),
            el("div", {}, el("dt", {}, "Группа"), el("dd", {}, applicantGroup)),
            el(
                "div",
                {},
                el("dt", {}, "Когда и где"),
                el("dd", {}, `${formatEventDate(event)} · ${event.place}`)
            )
        ),
        formField({
            id: "application-motivation",
            label: "Мотивация",
            control: motivation,
            hint: "Необязательно. Коротко расскажите, почему хотите участвовать (до 2000 символов).",
        }),
        motivationError,
        el("div", { class: "toolbar" }, submitButton)
    );

    form.addEventListener("submit", async (submitEvent) => {
        submitEvent.preventDefault();
        errorBox.hidden = true;
        motivationError.hidden = true;
        motivationError.textContent = "";
        motivation.removeAttribute("aria-invalid");

        const value = motivation.value;
        if (value.length > 2000) {
            motivationError.textContent = "Мотивация не должна превышать 2000 символов.";
            motivationError.hidden = false;
            motivation.setAttribute("aria-invalid", "true");
            motivation.focus();
            return;
        }

        setButtonLoading(submitButton, true, "Отправляем…");
        try {
            const created = await api.post(
                "/applications/",
                { event: Number(event.id), motivation: value },
                { signal: ctx.signal }
            );
            toast(`Заявка №${created.id} отправлена на согласование`, "success");
            ctx.navigate(`/workflow/applications/${created.id}`);
        } catch (error) {
            if (error?.name === "AbortError") return;
            setButtonLoading(submitButton, false);
            const motivationMessage = error.fieldMessage?.("motivation") || "";
            if (motivationMessage) {
                motivationError.textContent = motivationMessage;
                motivationError.hidden = false;
                motivation.setAttribute("aria-invalid", "true");
            }
            replace(errorBox, problemAlert(error, "Не удалось подать заявку"));
            errorBox.hidden = false;
            if (error.status === 409) {
                const existing = await findMyApplications(event.id, ctx.signal);
                const activeApplication = existing.find((item) =>
                    ["pending", "approved"].includes(item.status)
                );
                if (activeApplication) {
                    errorBox.append(
                        el(
                            "p",
                            { style: { marginTop: "0.6rem" } },
                            "Существующая заявка: ",
                            el(
                                "a",
                                {
                                    href: `/workflow/applications/${activeApplication.id}`,
                                    "data-link": true,
                                },
                                `№${activeApplication.id} (${statusLabel(
                                    activeApplication.status
                                )})`
                            )
                        )
                    );
                }
            }
            errorBox.scrollIntoView({ block: "nearest", behavior: "smooth" });
        }
    });

    replace(
        container,
        backLink(`/workflow/events/${event.id}`, "Назад"),
        el(
            "section",
            { class: "card event-detail" },
            el("h1", { id: "page-title", tabindex: "-1" }, "Заявка на участие"),
            el(
                "p",
                { class: "selected-event" },
                "Мероприятие: ",
                el("strong", {}, event.title),
                ` · ${formatDateOnly(event.date)}`
            ),
            form
        )
    );
}

export async function render(container, ctx) {
    const eventId = Number(ctx.params.id);
    renderLoadingState(container);

    try {
        const event = await api.get(`/events/${eventId}/`, { signal: ctx.signal });
        if (ctx.signal.aborted) return;
        const myApplications = await findMyApplications(eventId, ctx.signal);
        if (ctx.signal.aborted) return;

        const state = registrationState(event);
        const active = myApplications.find((item) =>
            ["pending", "approved"].includes(item.status)
        );
        if (active) {
            renderBlocked(container, event, {
                title: `У вас уже есть активная заявка №${active.id}`,
                text: "Повторная заявка на то же мероприятие недоступна, пока текущая не завершена.",
                action: el(
                    "a",
                    {
                        href: `/workflow/applications/${active.id}`,
                        "data-link": true,
                        class: "btn btn--primary",
                    },
                    "Открыть заявку"
                ),
            });
            return;
        }
        if (event.questions?.length) {
            renderBlocked(container, event, {
                title: "Нужны ответы на дополнительные вопросы",
                text: "Для этого мероприятия заявка подаётся через веб-форму регистрации на странице мероприятия.",
                action: el(
                    "a",
                    { href: `/add_event/${event.id}/`, class: "btn btn--primary" },
                    "Перейти к форме регистрации"
                ),
            });
            return;
        }
        if (event.registration_closed) {
            renderBlocked(container, event, {
                title: "Регистрация закрыта",
                text: "Организатор остановил приём заявок на это мероприятие.",
            });
            return;
        }
        if (state.reason === "full") {
            renderBlocked(container, event, {
                title: "Свободных мест нет",
                text: "Достигнут лимит участников мероприятия — подача заявки недоступна.",
            });
            return;
        }

        buildForm(container, event, ctx);
    } catch (error) {
        if (error?.name === "AbortError") return;
        replace(
            container,
            backLink("/workflow/events", "К мероприятиям"),
            problemAlert(error, "Не удалось открыть форму заявки"),
            el(
                "div",
                { class: "toolbar", style: { marginTop: "1rem" } },
                el(
                    "a",
                    {
                        href: `/workflow/events/${eventId}`,
                        "data-link": true,
                        class: "btn btn--primary",
                    },
                    "К карточке мероприятия"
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
