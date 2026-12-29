import { api, queryString } from "../api.js";
import {
    breadcrumbs,
    el,
    formField,
    formatEventDate,
    problemAlert,
    replace,
    roleLabel,
    setButtonLoading,
    spinner,
    statusBadge,
    statusLabel,
    toast,
} from "../ui.js";

async function findMyApplications(eventId, signal) {
    try {
        const data = await api.get(
            `/applications/${queryString({
                scope: "my",
                event: eventId,
                page_size: 20,
            })}`,
            { signal }
        );
        return data.results || [];
    } catch {
        return [];
    }
}

function renderLoadingState(container) {
    replace(
        container,
        breadcrumbs([
            { label: "Мероприятия", href: "/workflow/events" },
            { label: "Карточка мероприятия" },
        ]),
        el(
            "div",
            { class: "page-loading", role: "status" },
            spinner(),
            el("span", {}, "Загружаем мероприятие…")
        )
    );
}

function renderDetails(event) {
    const organizers = event.organizers || [];
    const maxMembers = event.max_members
        ? `${event.registered_count} из ${event.max_members}`
        : `${event.registered_count} (без ограничения)`;
    const rating =
        event.average_rating > 0
            ? `${Number(event.average_rating).toFixed(1)} / 5`
            : "Оценок пока нет";

    const questionsCard = event.questions?.length
        ? el(
              "div",
              { class: "alert alert--warning", style: { marginTop: "1rem" } },
              el(
                  "div",
                  {},
                  el("strong", {}, "Нужны ответы на дополнительные вопросы"),
                  el(
                      "div",
                      {},
                      "Для этого мероприятия заявка подаётся через веб-форму регистрации: ",
                      el(
                          "a",
                          { href: `/add_event/${event.id}/` },
                          "открыть страницу мероприятия"
                      ),
                      ". Там же можно посмотреть вопросы и отправить ответы."
                  )
              )
          )
        : null;

    return el(
        "section",
        { class: "card" },
        el("h2", {}, "О мероприятии"),
        el("p", { class: "prose", style: { marginTop: "0" } }, event.description),
        el(
            "dl",
            { class: "detail-list" },
            el("div", {}, el("dt", {}, "Дата и время"), el("dd", {}, formatEventDate(event))),
            el("div", {}, el("dt", {}, "Место"), el("dd", {}, event.place)),
            el("div", {}, el("dt", {}, "Участники"), el("dd", {}, maxMembers)),
            el("div", {}, el("dt", {}, "Рейтинг"), el("dd", {}, rating)),
            el(
                "div",
                {},
                el("dt", {}, "Организаторы"),
                el(
                    "dd",
                    {},
                    organizers.length
                        ? el(
                              "ul",
                              { class: "organizer-list" },
                              organizers.map((organizer) =>
                                  el(
                                      "li",
                                      {},
                                      `${organizer.name} · ${roleLabel(organizer.role)}`,
                                      organizer.group
                                          ? el(
                                                "span",
                                                { class: "muted small" },
                                                ` (${organizer.group})`
                                            )
                                          : null
                                  )
                              )
                          )
                        : el("span", { class: "muted" }, "Не указаны")
                )
            )
        ),
        questionsCard
    );
}

function buildApplicationForm(event, historyNote, ctx) {
    const fieldErrors = el("div", { id: "motivation-error", class: "field-error", hidden: true });
    const motivation = el("textarea", {
        id: "application-motivation",
        name: "motivation",
        maxlength: "2000",
        rows: "4",
        placeholder: "Коротко расскажите, почему хотите участвовать (необязательно)",
        "aria-describedby": "motivation-hint motivation-error",
    });
    const errorBox = el("div", { hidden: true });
    const submitButton = el(
        "button",
        { type: "submit", class: "btn btn--primary" },
        "Подать заявку"
    );

    const form = el(
        "form",
        { class: "form-grid", novalidate: true },
        errorBox,
        historyNote,
        formField({
            id: "application-motivation",
            label: "Мотивация",
            control: motivation,
            hint: "Необязательно. До 2000 символов.",
        }),
        fieldErrors,
        el(
            "div",
            { class: "toolbar" },
            submitButton,
            el("span", { class: "muted small" }, "Заявка поступит ответственным на согласование.")
        )
    );

    form.addEventListener("submit", async (submitEvent) => {
        submitEvent.preventDefault();
        errorBox.hidden = true;
        fieldErrors.hidden = true;
        fieldErrors.textContent = "";
        motivation.removeAttribute("aria-invalid");
        setButtonLoading(submitButton, true, "Отправляем…");
        try {
            const created = await api.post("/applications/", {
                event: Number(event.id),
                motivation: motivation.value,
            });
            toast(`Заявка №${created.id} подана на согласование`, "success");
            ctx.navigate(`/workflow/applications/${created.id}`);
        } catch (error) {
            if (error?.name === "AbortError") return;
            setButtonLoading(submitButton, false);
            const motivationError = error.fieldMessage?.("motivation") || "";
            if (motivationError) {
                fieldErrors.textContent = motivationError;
                fieldErrors.hidden = false;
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
                                `№${activeApplication.id} (${statusLabel(activeApplication.status)})`
                            )
                        )
                    );
                }
            }
            errorBox.scrollIntoView({ block: "nearest", behavior: "smooth" });
        }
    });

    return el("section", { class: "card" }, el("h2", {}, "Заявка на участие"), form);
}

