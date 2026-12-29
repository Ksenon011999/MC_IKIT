import { api, queryString } from "../api.js";
import {
    backLink,
    el,
    eventArt,
    eventCapacity,
    formatEventDate,
    problemAlert,
    registrationState,
    replace,
    roleLabel,
    spinner,
    statusBadge,
    statusLabel,
} from "../ui.js";

export async function findMyApplications(eventId, signal) {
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
        backLink("/workflow/events", "К мероприятиям"),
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
    const rating =
        event.average_rating > 0
            ? `${Number(event.average_rating).toFixed(1)} / 5`
            : "Оценок пока нет";

    return el(
        "dl",
        { class: "detail-list" },
        el("div", {}, el("dt", {}, "Дата и время"), el("dd", {}, formatEventDate(event))),
        el("div", {}, el("dt", {}, "Место"), el("dd", {}, event.place)),
        el("div", {}, el("dt", {}, "Участники"), el("dd", {}, eventCapacity(event))),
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
    );
}

function renderApplicationAction(event, myApplications) {
    const state = registrationState(event);
    const active = myApplications.find((item) =>
        ["pending", "approved"].includes(item.status)
    );
    const lastClosed = myApplications.find((item) =>
        ["rejected", "cancelled"].includes(item.status)
    );

    if (active) {
        return el(
            "div",
            { class: "alert alert--info" },
            el(
                "div",
                {},
                el(
                    "div",
                    { class: "cluster" },
                    el("strong", {}, `Ваша заявка №${active.id}`),
                    statusBadge(active.status)
                ),
                el(
                    "div",
                    { style: { marginTop: "0.4rem" } },
                    "Повторная заявка на то же мероприятие недоступна, пока активна текущая."
                ),
                el(
                    "div",
                    { style: { marginTop: "0.6rem" } },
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
        );
    }

    const previousNote = lastClosed
        ? el(
              "div",
              { class: "alert alert--info" },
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

    if (event.questions?.length) {
        return el(
            "div",
            { class: "stack" },
            previousNote,
            el(
                "div",
                { class: "alert alert--warning" },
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
        );
    }

    if (event.registration_closed) {
        return el(
            "div",
            { class: "stack" },
            previousNote,
            el(
                "div",
                { class: "alert alert--error", role: "status" },
                el(
                    "div",
                    {},
                    el("strong", {}, "Регистрация закрыта"),
                    el("div", {}, "Организатор остановил приём заявок на это мероприятие.")
                )
            )
        );
    }

    if (state.reason === "full") {
        return el(
            "div",
            { class: "stack" },
            previousNote,
            el(
                "div",
                { class: "alert alert--error", role: "status" },
                el(
                    "div",
                    {},
                    el("strong", {}, "Свободных мест нет"),
                    el(
                        "div",
                        {},
                        "Достигнут лимит участников мероприятия — подача заявки недоступна."
                    )
                )
            )
        );
    }

    return el(
        "div",
        { class: "stack" },
        previousNote,
        el(
            "div",
            { class: "toolbar" },
            el(
                "a",
                {
                    href: `/workflow/events/${event.id}/apply`,
                    "data-link": true,
                    class: "btn btn--primary",
                },
                "Подать заявку"
            )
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

        const isOrganizer =
            ctx.user.is_super ||
            (event.organizers || []).some((organizer) => organizer.id === ctx.user.id);
        const state = registrationState(event);

        replace(
            container,
            backLink("/workflow/events", "К мероприятиям"),
            el(
                "article",
                { class: "card event-detail" },
                eventArt(event, "detail"),
                el(
                    "div",
                    { class: "event-card__tags" },
                    el("span", { class: `badge ${state.badgeClass}` }, state.label),
                    event.questions?.length
                        ? el("span", { class: "badge badge--pending" }, "Доп. вопросы")
                        : null
                ),
                el("h1", { id: "page-title", tabindex: "-1" }, event.title),
                el("p", { class: "lead" }, event.description),
                renderDetails(event),
                renderApplicationAction(event, myApplications),
                el(
                    "div",
                    { class: "toolbar" },
                    isOrganizer
                        ? el(
                              "a",
                              {
                                  href: `/workflow/applications${queryString({
                                      scope: "incoming",
                                      event: event.id,
                                  })}`,
                                  "data-link": true,
                                  class: "btn btn--secondary btn--sm",
                              },
                              "Входящие заявки"
                          )
                        : null,
                    el(
                        "a",
                        { href: `/add_event/${event.id}/`, class: "btn btn--ghost btn--sm" },
                        "Страница мероприятия"
                    )
                )
            )
        );
    } catch (error) {
        if (error?.name === "AbortError") return;
        replace(
            container,
            backLink("/workflow/events", "К мероприятиям"),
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
