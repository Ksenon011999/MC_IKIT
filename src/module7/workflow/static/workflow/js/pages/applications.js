import { api, queryString } from "../api.js";
import {
    el,
    emptyState,
    formField,
    formatDateTime,
    pageHead,
    pagination,
    problemAlert,
    renderLoading,
    replace,
    statusBadge,
    userLabel,
} from "../ui.js";

const PAGE_SIZE = 10;
const SCOPES = [
    { value: "all", label: "Все доступные" },
    { value: "my", label: "Мои заявки" },
    { value: "incoming", label: "Входящие" },
    { value: "assigned", label: "Назначенные мне" },
];
const STATUS_OPTIONS = [
    ["", "Все статусы"],
    ["pending", "На согласовании"],
    ["approved", "Одобрена"],
    ["rejected", "Отклонена"],
    ["cancelled", "Отозвана"],
];

function buildApplicationsUrl({ scope, status, event, page }) {
    return `/workflow/applications${queryString({ scope, status, event, page })}`;
}

function applicationCard(application) {
    const titleId = `application-title-${application.id}`;
    return el(
        "article",
        { class: "card list-card", "aria-labelledby": titleId },
        el(
            "div",
            { class: "list-card__head" },
            el(
                "h2",
                { class: "list-card__title" },
                el(
                    "a",
                    {
                        href: `/workflow/applications/${application.id}`,
                        "data-link": true,
                        id: titleId,
                    },
                    `Заявка №${application.id} · ${application.event.title}`
                )
            ),
            statusBadge(application.status)
        ),
        el(
            "div",
            { class: "meta-row" },
            el("span", {}, "Заявитель: ", el("strong", {}, userLabel(application.applicant))),
            el(
                "span",
                {},
                "Исполнитель: ",
                el(
                    "strong",
                    {},
                    application.assignee ? userLabel(application.assignee) : "не назначен"
                )
            ),
            el("span", {}, "Создана: ", el("strong", {}, formatDateTime(application.created_at)))
        ),
        application.motivation
            ? el("p", { class: "muted small clamp-2", style: { margin: "0" } }, application.motivation)
            : null,
        el(
            "div",
            { class: "cluster", style: { justifyContent: "space-between" } },
            el(
                "span",
                { class: "muted small" },
                `Мероприятие: ${application.event.date} · ${application.event.place}`
            ),
            el(
                "a",
                {
                    href: `/workflow/applications/${application.id}`,
                    "data-link": true,
                    class: "btn btn--secondary btn--sm",
                },
                "Открыть карточку →",
                el("span", { class: "sr-only" }, ` заявки №${application.id}`)
            )
        )
    );
}

export async function render(container, ctx) {
    const scope = SCOPES.some((item) => item.value === ctx.query.scope)
        ? ctx.query.scope
        : "all";
    const status = STATUS_OPTIONS.some(([value]) => value === ctx.query.status)
        ? ctx.query.status
        : "";
    const eventFilter = ctx.query.event || "";
    const page = Math.max(1, Number.parseInt(ctx.query.page || "1", 10) || 1);

    const tabs = el(
        "nav",
        { class: "tabs", "aria-label": "Разделы заявок" },
        SCOPES.map((item) =>
            el(
                "a",
                {
                    href: buildApplicationsUrl({
                        scope: item.value,
                        status,
                        event: eventFilter,
                    }),
                    "data-link": true,
                    "aria-current": item.value === scope ? "page" : null,
                },
                item.label
            )
        )
    );

    const statusSelect = el(
        "select",
        { id: "applications-status", name: "status" },
        ...STATUS_OPTIONS.map(([value, label]) => el("option", { value }, label))
    );
    statusSelect.value = status;
    const eventInput = el("input", {
        type: "number",
        id: "applications-event",
        name: "event",
        min: "1",
        step: "1",
        value: eventFilter,
        placeholder: "ID мероприятия",
    });

    const filters = el(
        "form",
        { class: "card filters", novalidate: true },
        el(
            "div",
            { class: "form-row" },
            formField({ id: "applications-status", label: "Статус заявки", control: statusSelect }),
            formField({
                id: "applications-event",
                label: "Мероприятие",
                control: eventInput,
                hint: "ID мероприятия, если нужно отфильтровать список.",
            })
        ),
        el(
            "div",
            { class: "toolbar", style: { marginTop: "1rem" } },
            el("button", { type: "submit", class: "btn btn--primary" }, "Показать"),
            el(
                "button",
                {
                    type: "button",
                    class: "btn btn--secondary",
                    onclick: () => ctx.navigate(buildApplicationsUrl({ scope })),
                },
                "Сбросить фильтры"
            )
        )
    );

    filters.addEventListener("submit", (event) => {
        event.preventDefault();
        ctx.navigate(
            buildApplicationsUrl({
                scope,
                status: statusSelect.value,
                event: eventInput.value.trim(),
            })
        );
    });

    const results = el("div");
    replace(
        container,
        pageHead({
            title: "Заявки на участие",
            description:
                "Заявитель видит свои заявки, ответственные — входящие заявки своих мероприятий, исполнители — назначенные им заявки.",
        }),
        tabs,
        filters,
        results
    );
    renderLoading(results, "Загружаем заявки…");

    try {
        const data = await api.get(
            `/applications/${queryString({
                scope,
                status,
                event: eventFilter,
                page,
                page_size: PAGE_SIZE,
            })}`,
            { signal: ctx.signal }
        );
        if (ctx.signal.aborted) return;

        const hasFilters = Boolean(status || eventFilter);
        if (!data.results.length) {
            replace(
                results,
                emptyState(
                    hasFilters ? "Заявок с такими условиями нет" : "Заявок пока нет",
                    hasFilters
                        ? "Попробуйте изменить фильтр или выбрать другой раздел."
                        : "Подайте заявку из карточки мероприятия — она появится здесь.",
                    hasFilters
                        ? el(
                              "button",
                              {
                                  type: "button",
                                  class: "btn btn--secondary",
                                  onclick: () => ctx.navigate(buildApplicationsUrl({ scope })),
                              },
                              "Сбросить фильтры"
                          )
                        : el(
                              "a",
                              {
                                  href: "/workflow/events",
                                  "data-link": true,
                                  class: "btn btn--primary",
                              },
                              "Перейти к мероприятиям"
                          )
                )
            );
            return;
        }

        replace(
            results,
            el(
                "div",
                { class: "item-list" },
                data.results.map((application) => applicationCard(application))
            ),
            pagination({
                count: data.count,
                page,
                pageSize: PAGE_SIZE,
                onPage: (nextPage) =>
                    ctx.navigate(
                        buildApplicationsUrl({
                            scope,
                            status,
                            event: eventFilter,
                            page: nextPage > 1 ? nextPage : "",
                        })
                    ),
            })
        );
    } catch (error) {
        if (error?.name === "AbortError") return;
        replace(
            results,
            problemAlert(error, "Не удалось загрузить список заявок"),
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