function renderApplicationPanel(event, myApplications, ctx) {
    const active = myApplications.find((item) =>
        ["pending", "approved"].includes(item.status)
    );
    const lastClosed = myApplications.find((item) =>
        ["rejected", "cancelled"].includes(item.status)
    );

    const historyNote =
        !active && lastClosed
            ? el(
                  "div",
                  { class: "alert alert--info", style: { marginBottom: "1rem" } },
                  el(
                      "div",
                      {},
                      el("strong", {}, "Предыдущая заявка"),
                      el(
                          "div",
                          {},
                          `Статус: ${statusLabel(lastClosed.status)}. `,
                          el(
                              "a",
                              {
                                  href: `/workflow/applications/${lastClosed.id}`,
                                  "data-link": true,
                              },
                              `Открыть заявку №${lastClosed.id}`
                          ),
                          ". Можно подать новую заявку."
                      )
                  )
              )
            : null;

    if (active) {
        return el(
            "section",
            { class: "card" },
            el("h2", {}, "Ваша заявка"),
            el(
                "div",
                { class: "alert alert--info" },
                el(
                    "div",
                    {},
                    el(
                        "div",
                        { class: "cluster" },
                        el("strong", {}, `Заявка №${active.id}`),
                        statusBadge(active.status)
                    ),
                    el(
                        "div",
                        { style: { marginTop: "0.4rem" } },
                        el(
                            "a",
                            {
                                href: `/workflow/applications/${active.id}`,
                                "data-link": true,
                                class: "btn btn--primary btn--sm",
                            },
                            "Открыть заявку"
                        )
                    )
                )
            ),
            el(
                "p",
                { class: "muted small", style: { marginBottom: "0" } },
                "Повторная заявка на то же мероприятие недоступна, пока активна текущая."
            )
        );
    }

    if (event.questions?.length) {
        return el(
            "section",
            { class: "card" },
            el("h2", {}, "Заявка на участие"),
            historyNote,
            el(
                "p",
                { class: "muted", style: { marginBottom: "0" } },
                "Для мероприятия предусмотрены дополнительные вопросы. Используйте веб-форму на странице мероприятия."
            ),
            el(
                "a",
                {
                    href: `/add_event/${event.id}/`,
                    class: "btn btn--secondary",
                    style: { marginTop: "0.9rem" },
                },
                "Перейти к форме регистрации"
            )
        );
    }

    if (event.registration_closed) {
        return el(
            "section",
            { class: "card" },
            el("h2", {}, "Заявка на участие"),
            historyNote,
            el(
                "div",
                { class: "alert alert--warning" },
                el(
                    "div",
                    {},
                    el("strong", {}, "Регистрация закрыта"),
                    el("div", {}, "Организатор остановил приём заявок на это мероприятие.")
                )
            )
        );
    }

    return buildApplicationForm(event, historyNote, ctx);
}

export async function render(container, ctx) {
    const eventId = Number(ctx.params.id);
    renderLoadingState(container);

    try {
        const event = await api.get(`/events/${eventId}/`, { signal: ctx.signal });
        if (ctx.signal.aborted) return;
        const myApplications = await findMyApplications(eventId, ctx.signal);
        if (ctx.signal.aborted) return;

        const isOrganizer =
            ctx.user.is_super ||
            (event.organizers || []).some((organizer) => organizer.id === ctx.user.id);
        const actions = [];
        if (isOrganizer) {
            actions.push(
                el(
                    "a",
                    {
                        href: `/workflow/applications${queryString({
                            scope: "incoming",
                            event: event.id,
                        })}`,
                        "data-link": true,
                        class: "btn btn--secondary",
                    },
                    "Входящие заявки"
                )
            );
        }
        actions.push(
            el("a", { href: `/add_event/${event.id}/`, class: "btn btn--ghost" }, "Страница мероприятия")
        );

        replace(
            container,
            breadcrumbs([
                { label: "Мероприятия", href: "/workflow/events" },
                { label: event.title },
            ]),
            el(
                "div",
                { class: "page-head" },
                el(
                    "div",
                    {},
                    el("h1", { id: "page-title", tabindex: "-1" }, event.title),
                    el("p", {}, `${formatEventDate(event)} · ${event.place}`)
                ),
                el("div", { class: "cluster" }, actions)
            ),
            el(
                "div",
                { class: "grid-2" },
                renderDetails(event),
                renderApplicationPanel(event, myApplications, ctx)
            )
        );
    } catch (error) {
        if (error?.name === "AbortError") return;
        replace(
            container,
            breadcrumbs([
                { label: "Мероприятия", href: "/workflow/events" },
                { label: "Карточка мероприятия" },
            ]),
            problemAlert(error, "Не удалось загрузить мероприятие"),
            el(
                "div",
                { class: "toolbar", style: { marginTop: "1rem" } },
                el(
                    "a",
                    { href: "/workflow/events", "data-link": true, class: "btn btn--primary" },
                    "К списку мероприятий"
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
